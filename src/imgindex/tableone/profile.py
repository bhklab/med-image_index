"""Column profiles for one collection's analysis tables.

The profile is a description, not a table. It records how full each column
is, what its common values look like, and a hint when the column is a poor
fit for table one (an id, a date, a constant, or free text).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from imgindex.tableone.load import Collection
from imgindex.tableone.parse import looks_like_dicom_age

_IDENTIFIER_TOKENS = frozenset(
    {"id", "ids", "uid", "uids", "filepath", "path", "folder", "folders"}
)
_DATE_NAME_TOKENS = frozenset({"date", "datetime", "timestamp"})
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")
_DICOM_DATE = re.compile(r"^\d{8}$")


def profile_frame(frame: pd.DataFrame) -> dict[str, dict[str, object]]:
    """Profile every column. Keys stay in frame order."""
    return {name: _column_profile(name, frame[name]) for name in frame.columns}


def profile_collection(collection: Collection) -> dict[str, object]:
    """JSON-ready profile of units and, when present, the patient rollup."""
    columns: dict[str, dict[str, dict[str, object]]] = {
        "units": profile_frame(collection.units),
    }
    if collection.patients is not None:
        columns["patients"] = profile_frame(collection.patients)

    return {
        "collection": collection.name,
        "kind": collection.kind,
        "unit_name": collection.unit_name,
        "counts": collection.counts,
        "columns": columns,
    }


def write_profile(profile: dict[str, object], path: Path | None = None) -> Path:
    """Write a profile as JSON. The default path is under ``build/``."""
    if path is None:
        name = str(profile["collection"])
        path = Path("build") / name / "tableone" / "profile.json"

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(profile, indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def _column_profile(name: str, series: pd.Series) -> dict[str, object]:
    missing = _missing_mask(series)
    present = series.loc[~missing]
    n_rows = len(series)
    n_non_null = len(present)
    n_unique = _n_unique(present)

    displayed = present.map(_display)
    top_counts = displayed.value_counts().head(20)
    top = [
        {"value": str(value), "count": int(count)}
        for value, count in top_counts.items()
    ]
    samples = [str(value) for value in displayed.head(5).tolist()]

    if n_rows:
        missing_pct = float(round((n_rows - n_non_null) / n_rows * 100, 4))
    else:
        missing_pct = 0.0

    return {
        "dtype": str(series.dtype),
        "n_non_null": n_non_null,
        "missing_pct": missing_pct,
        "n_unique": n_unique,
        "top": top,
        "samples": samples,
        "hint": _hint(name, series, n_unique, n_non_null),
    }


def _hint(name: str, series: pd.Series, n_unique: int, n_non_null: int) -> str | None:
    # Name first: PatientID is an id even when a collection has few patients.
    if _name_tokens(name) & _IDENTIFIER_TOKENS:
        return "identifier"

    if _is_date(name, series):
        return "date"

    # A one-value column has nothing to tabulate. Checked before the
    # unique-ratio rule so a constant string is not called an identifier.
    if n_unique <= 1:
        return "constant"

    if _is_string_column(series) and _mean_string_length(series) > 80:
        return "free_text"

    if n_non_null > 0 and _is_string_column(series):
        unique_ratio = n_unique / n_non_null
        if unique_ratio > 0.9:
            # Ages are often unique per patient and still a measurement.
            if looks_like_dicom_age(series):
                return None
            return "identifier"

    return None


def _is_date(name: str, series: pd.Series) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True

    if _name_tokens(name) & _DATE_NAME_TOKENS:
        return True

    # Numeric columns such as EchoTime are measurements, not calendar dates.
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return False

    return _values_look_like_dates(series)


def _values_look_like_dates(series: pd.Series) -> bool:
    try:
        present = series.dropna().astype(str).str.strip()
    except (TypeError, ValueError, AttributeError):
        return False

    if present.empty:
        return False

    sample = present.head(50)
    matched = sample.str.match(_ISO_DATE) | sample.str.match(_DICOM_DATE)
    return bool(matched.mean() >= 0.8)


def _is_string_column(series: pd.Series) -> bool:
    if pd.api.types.is_string_dtype(series) and not pd.api.types.is_numeric_dtype(
        series
    ):
        return True

    if series.dtype != object:
        return False

    for value in series.tolist():
        if _cell_missing(value):
            continue
        return isinstance(value, str)

    return False


def _mean_string_length(series: pd.Series) -> float:
    lengths: list[int] = []
    for value in series.tolist():
        if isinstance(value, str):
            lengths.append(len(value))

    if not lengths:
        return 0.0

    return sum(lengths) / len(lengths)


def _n_unique(present: pd.Series) -> int:
    if present.empty:
        return 0

    try:
        return int(present.map(_hashable).nunique(dropna=True))
    except (TypeError, ValueError):
        return int(present.map(_display).nunique(dropna=True))


def _missing_mask(series: pd.Series) -> pd.Series:
    try:
        missing = series.isna()
    except (TypeError, ValueError):
        flags = [_cell_missing(value) for value in series.tolist()]
        return pd.Series(flags, index=series.index)

    if not isinstance(missing, pd.Series):
        missing = pd.Series(list(missing), index=series.index)

    return missing.fillna(False).astype(bool)


def _cell_missing(value: object) -> bool:
    if value is None or value is pd.NA:
        return True
    if isinstance(value, (list, tuple, set, dict)):
        return False

    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False

    return bool(missing) if isinstance(missing, bool) else False


def _display(value: object) -> str:
    if isinstance(value, (list, tuple, set)):
        return ", ".join(str(item) for item in value)

    return str(value)


def _hashable(value: object) -> object:
    if isinstance(value, list):
        return tuple(_hashable(item) for item in value)
    if isinstance(value, set):
        return tuple(sorted((_hashable(item) for item in value), key=str))
    if isinstance(value, dict):
        items = sorted((str(key), _hashable(inner)) for key, inner in value.items())
        return tuple(items)

    return value


def _name_tokens(name: str) -> set[str]:
    spaced = re.sub(r"[_\-./]+", " ", name)
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", spaced)
    spaced = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", spaced)
    return {token.lower() for token in spaced.split() if token}
