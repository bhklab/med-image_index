"""Upload a built TCIA index to Hugging Face as a pull request.

Without ``--confirm`` this prints the plan and uploads nothing. A dry run
does not import Hugging Face or read a token.
"""

from __future__ import annotations

import argparse
import datetime
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

DEFAULT_INDEX_ROOT = Path("data/tcia/index")
REPO_ID = "bhklab2026/med-image-index"


@dataclass(frozen=True)
class ReleasePlan:
    """What an upload would send to the Hugging Face dataset."""

    repo_id: str
    branch_name: str
    delete_patterns: list[str]
    summary: str
    folder: Path


def format_size_gb(size_gb: float) -> str:
    """Format a gigabyte size the way the release summary always has."""
    if size_gb < 0.005:
        return f"{size_gb * 1024:.1f} MB"
    return f"{size_gb:.2f} GB"


def _summary_lines(table: pd.DataFrame) -> list[str]:
    sized = table.copy()
    sized["Size (GB)"] = sized["Size (GB)"].apply(format_size_gb)
    lines = sized.apply(
        lambda row: (
            f"{row['Collection']}:\n"
            f"    +{row['SeriesCount']} series\n"
            f"    +{row['Size (GB)']} GB\n"
        ),
        axis=1,
    )
    return lines.to_list()


def build_plan(index_root: Path = DEFAULT_INDEX_ROOT) -> ReleasePlan:
    """Read a local TCIA index directory and describe the upload.

    ``index_root`` is the directory that contains ``indexed_datasets`` and the
    new/updated collection tables. Nothing is uploaded.
    """
    root = Path(index_root)
    if not root.is_dir():
        raise FileNotFoundError(f"TCIA index root not found: {root}")

    indexed = root / "indexed_datasets"
    if not indexed.is_dir():
        raise FileNotFoundError(f"indexed datasets not found: {indexed}")

    delete_patterns = [
        f"indexed_datasets/{folder.name}/**"
        for folder in indexed.iterdir()
        if folder.is_dir()
    ]
    new_lines = _summary_lines(pd.read_csv(root / "new_collections_table.csv"))
    updated_lines = _summary_lines(pd.read_csv(root / "updated_collections_table.csv"))
    summary = f"""
New Collections:

{"".join(new_lines)}

Updated Collections:

{"".join(updated_lines)}
    """
    branch_name = f"TCIA-auto-update-{datetime.date.today().strftime('%d-%m-%Y')}"
    return ReleasePlan(
        repo_id=REPO_ID,
        branch_name=branch_name,
        delete_patterns=delete_patterns,
        summary=summary,
        folder=indexed,
    )


def execute(plan: ReleasePlan, api: Any) -> None:
    """Create the update branch and upload the index as a pull request."""
    api.create_branch(
        repo_id=plan.repo_id,
        branch=plan.branch_name,
        repo_type="dataset",
        exist_ok=True,
    )
    # NOTE: the upload opens a PR against main, so this branch appears unused.
    print(plan.summary)
    api.upload_folder(
        folder_path=str(plan.folder),
        path_in_repo="indexed_datasets",
        repo_id=plan.repo_id,
        repo_type="dataset",
        create_pr=True,
        commit_message="TCIA index update",
        commit_description=plan.summary,
        delete_patterns=plan.delete_patterns,
    )


def _print_plan(plan: ReleasePlan) -> None:
    print(f"repo: {plan.repo_id}")
    print(f"branch: {plan.branch_name}")
    print(f"folder: {plan.folder}")
    print("delete patterns:")
    for pattern in plan.delete_patterns:
        print(f"  {pattern}")
    print(plan.summary)


def main(argv: list[str] | None = None) -> int:
    """Print the release plan, or upload it when ``--confirm`` is passed."""
    parser = argparse.ArgumentParser(
        prog="python -m imgindex.release",
        description="Upload a TCIA index update to Hugging Face as a pull request.",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Create the branch and upload. Without this flag, print the plan and exit.",
    )
    parser.add_argument(
        "--index-root",
        type=Path,
        default=DEFAULT_INDEX_ROOT,
        help="TCIA index directory (default: data/tcia/index).",
    )
    args = parser.parse_args(argv)

    try:
        plan = build_plan(args.index_root)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if not args.confirm:
        _print_plan(plan)
        print("dry run: nothing uploaded (pass --confirm to upload)")
        return 0

    # Import here so a dry run never constructs a client or reads a token.
    from huggingface_hub import HfApi

    execute(plan, HfApi())
    return 0


if __name__ == "__main__":
    sys.exit(main())
