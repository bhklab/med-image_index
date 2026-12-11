"""Parsers for values that show up in index columns.

DICOM stores age as an age string (``061Y``), not a number. The parsers here
turn those cells into something a table can aggregate. Anything that is not a
real value becomes missing.
"""

from __future__ import annotations

import numbers
import re
from collections.abc import Callable

import pandas as pd

# Tokens that mean "no value", in any case. Checked after stripping whitespace.
NA_TOKENS = frozenset(
    {
        "",
        "na",
        "n/a",
        "nan",
        "none",
        "null",
        "unknown",
        "unk",
        "-",
        ".",
        "nat",
    }
)

# DICOM age (AS) is a count plus a unit. Days and weeks use a 365.25-day year
# so a year of weeks lines up with a year of days; a month is 1/12 of a year.
_DICOM_AGE = re.compile(r"^(\d+(?:\.\d+)?)([DWMY])$", re.IGNORECASE)
_DICOM_AGE_PATTERN = r"^\d+(?:\.\d+)?[DWMY]$"
_TO_YEARS = {
    "D": 1.0 / 365.25,
    "W": 7.0 / 365.25,
    "M": 1.0 / 12.0,
    "Y": 1.0,
}


def is_missing(value: object) -> bool:
    """Whether a cell should be treated as missing."""
    if value is None or value is pd.NA:
        return True
    if isinstance(value, str):
        return value.strip().lower() in NA_TOKENS
    if isinstance(value, (list, tuple, set, dict)):
        return False

    try:
        missing = pd.isna(value)
    except (TypeError, ValueError):
        return False

    return bool(missing) if isinstance(missing, bool) else False


def dicom_age(value: object) -> float:
    """Convert a DICOM age string to years.

    ``061Y`` is 61 years. ``D``, ``W`` and ``M`` are converted to years.
    A plain number such as ``67.0`` is that many years. Null and garbage
    become NaN.
    """
    if isinstance(value, bool) or is_missing(value):
        return float("nan")

    if isinstance(value, numbers.Real):
        return float(value)

    text = str(value).strip()
    if text.lower() in NA_TOKENS:
        return float("nan")

    match = _DICOM_AGE.match(text)
    if match is not None:
        amount = float(match.group(1))
        unit = match.group(2).upper()
        return amount * _TO_YEARS[unit]

    return to_float(text)


def to_float(value: object) -> float:
    """Parse one number. Unparseable cells become NaN."""
    if isinstance(value, bool) or is_missing(value):
        return float("nan")

    if isinstance(value, numbers.Real):
        return float(value)

    text = str(value).strip()
    if text.lower() in NA_TOKENS:
        return float("nan")

    try:
        return float(text)
    except ValueError:
        return float("nan")


def to_str(value: object) -> str | None:
    """String form of one cell, or None when it is missing."""
    if is_missing(value):
        return None

    text = str(value).strip()
    if text.lower() in NA_TOKENS:
        return None

    return text


def looks_like_dicom_age(values: pd.Series) -> bool:
    """Whether the present values are mostly DICOM age strings.

    A bare number does not count. The suffix (``Y``, ``M``, ``W``, ``D``) is
    what distinguishes an age string from an ordinary numeric column.
    """
    try:
        present = values.dropna()
    except (TypeError, ValueError):
        return False

    if present.empty:
        return False

    try:
        text = present.astype(str).str.strip()
    except (TypeError, ValueError, AttributeError):
        return False

    text = text[~text.str.lower().isin(NA_TOKENS)]
    if text.empty:
        return False

    return bool(text.str.match(_DICOM_AGE_PATTERN, case=False).mean() >= 0.8)


PARSERS: dict[str, Callable[[object], object]] = {
    "dicom_age": dicom_age,
    "float": to_float,
    "str": to_str,
}
