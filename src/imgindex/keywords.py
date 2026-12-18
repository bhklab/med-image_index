"""Catch names that were meant to be DICOM keywords but are misspelt.

Config authors (people and agents) name columns. A name may be a DICOM
keyword (``PatientAge``, ``ManufacturerModelName``) or a name of the
collection's own (``LiverVolumeCm3``, ``Site``). Only the near misses are an
error: a name that is not a keyword but differs from one by case or by a
few characters, such as ``KVp`` or ``ManufacturerModel``. The keyword list
and the suggestions come from med-imagetools (``imgtools.dicom.utils``),
which reads pydicom's data dictionary.
"""

from __future__ import annotations

import difflib
from functools import lru_cache

from imgtools.dicom.utils import ALL_DICOM_TAGS, tag_exists

# Close enough that a different name is unlikely to be on purpose:
# SliceThicknes -> SliceThickness (0.96), ManufacturerModel ->
# ManufacturerModelName (0.89). Spacing -> PixelSpacing (0.74) is not flagged.
NEAR_MISS_RATIO = 0.85


@lru_cache(maxsize=1)
def _by_casefold() -> dict[str, str]:
    return {keyword.casefold(): keyword for keyword in ALL_DICOM_TAGS if keyword}


def is_keyword(name: str) -> bool:
    """True when ``name`` is a DICOM keyword, exactly."""
    return bool(name) and tag_exists(name)


@lru_cache(maxsize=4096)
def near_miss(name: str) -> str | None:
    """The keyword ``name`` was probably meant to be, or None.

    None when ``name`` is itself a keyword, or not close to any keyword.
    """
    if not name or is_keyword(name):
        return None
    same_letters = _by_casefold().get(name.casefold())
    if same_letters is not None:
        return same_letters
    close = difflib.get_close_matches(name, ALL_DICOM_TAGS, n=1, cutoff=NEAR_MISS_RATIO)
    return close[0] if close else None


def near_miss_message(name: str, where: str) -> str | None:
    """A "did you mean" message for ``name`` used at ``where``, or None."""
    keyword = near_miss(name)
    if keyword is None:
        return None
    return (
        f"{where}: {name!r} is not a DICOM keyword; did you mean {keyword!r}? "
        "Use the keyword, or a name that is clearly not one."
    )
