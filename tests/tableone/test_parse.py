"""Value parsers."""

from __future__ import annotations

import math

import pandas as pd

from imgindex.tableone.parse import NA_TOKENS, PARSERS, dicom_age, looks_like_dicom_age


def test_dicom_age_years_and_plain_numbers() -> None:
    assert dicom_age("061Y") == 61.0
    assert dicom_age(" 061y ") == 61.0
    assert dicom_age("67.0") == 67.0
    assert dicom_age("67") == 67.0
    assert dicom_age(67) == 67.0


def test_dicom_age_converts_other_units_to_years() -> None:
    assert dicom_age("6M") == 0.5
    assert dicom_age("10D") == 10 / 365.25
    assert dicom_age("2W") == 14 / 365.25


def test_dicom_age_missing_and_garbage() -> None:
    assert math.isnan(dicom_age(None))
    assert math.isnan(dicom_age("n/a"))
    assert math.isnan(dicom_age("nope"))
    assert math.isnan(dicom_age(True))
    assert "n/a" in NA_TOKENS
    assert "unknown" in NA_TOKENS


def test_float_and_str_parsers() -> None:
    assert PARSERS["float"]("67.5") == 67.5
    assert math.isnan(PARSERS["float"]("abc"))
    assert math.isnan(PARSERS["float"]("061Y"))
    assert PARSERS["str"]("  M ") == "M"
    assert PARSERS["str"]("n/a") is None
    assert set(PARSERS) == {"dicom_age", "float", "str"}


def test_looks_like_dicom_age() -> None:
    ages = pd.Series(["061Y", None, "045Y", "003M"])
    plain = pd.Series(["67.0", "68", "69.5"])

    assert looks_like_dicom_age(ages)
    assert not looks_like_dicom_age(plain)
