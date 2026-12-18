"""Command line for the NIfTI collection indexer."""

from __future__ import annotations

import argparse
import os
import sys
import traceback
from pathlib import Path

from pydantic import ValidationError

from imgindex.nifti.build import BuildError, build_index
from imgindex.nifti.config import load_config
from imgindex.nifti.listing import list_members
from imgindex.nifti.report import render_report, run_spotcheck, write_report
from imgindex.nifti.write import write_collection


def main(argv: list[str] | None = None) -> int:
    """Index one collection, write it, and print a five-line summary."""
    args = _parse_args(argv)
    config_path = (
        args.config or Path("collections") / args.collection / "collection.yaml"
    )
    try:
        cfg = load_config(config_path)
    except ValidationError as exc:
        print(exc, file=sys.stderr)
        return 1

    build_dir = args.build / cfg.name
    published = published_root(args.published)
    try:
        listing = list_members(cfg, build_dir, relist=args.relist)
    except ValidationError as exc:
        print(exc, file=sys.stderr)
        return 1
    except Exception as exc:  # noqa: BLE001 — end on the cause, not a long log
        # There is no listing to review. Downloaders can log thousands of
        # lines first, so the cause is printed last, on one line.
        traceback.print_exc()
        print(f"listing failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1

    result = None
    error: str | None = None
    try:
        result = build_index(cfg, listing, build_dir)
    except BuildError as exc:
        error = str(exc)
    except ValidationError as exc:
        error = str(exc)
    except Exception as exc:  # noqa: BLE001 — still write the review
        # A labels or metadata file that cannot be fetched, or a network
        # error, is a failed build like any other.
        traceback.print_exc()
        error = f"{type(exc).__name__}: {exc}"

    spotcheck = None
    output_dir = None
    if error is None and result is not None:
        try:
            output_dir = write_collection(cfg, listing, result, args.out)
            if not args.no_spotcheck:
                spotcheck = run_spotcheck(cfg, result, build_dir)
        except Exception as exc:  # noqa: BLE001 — still write the review
            # The review is the record of the run. A write or spot-check
            # failure used to exit before that file existed.
            traceback.print_exc()
            error = f"{type(exc).__name__}: {exc}"

    report_text = render_report(
        cfg,
        listing,
        result,
        published_dir=published,
        spotcheck=spotcheck,
        error=error,
    )
    report_path = write_report(report_text, cfg, args.reviews)
    if error is not None or result is None or output_dir is None:
        print(error or "index was not built", file=sys.stderr)
        return 1

    print(f"rows: {len(result.index)}")
    print(f"samples: {result.index['SampleID'].nunique(dropna=True)}")
    print(f"unmatched: {len(result.unmatched)}")
    print(f"report: {report_path}")
    print(f"output: {output_dir}")
    return 0


def published_root(explicit: Path | None) -> Path | None:
    """Resolve the published index root.

    An explicit path wins. Otherwise use ``$IMGNET_INDEX_DIR`` when it is
    set, else ``~/.local/share/med-imagenet/indexed_datasets`` when that
    directory exists.
    """
    if explicit is not None:
        return explicit
    env = os.environ.get("IMGNET_INDEX_DIR", "").strip()
    if env:
        return Path(env).expanduser()
    shared = Path.home() / ".local" / "share" / "med-imagenet" / "indexed_datasets"
    if shared.exists():
        return shared
    return None


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m imgindex.nifti",
        description="Index one NIfTI collection and write a review report.",
    )
    parser.add_argument(
        "collection",
        help="Name of collections/<collection>/collection.yaml",
    )
    parser.add_argument("--config", type=Path, help="Override the collection.yaml path")
    parser.add_argument(
        "--relist",
        action="store_true",
        help="Ignore the cached member listing",
    )
    parser.add_argument(
        "--no-spotcheck",
        action="store_true",
        help="Skip random header reads",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("indexed_datasets"),
        help="Root directory for indexed collections",
    )
    parser.add_argument(
        "--reviews",
        type=Path,
        default=Path("reviews"),
        help="Directory for review reports",
    )
    parser.add_argument(
        "--build",
        type=Path,
        default=Path("build"),
        help="Root for per-collection build directories",
    )
    parser.add_argument(
        "--published",
        type=Path,
        default=None,
        help=(
            "Published index root. Defaults to $IMGNET_INDEX_DIR, or "
            "~/.local/share/med-imagenet/indexed_datasets when it exists"
        ),
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    sys.exit(main())
