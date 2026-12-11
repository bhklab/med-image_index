"""Build a patient table and a unit table for one collection."""

from __future__ import annotations

import warnings as _warnings
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from imgindex.tableone.config import TableOneConfig, Variable, load_canonical_names
from imgindex.tableone.load import Collection
from imgindex.tableone.normalise import Folded, Unmapped, apply_variables, fold_levels
from tableone import TableOne

_UNIT_TITLES = {
    "patient": "Patients",
    "image": "Images",
    "series": "Series",
}


@dataclass
class BuildResult:
    """The tables for one collection, plus everything the report needs."""

    name: str
    kind: str
    counts: dict[str, int]
    patients: TableOne | None
    units: TableOne | None
    patients_title: str | None
    units_title: str | None
    patients_unit: str | None
    units_unit: str | None
    patients_n: int | None
    units_n: int | None
    units_groupby: str | None
    unmapped: list[Unmapped]
    warnings: list[str]
    folded: list[Folded]


def build_tables(
    collection: Collection,
    cfg: TableOneConfig,
    repo_root: str | Path,
) -> BuildResult:
    """Summarise patient-level and unit-level variables.

    Patient-level variables use ``collection.patients`` when that table
    exists, and the unit table otherwise. ``groupby`` is applied only to the
    unit table, and only when that column is present there. A name that is
    not in ``tableone/variables.yaml`` is a warning, not a failure.
    """
    repo_root = Path(repo_root)
    warnings = _unknown_names(cfg, repo_root)
    patient_variables = [item for item in cfg.variables if item.level == "patient"]
    unit_variables = [item for item in cfg.variables if item.level == "unit"]
    unmapped: list[Unmapped] = []
    folded: list[Folded] = []

    patients = None
    patients_title = None
    patients_unit = None
    patients_n = None
    if patient_variables:
        if collection.patients is not None:
            patient_frame: pd.DataFrame = collection.patients
            patients_unit = "patient"
            patients_title = _UNIT_TITLES["patient"]
        else:
            patient_frame = collection.units
            patients_unit = collection.unit_name
            patients_title = _patient_title(collection.unit_name)
            warnings.append(
                "patient variables summarised per "
                f"{collection.unit_name}; this collection has no patient table"
            )

        patients, patients_n, _, found, collapsed = _section(
            patient_frame,
            patient_variables,
            None,
            repo_root,
            warnings,
        )
        unmapped.extend(found)
        folded.extend(collapsed)
        if patients is None:
            patients_title = None
            patients_unit = None
            patients_n = None

    units = None
    units_title = None
    units_unit = None
    units_n = None
    units_groupby = None
    if unit_variables:
        units, units_n, units_groupby, found, collapsed = _section(
            collection.units,
            unit_variables,
            cfg.groupby,
            repo_root,
            warnings,
        )
        unmapped.extend(found)
        folded.extend(collapsed)
        if units is not None:
            units_title = _UNIT_TITLES[collection.unit_name]
            units_unit = collection.unit_name
        else:
            units_groupby = None

    unmapped.sort(key=lambda item: (-item.count, item.variable, item.raw_value))
    return BuildResult(
        name=collection.name,
        kind=collection.kind,
        counts=dict(collection.counts),
        patients=patients,
        units=units,
        patients_title=patients_title,
        units_title=units_title,
        patients_unit=patients_unit,
        units_unit=units_unit,
        patients_n=patients_n,
        units_n=units_n,
        units_groupby=units_groupby,
        unmapped=unmapped,
        warnings=warnings,
        folded=folded,
    )


def _section(
    frame: pd.DataFrame,
    variables: list[Variable],
    groupby: str | None,
    repo_root: Path,
    warnings: list[str],
) -> tuple[TableOne | None, int | None, str | None, list[Unmapped], list[Folded]]:
    prepared, unmapped = apply_variables(frame, variables, repo_root)
    present = []
    for item in variables:
        if item.as_ not in prepared.columns:
            continue
        # A column with no values (all null, or every row outside its
        # modalities) has nothing to summarise; say so rather than print NaN.
        if not prepared[item.as_].notna().any():
            warnings.append(f"{item.as_}: no values in this collection; left out")
            continue
        present.append(item)
    if not present:
        return None, None, None, unmapped, []

    categorical = [item.as_ for item in present if item.type == "categorical"]
    prepared, folded = fold_levels(prepared, categorical)
    table_frame = prepared.reset_index(drop=True)
    used_groupby = _attach_groupby(frame, table_frame, groupby, warnings)

    columns = [item.as_ for item in present]
    continuous = [item.as_ for item in present if item.type == "continuous"]
    nonnormal = [
        item.as_ for item in present if item.type == "continuous" and item.nonnormal
    ]
    # Empty groups (KVP within MR, say) make numpy warn about all-NaN slices;
    # tableone already shows them as blank cells.
    with _warnings.catch_warnings():
        _warnings.simplefilter("ignore", RuntimeWarning)
        table = _table_one(
            table_frame,
            columns,
            categorical,
            continuous,
            used_groupby,
            nonnormal,
        )
    return table, len(table_frame), used_groupby, unmapped, folded


def _table_one(
    table_frame: pd.DataFrame,
    columns: list[str],
    categorical: list[str],
    continuous: list[str],
    used_groupby: str | None,
    nonnormal: list[str],
) -> TableOne:
    return TableOne(
        table_frame,
        columns=columns,
        categorical=categorical,
        continuous=continuous,
        groupby=used_groupby,
        nonnormal=nonnormal,
        pval=False,
        missing=True,
        rename=None,
        # tableone 0.9 treats a null categorical as the string "None" unless
        # this is off, which would hide what ``missing=True`` shows.
        include_null=False,
    )


def _attach_groupby(
    source: pd.DataFrame,
    table_frame: pd.DataFrame,
    groupby: str | None,
    warnings: list[str],
) -> str | None:
    if not groupby:
        return None

    if groupby not in source.columns:
        warnings.append(
            f"groupby {groupby!r} is not a column of this table; the table is not grouped"
        )
        return None

    if groupby in table_frame.columns:
        warnings.append(
            f"groupby {groupby!r} is also a summarised column; the table is not grouped"
        )
        return None

    table_frame[groupby] = source[groupby].reset_index(drop=True).to_numpy()
    return groupby


def _patient_title(unit_name: str) -> str:
    return f"{_UNIT_TITLES[unit_name]} (patient variables)"


def _unknown_names(cfg: TableOneConfig, repo_root: Path) -> list[str]:
    names = load_canonical_names(repo_root)
    if names is None:
        return ["tableone/variables.yaml is missing; canonical names were not checked"]

    warnings: list[str] = []
    seen: set[str] = set()
    for variable in cfg.variables:
        if variable.as_ in seen:
            continue
        seen.add(variable.as_)
        if variable.as_ not in names:
            warnings.append(f"{variable.as_} is not listed in tableone/variables.yaml")

    return warnings
