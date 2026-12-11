"""Draft a table-one config from a loaded collection.

Jarvais can split columns into categorical, continuous, date and boolean.
Importing it also imports autogluon and torch, so the import stays inside the
function and a small heuristic covers the environment that does not have it.
"""

from __future__ import annotations

from collections.abc import Callable

import pandas as pd

from imgindex.tableone.config import TableOneConfig, Variable
from imgindex.tableone.load import Collection
from imgindex.tableone.parse import looks_like_dicom_age
from imgindex.tableone.profile import profile_frame

# Structural columns of the index. They identify a row; they are not variables.
INDEX_COLUMNS = frozenset(
    {
        "SampleID",
        "filepath",
        "folder",
        "file_type",
        "SeriesInstanceUID",
        "StudyInstanceUID",
        "FrameOfReferenceUID",
        "PatientID",
        "Category",
        "Licence",
        "instances",
    }
)

_EXCLUDED_HINTS = frozenset({"identifier", "free_text", "date", "constant"})

# DICOM TM columns hold a clock time (HHMMSS), not a measurement. EchoTime,
# RepetitionTime and the like are durations and stay in.
TIME_OF_DAY_COLUMNS = frozenset(
    {
        "AcquisitionTime",
        "ContentTime",
        "InstanceCreationTime",
        "SeriesTime",
        "StudyTime",
        "StructureSetTime",
        "RTPlanTime",
        "ContrastBolusStartTime",
        "ContrastBolusStopTime",
        "RadiopharmaceuticalStartTime",
        "RadiopharmaceuticalStopTime",
    }
)


def draft_config(collection: Collection) -> TableOneConfig:
    """Choose variables and exclusions. Does not invent value maps."""
    stats = profile_frame(collection.units)
    kinds = _column_kinds(collection.units)
    variables: list[Variable] = []
    exclude: dict[str, str] = {}

    for name in collection.units.columns:
        hint = stats[name]["hint"]
        if _is_index_column(name):
            exclude[name] = "index"
            continue

        if hint in _EXCLUDED_HINTS:
            exclude[name] = str(hint)
            continue

        if name in TIME_OF_DAY_COLUMNS:
            exclude[name] = "time of day"
            continue

        # An age string is a number once it is parsed, even when the text
        # has few distinct values and would otherwise look categorical.
        if looks_like_dicom_age(collection.units[name]):
            variables.append(
                Variable(
                    source=name,
                    as_=name,
                    type="continuous",
                    parse="dicom_age",
                )
            )
            continue

        kind = kinds.get(name)
        if kind == "date":
            exclude[name] = "date"
            continue

        if kind in {"continuous", "categorical"}:
            variables.append(Variable(source=name, as_=name, type=kind))
            continue

        # Every column ends up in variables or exclude, so none disappears
        # without a reason the reviewer can see.
        exclude[name] = "unclassified"

    return TableOneConfig(
        collection=collection.name,
        unit=collection.unit_name,
        groupby=None,
        variables=variables,
        exclude=exclude,
    )


def _is_index_column(name: str) -> bool:
    if name in INDEX_COLUMNS:
        return True

    return name.lower().endswith(("uid", "uids"))


def _column_kinds(frame: pd.DataFrame) -> dict[str, str]:
    infer_types = _import_infer_types()
    if infer_types is None:
        return _heuristic_kinds(frame)

    categorical, continuous, date, boolean = infer_types(frame)
    kinds: dict[str, str] = {}
    for name in date:
        kinds[str(name)] = "date"
    for name in continuous:
        kinds.setdefault(str(name), "continuous")
    for name in list(categorical) + list(boolean):
        kinds.setdefault(str(name), "categorical")

    return kinds


def _import_infer_types() -> (
    Callable[..., tuple[object, object, object, object]] | None
):
    try:
        from jarvais.analyzer._utils import infer_types
    except ImportError:
        return None

    return infer_types


def _heuristic_kinds(frame: pd.DataFrame) -> dict[str, str]:
    """Numeric columns are continuous; short string columns are categorical."""
    kinds: dict[str, str] = {}
    for name in frame.columns:
        series = frame[name]
        if pd.api.types.is_bool_dtype(series):
            kinds[name] = "categorical"
            continue

        if pd.api.types.is_numeric_dtype(series):
            kinds[name] = "continuous"
            continue

        if pd.api.types.is_datetime64_any_dtype(series):
            kinds[name] = "date"
            continue

        n_unique = _n_unique(series)
        if n_unique <= 20:
            kinds[name] = "categorical"

    return kinds


def _n_unique(series: pd.Series) -> int:
    try:
        return int(series.nunique(dropna=True))
    except TypeError:
        return int(series.map(_hashable).nunique(dropna=True))


def _hashable(value: object) -> object:
    if isinstance(value, list):
        return tuple(value)
    if isinstance(value, set):
        return tuple(sorted(value, key=str))
    if isinstance(value, dict):
        return tuple(sorted(value.items(), key=lambda item: str(item[0])))

    return value
