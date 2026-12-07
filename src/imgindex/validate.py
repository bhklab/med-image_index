"""Validate local collection indexes."""

from __future__ import annotations

import argparse
import contextlib
import io
import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.dataset as ds

from imgindex.model import validate_index

DEFAULT_ROOT = Path("indexed_datasets")


def read_index(parquet_dir: Path) -> pd.DataFrame:
    """Read a hive-partitioned index and cast ``Modality`` to string."""
    table = ds.dataset(
        str(parquet_dir),
        format="parquet",
        partitioning="hive",
    ).to_table()
    if "Modality" in table.column_names:
        field_index = table.schema.get_field_index("Modality")
        table = table.set_column(
            field_index,
            "Modality",
            table.column("Modality").cast(pa.string()),
        )
    return table.to_pandas()


def _collection_paths(root: Path, names: list[str]) -> list[Path]:
    if names:
        return [root / name for name in names]
    if not root.is_dir():
        return []
    return sorted(
        (path for path in root.iterdir() if path.is_dir()),
        key=lambda path: path.name,
    )


def _check_collection(collection: Path) -> bool:
    parquet_dir = collection / "parquet"
    if not parquet_dir.is_dir():
        print(f"no parquet index for {collection.name}", file=sys.stderr)
        return False

    frame = read_index(parquet_dir)
    kind = "dicom" if "SeriesInstanceUID" in frame.columns else "nifti"
    captured = io.StringIO()
    with contextlib.redirect_stdout(captured):
        validated = validate_index(frame, kind, lazy=True)
    if validated is None:
        print(captured.getvalue(), end="")
        return False

    print(f"ok {collection.name} {len(validated)}")
    return True


def main(argv: list[str] | None = None) -> int:
    """Validate named collections, or every collection under ``--root``.

    Exit 0 when every collection passes, 1 when any fail, and 2 when no
    collections are found.
    """
    parser = argparse.ArgumentParser(
        prog="python -m imgindex.validate",
        description="Validate local collection indexes under a root directory.",
    )
    parser.add_argument(
        "names",
        nargs="*",
        metavar="Name",
        help="Collection names to validate. Default: every directory under --root.",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Directory of collection indexes (default: indexed_datasets).",
    )
    args = parser.parse_args(argv)

    collections = _collection_paths(args.root, args.names)
    if not collections:
        print(f"no collections found under {args.root}", file=sys.stderr)
        return 2

    failed = False
    for collection in collections:
        if not _check_collection(collection):
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
