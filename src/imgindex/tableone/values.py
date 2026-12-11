"""Distinct values of one column, across one collection or the whole index.

The units table is always counted. The patient table is counted as well
when it has the column, unless the caller asked for units only. A NIfTI
patient row is a rollup of the images, so a value that is on both tables
is counted twice. ``NA_TOKENS`` are missing and are not values.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from imgindex.tableone.load import Collection
from imgindex.tableone.parse import to_str

# The tsv names every collection up to this many, alphabetical. The count
# column still says how many collections had the value.
_PREVIEW = 5


@dataclass(frozen=True)
class ValueRow:
    """One distinct spelling and where it showed up."""

    value: str
    count: int
    n_collections: int
    collections: tuple[str, ...]


@dataclass
class _Tally:
    count: int
    names: list[str]


def tables_for(
    collection: Collection, column: str, units_only: bool
) -> list[pd.DataFrame]:
    """Tables whose rows count toward ``column``.

    Units first, then patients. An empty list means the column is on
    neither table the caller asked for.
    """
    tables: list[pd.DataFrame] = []
    if column in collection.units.columns:
        tables.append(collection.units)

    if (
        not units_only
        and collection.patients is not None
        and column in collection.patients.columns
    ):
        tables.append(collection.patients)

    return tables


def count_column(
    loaded: list[tuple[str, Collection]],
    column: str,
    *,
    units_only: bool,
) -> list[ValueRow]:
    """Count stripped, non-missing values. Highest count first."""
    totals: dict[str, _Tally] = {}
    for name, collection in loaded:
        for value, count in _count_one(collection, column, units_only).items():
            bucket = totals.get(value)
            if bucket is None:
                totals[value] = _Tally(count, [name])
            else:
                bucket.count += count
                bucket.names.append(name)

    ordered = sorted(totals, key=lambda value: (-totals[value].count, value))
    rows: list[ValueRow] = []
    for value in ordered:
        bucket = totals[value]
        # Alphabetical, so the preview does not depend on discovery order.
        names = sorted(bucket.names)
        rows.append(
            ValueRow(
                value=value,
                count=bucket.count,
                n_collections=len(names),
                collections=tuple(names[:_PREVIEW]),
            )
        )

    return rows


def write_values(
    path: Path,
    rows: list[ValueRow],
    lookup: dict[str, str] | None,
) -> int:
    """Write the tsv. Return how many rows the lookup does not cover.

    ``lookup`` is a casefolded spelling to its canonical label, as from
    ``shared_lookup``. Without a lookup the file has no ``maps_to`` column
    and the return value is 0.
    """
    header = ["value", "count", "n_collections", "collections"]
    if lookup is not None:
        header.append("maps_to")

    lines = ["\t".join(header)]
    unmapped = 0
    for row in rows:
        fields = [
            _cell(row.value),
            str(row.count),
            str(row.n_collections),
            ";".join(row.collections),
        ]
        if lookup is not None:
            label = lookup.get(row.value.casefold(), "")
            if not label:
                unmapped += 1
            fields.append(_cell(label))
        lines.append("\t".join(fields))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return unmapped


def _count_one(collection: Collection, column: str, units_only: bool) -> dict[str, int]:
    counts: dict[str, int] = {}
    for table in tables_for(collection, column, units_only):
        for cell in table[column].tolist():
            text = to_str(cell)
            if text is None:
                continue
            counts[text] = counts.get(text, 0) + 1

    return counts


def _cell(text: str) -> str:
    return text.replace("\t", " ").replace("\r", " ").replace("\n", " ")
