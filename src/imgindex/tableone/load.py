"""Load one indexed collection and reduce it to analysis units.

A collection is a hive-partitioned Parquet dataset. NIfTI rows are files
(masks dropped, then one row per image). DICOM rows are series; segmentations
and other derived objects stay in the counts but leave the series table.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd
import pyarrow.dataset as ds

# Not acquisitions. They stay in the series count and come out of the table.
DERIVED_MODALITIES = frozenset(
    {"SEG", "RTSTRUCT", "RTPLAN", "RTDOSE", "REG", "SR", "PR"}
)


@dataclass
class Collection:
    """One collection reduced to the rows a table one would describe."""

    name: str
    kind: Literal["nifti", "dicom"]
    patients: pd.DataFrame | None
    units: pd.DataFrame
    unit_name: Literal["patient", "image", "series"]
    counts: dict[str, int]


def load_collection(root: Path | str, name: str) -> Collection:
    """Read ``<root>/<name>/parquet`` into units and, when possible, patients."""
    parquet_dir = Path(root) / name / "parquet"
    if not parquet_dir.is_dir():
        raise FileNotFoundError(f"no parquet dataset for {name!r} at {parquet_dir}")

    # Modality lives in the hive partition path, so the dataset reader puts it
    # back as a column.
    dataset = ds.dataset(str(parquet_dir), format="parquet", partitioning="hive")
    frame = dataset.to_table().to_pandas()

    if "SeriesInstanceUID" in frame.columns:
        return _load_dicom(name, frame)

    return _load_nifti(name, frame)


def _load_nifti(name: str, frame: pd.DataFrame) -> Collection:
    mask_rows = _mask_rows(frame)
    images = frame.loc[~mask_rows].copy()

    if "SampleID" in images.columns:
        images = images.drop_duplicates(subset=["SampleID"], keep="first")

    images = images.reset_index(drop=True)

    patients = None
    counts: dict[str, int] = {}
    if "PatientID" in images.columns:
        patients = _patients_first_value(images)
        counts["patients"] = int(images["PatientID"].nunique(dropna=True))

    counts["images"] = len(images)
    if "file_type" in frame.columns:
        counts["masks"] = int(mask_rows.sum())

    return Collection(
        name=name,
        kind="nifti",
        patients=patients,
        units=images,
        unit_name="image",
        counts=counts,
    )


def _load_dicom(name: str, frame: pd.DataFrame) -> Collection:
    required = ["PatientID", "StudyInstanceUID", "SeriesInstanceUID"]
    missing = [column for column in required if column not in frame.columns]
    if missing:
        joined = ", ".join(missing)
        raise ValueError(f"{name} looks like DICOM but is missing {joined}")

    derived = _derived_rows(frame)
    # The series table is acquisitions only. ``counts["series"]`` still
    # includes the derived rows, so a segmentation is counted, not dropped.
    units = frame.loc[~derived].reset_index(drop=True)

    counts = {
        "patients": int(frame["PatientID"].nunique(dropna=True)),
        "studies": int(frame["StudyInstanceUID"].nunique(dropna=True)),
        "series": len(frame),
    }
    return Collection(
        name=name,
        kind="dicom",
        patients=_dicom_patients(frame),
        units=units,
        unit_name="series",
        counts=counts,
    )


def _mask_rows(frame: pd.DataFrame) -> pd.Series:
    if "file_type" not in frame.columns:
        return pd.Series(False, index=frame.index)

    flags = frame["file_type"].map(lambda value: value == "mask")
    return flags.fillna(False).astype(bool)


def _derived_rows(frame: pd.DataFrame) -> pd.Series:
    if "Modality" not in frame.columns:
        return pd.Series(False, index=frame.index)

    labels = frame["Modality"].map(_modality_label)
    return labels.isin(DERIVED_MODALITIES)


def _modality_label(value: object) -> str:
    if _cell_missing(value):
        return ""

    return str(value).strip().upper()


def _patients_first_value(frame: pd.DataFrame) -> pd.DataFrame:
    """One row per patient: the first non-null value in each column.

    A later image can fill a column the first image left empty. The first
    image still wins when both have a value.
    """
    columns = [column for column in frame.columns if column != "PatientID"]
    rows: list[dict[str, object]] = []
    grouped = frame.groupby("PatientID", dropna=True, sort=False)

    for patient_id, group in grouped:
        row: dict[str, object] = {"PatientID": patient_id}
        for column in columns:
            row[column] = _first_present(group[column])
        rows.append(row)

    ordered = ["PatientID", *columns]
    if not rows:
        return pd.DataFrame(columns=ordered)

    return pd.DataFrame(rows, columns=ordered)


def _dicom_patients(frame: pd.DataFrame) -> pd.DataFrame:
    """One row per patient over every series, derived objects included."""
    rows: list[dict[str, object]] = []
    grouped = frame.groupby("PatientID", dropna=True, sort=False)

    for patient_id, group in grouped:
        modalities: set[str] = set()
        if "Modality" in group.columns:
            for value in group["Modality"].tolist():
                label = _modality_label(value)
                if label:
                    modalities.add(label)

        rows.append(
            {
                "PatientID": patient_id,
                "n_studies": int(group["StudyInstanceUID"].nunique(dropna=True)),
                "n_series": len(group),
                "modalities": tuple(sorted(modalities)),
            }
        )

    columns = ["PatientID", "n_studies", "n_series", "modalities"]
    if not rows:
        return pd.DataFrame(columns=columns)

    return pd.DataFrame(rows, columns=columns)


def _first_present(values: pd.Series) -> object:
    for value in values.tolist():
        if not _cell_missing(value):
            return value

    return pd.NA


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
