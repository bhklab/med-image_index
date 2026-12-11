"""Command line for collection profiles and table one."""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

from imgindex.nifti.cli import published_root
from imgindex.tableone.build import build_tables
from imgindex.tableone.config import dump_config, load_config, resolve_config
from imgindex.tableone.infer import draft_config
from imgindex.tableone.load import Collection, load_collection
from imgindex.tableone.normalise import Unmapped, shared_lookup
from imgindex.tableone.profile import profile_collection, write_profile
from imgindex.tableone.render import render
from imgindex.tableone.values import count_column, tables_for, write_values


def main(argv: list[str] | None = None) -> int:
    """Profile a collection, build its table one, or count column values."""
    args = _parse_args(argv)
    if args.command == "values":
        return _values(args)

    if args.published and args.root is not None:
        print("pass --root or --published, not both", file=sys.stderr)
        return 2

    if args.all and args.name:
        print("pass a collection name or --all, not both", file=sys.stderr)
        return 2

    if not args.all and not args.name:
        print("collection name is required", file=sys.stderr)
        return 2

    root = _resolve_root(args)
    if root is None:
        return 1

    if args.command == "profile":
        if args.all:
            return _profile_all(root, args.out)
        assert args.name is not None
        try:
            _profile_one(root, args.name, args.out)
        except Exception as exc:  # noqa: BLE001 — report the cause and stop
            traceback.print_exc()
            print(f"{args.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        return 0

    config_path = args.config
    allow_unmapped = args.allow_unmapped
    repo_root = Path.cwd()
    if args.all:
        return _build_all(root, args.out, repo_root, config_path, allow_unmapped)

    assert args.name is not None
    try:
        code, _rows = _build_one(
            root, args.name, args.out, repo_root, config_path, allow_unmapped
        )
        return code
    except Exception as exc:  # noqa: BLE001 — report the cause and stop
        traceback.print_exc()
        print(f"{args.name}: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


def _profile_all(root: Path, out_root: Path) -> int:
    try:
        names = _collection_names(root)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if not names:
        print(f"no collections under {root}", file=sys.stderr)
        return 0

    failed = 0
    for name in names:
        try:
            _profile_one(root, name, out_root)
        except Exception as exc:  # noqa: BLE001 — keep going, report at the end
            failed += 1
            print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)

    if failed:
        print(f"failed: {failed}", file=sys.stderr)
        return 1

    return 0


def _profile_one(root: Path, name: str, out_root: Path) -> None:
    collection = load_collection(root, name)
    profile = profile_collection(collection)
    config = draft_config(collection)

    tableone_dir = out_root / name / "tableone"
    write_profile(profile, tableone_dir / "profile.json")
    dump_config(config, tableone_dir / "draft.yaml")

    print(
        f"{name}: {collection.kind} {collection.unit_name} "
        f"units={len(collection.units)} variables={len(config.variables)} "
        f"excluded={len(config.exclude)}"
    )


def _build_all(
    root: Path,
    out_root: Path,
    repo_root: Path,
    config_path: Path | None,
    allow_unmapped: bool,
) -> int:
    try:
        names = _collection_names(root)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if not names:
        print(f"no collections under {root}", file=sys.stderr)
        return 0

    failed = 0
    # variable, raw value -> total count and the collections that had it.
    # One line per failure: a full index has hundreds of collections, and a
    # traceback per failure buries the summary.
    unmapped: dict[tuple[str, str], list] = {}
    for name in names:
        try:
            code, rows = _build_one(
                root, name, out_root, repo_root, config_path, allow_unmapped
            )
            failed += code
            _accumulate_unmapped(unmapped, name, rows)
        except Exception as exc:  # noqa: BLE001 — keep going, report at the end
            failed += 1
            _report_failure(name, exc)

    _write_unmapped_aggregate(out_root / "tableone" / "unmapped.tsv", unmapped)

    if failed:
        print(f"failed: {failed}", file=sys.stderr)
        return 1

    return 0


def _build_one(
    root: Path,
    name: str,
    out_root: Path,
    repo_root: Path,
    config_path: Path | None,
    allow_unmapped: bool,
) -> tuple[int, list[Unmapped]]:
    collection = load_collection(root, name)
    if config_path is not None:
        cfg = load_config(config_path)
    else:
        cfg = resolve_config(collection, repo_root)

    result = build_tables(collection, cfg, repo_root)
    dest = out_root / name / "tableone"
    render(result, dest, root / name)

    unmapped_path = dest / "unmapped.txt"
    if result.unmapped:
        _write_unmapped(unmapped_path, result.unmapped)
    elif unmapped_path.exists():
        unmapped_path.unlink()

    # Flushed so a piped `--all` run does not hold the one-liners until the end.
    print(
        _summary_line(
            name, result.patients is not None, result.units is not None, result.unmapped
        ),
        flush=True,
    )
    for warning in result.warnings:
        print(f"{name}: {warning}", file=sys.stderr)

    if result.unmapped and not allow_unmapped:
        print(
            f"{name}: {len(result.unmapped)} unmapped value(s) written to {unmapped_path}",
            file=sys.stderr,
        )
        return 1, result.unmapped

    return 0, result.unmapped


def _summary_line(
    name: str,
    has_patients: bool,
    has_units: bool,
    unmapped: list[Unmapped],
) -> str:
    sections: list[str] = []
    if has_patients:
        sections.append("patients")
    if has_units:
        sections.append("units")
    label = ",".join(sections) if sections else "none"
    return f"{name}: sections={label} unmapped={len(unmapped)}"


def _accumulate_unmapped(
    totals: dict[tuple[str, str], list],
    name: str,
    rows: list[Unmapped],
) -> None:
    for row in rows:
        key = (row.variable, row.raw_value)
        bucket = totals.get(key)
        if bucket is None:
            totals[key] = [row.count, [name]]
        else:
            bucket[0] += row.count
            bucket[1].append(name)


def _write_unmapped_aggregate(
    path: Path,
    totals: dict[tuple[str, str], list],
) -> None:
    ordered = sorted(
        totals,
        key=lambda key: (-totals[key][0], key[0], key[1]),
    )
    lines = ["variable\tvalue\tcount\tcollections"]
    for key in ordered:
        count, names = totals[key]
        variable, value = key
        joined = ";".join(sorted(names))
        lines.append(f"{_tsv_cell(variable)}\t{_tsv_cell(value)}\t{count}\t{joined}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _report_failure(name: str, exc: BaseException) -> None:
    message = str(exc).replace("\r", " ").replace("\n", " ")
    print(f"{name}: {type(exc).__name__}: {message}", file=sys.stderr)


def _tsv_cell(text: str) -> str:
    return text.replace("\t", " ").replace("\r", " ").replace("\n", " ")


def _values(args: argparse.Namespace) -> int:
    if args.published and args.root is not None:
        print("pass --root or --published, not both", file=sys.stderr)
        return 2

    if args.all and args.name:
        print("pass a collection name or --all, not both", file=sys.stderr)
        return 2

    if not args.all and not args.name:
        print("collection name is required", file=sys.stderr)
        return 2

    root = _resolve_root(args)
    if root is None:
        return 1

    lookup = None
    if args.map:
        try:
            lookup = shared_lookup(args.map, Path.cwd())
        except Exception as exc:  # noqa: BLE001 — the map file is user input
            _report_failure(f"map {args.map}", exc)
            return 1

    try:
        names = _collection_names(root) if args.all else list(args.name)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if not names:
        print(f"no collections under {root}", file=sys.stderr)
        return 0

    loaded: list[tuple[str, Collection]] = []
    failed = 0
    for name in names:
        try:
            collection = load_collection(root, name)
        except Exception as exc:  # noqa: BLE001 — keep going, report at the end
            failed += 1
            _report_failure(name, exc)
            continue

        if not tables_for(collection, args.column, args.units_only):
            if not args.all:
                print(
                    f"{name}: {args.column} is not in the tables being counted",
                    file=sys.stderr,
                )
            continue

        loaded.append((name, collection))

    rows = count_column(loaded, args.column, units_only=args.units_only)
    path = args.out / "tableone" / "values" / f"{args.column}.tsv"
    n_unmapped = write_values(path, rows, lookup)
    summary = f"{path}: {len(rows)} distinct values"
    if lookup is not None:
        summary += f", {n_unmapped} unmapped"
    print(summary, flush=True)

    if failed:
        print(f"failed: {failed}", file=sys.stderr)
        return 1

    return 0


def _write_unmapped(path: Path, rows: list[Unmapped]) -> None:
    ordered = sorted(rows, key=lambda row: (-row.count, row.variable, row.raw_value))
    lines = ["variable\tvalue\tcount"]
    for row in ordered:
        value = row.raw_value.replace("\t", " ").replace("\n", " ")
        lines.append(f"{row.variable}\t{value}\t{row.count}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _collection_names(root: Path) -> list[str]:
    if not root.is_dir():
        raise FileNotFoundError(f"index root does not exist: {root}")

    names: list[str] = []
    for child in sorted(root.iterdir(), key=lambda path: path.name):
        if not child.is_dir():
            continue
        if (child / "parquet").is_dir():
            names.append(child.name)

    return names


def _resolve_root(args: argparse.Namespace) -> Path | None:
    if args.published:
        root = published_root(None)
        if root is None:
            print(
                "published index not found; set IMGNET_INDEX_DIR or pass --root",
                file=sys.stderr,
            )
            return None
        return root

    if args.root is not None:
        return args.root

    return Path("indexed_datasets")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m imgindex.tableone",
        description="Profile a collection, build its table one, or count column values.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    profile = commands.add_parser(
        "profile",
        help="Write a column profile and a draft config",
    )
    build = commands.add_parser(
        "build",
        help="Build a table one from a config",
    )
    for command in (profile, build):
        _add_common(command)

    build.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Use this config instead of the collection or shared DICOM config",
    )
    build.add_argument(
        "--allow-unmapped",
        action="store_true",
        help=(
            "Exit 0 when a value map leaves values unmapped. "
            "The unmapped list is still written"
        ),
    )
    values = commands.add_parser(
        "values",
        help="Count distinct values of one column",
    )
    values.add_argument("column", help="Column to count")
    values.add_argument(
        "name",
        nargs="*",
        help="Collection names. Pass none of these when using --all",
    )
    values.add_argument(
        "--units-only",
        action="store_true",
        help="Count the units table only, not the patient table",
    )
    values.add_argument(
        "--map",
        default=None,
        help="Shared map name. Adds a maps_to column from tableone/maps",
    )
    _add_index_args(values)
    return parser.parse_args(argv)


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("name", nargs="?", help="Collection name")
    _add_index_args(parser)


def _add_index_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--all",
        action="store_true",
        help="Every collection under the root that has a parquet folder",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=None,
        help="Index root (default: indexed_datasets)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("build"),
        help="Build root for tableone outputs (default: build)",
    )
    parser.add_argument(
        "--published",
        action="store_true",
        help=(
            "Read the published index ($IMGNET_INDEX_DIR, or "
            "~/.local/share/med-imagenet/indexed_datasets when it exists)"
        ),
    )


if __name__ == "__main__":
    sys.exit(main())
