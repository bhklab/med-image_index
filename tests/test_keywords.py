"""Near-miss DICOM keyword detection."""

from __future__ import annotations

import pytest

from imgindex.keywords import is_keyword, near_miss, near_miss_message


@pytest.mark.parametrize(
    ("name", "keyword"),
    [
        ("KVp", "KVP"),
        ("patientage", "PatientAge"),
        ("SliceThicknes", "SliceThickness"),
        ("ManufacturerModel", "ManufacturerModelName"),
    ],
)
def test_near_misses_name_the_keyword(name: str, keyword: str) -> None:
    assert near_miss(name) == keyword


@pytest.mark.parametrize(
    "name",
    [
        "PatientAge",
        "ManufacturerModelName",
        "Site",
        "Spacing",
        "ScannerModel",
        "LiverVolumeCm3",
        "ContrastPhase",
        "Sex",
        "",
    ],
)
def test_keywords_and_own_names_pass(name: str) -> None:
    assert near_miss(name) is None


def test_is_keyword_is_exact() -> None:
    assert is_keyword("Manufacturer")
    assert not is_keyword("manufacturer")


def test_message_says_where_and_what() -> None:
    message = near_miss_message("KVp", "metadata.rename")
    assert message is not None
    assert message.startswith("metadata.rename: 'KVp'")
    assert "'KVP'" in message
    assert near_miss_message("Site", "metadata.rename") is None
