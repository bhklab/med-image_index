"""Tiny hive-partitioned Parquet collections for table-one tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from imgindex.parquet import csv_to_parquet


def write_collection(root: Path, name: str, frame: pd.DataFrame) -> None:
    csv_to_parquet(frame, root / name / "parquet")


def nifti_frame() -> pd.DataFrame:
    """Ten images, one duplicate sample, and one mask.

    Patient 1's first image leaves sex empty so the patient rollup has to
    take sex from a later image. The duplicate of that sample carries a
    different age and must not survive de-duplication.
    """
    rows: list[dict[str, object]] = []
    for index in range(1, 11):
        patient = "p1" if index <= 5 else "p2"
        rows.append(
            {
                "SampleID": f"s{index}",
                "file_type": "image",
                "PatientID": patient,
                "PatientAge": "061Y" if patient == "p1" else "045Y",
                "PatientSex": None if index == 1 else ("M" if patient == "p1" else "F"),
                "Weight": 60 + index,
                "StudyDate": "20200101" if patient == "p1" else "20210101",
                "Acquired": "2020-05-01" if patient == "p1" else "2020-06-01",
                "Note": f"note {index} " + ("n" * 120),
                "Manufacturer": "Siemens",
                "Accession": f"acc-{index}",
                "filepath": f"/data/s{index}.nii.gz",
                "folder": "images",
                "Modality": "CT" if index % 2 else "MR",
                "instances": 1,
                "Licence": "CC-BY-4.0",
            }
        )

    duplicate = dict(rows[0])
    duplicate["PatientSex"] = "F"
    duplicate["PatientAge"] = "999Y"
    duplicate["filepath"] = "/data/s1-dup.nii.gz"
    rows.insert(1, duplicate)

    mask = dict(rows[0])
    mask["SampleID"] = "mask1"
    mask["file_type"] = "mask"
    mask["filepath"] = "/data/mask1.nii.gz"
    rows.append(mask)
    return pd.DataFrame(rows)


def dicom_frame() -> pd.DataFrame:
    """Five series, two of them derived objects (SEG and SR)."""
    specs = [
        ("p1", "st1", "se1", "CT", "M"),
        ("p1", "st1", "se2", "MR", "M"),
        ("p1", "st2", "se3", "SEG", "M"),
        ("p2", "st3", "se4", "CT", "F"),
        ("p2", "st3", "se5", "SR", "F"),
    ]
    rows = []
    for patient, study, series, modality, sex in specs:
        rows.append(
            {
                "PatientID": patient,
                "StudyInstanceUID": study,
                "SeriesInstanceUID": series,
                "FrameOfReferenceUID": f"for-{series}",
                "DoseUID": f"dose-{series}",
                "Modality": modality,
                "PatientSex": sex,
                "PatientAge": "050Y" if patient == "p1" else "067Y",
                "PatientWeight": 70.0 if patient == "p1" else 80.0,
                "Category": "cancer",
            }
        )
    return pd.DataFrame(rows)


@pytest.fixture
def nifti_root(tmp_path: Path) -> Path:
    root = tmp_path / "nifti"
    write_collection(root, "TinyNifti", nifti_frame())
    return root


@pytest.fixture
def dicom_root(tmp_path: Path) -> Path:
    root = tmp_path / "dicom"
    write_collection(root, "TinyDicom", dicom_frame())
    return root


def maps_frame() -> pd.DataFrame:
    """Sex and manufacturer spellings, including one missing token and one unknown."""
    sexes = ["M", "X", "female", "O", "unknown", "m"]
    makers = [
        "SIEMENS",
        "Acme",
        "GE MEDICAL SYSTEMS",
        "TOSHIBA",
        "Canon Medical Systems",
        "Siemens Healthineers",
    ]
    rows = []
    for index, (sex, maker) in enumerate(zip(sexes, makers, strict=True)):
        rows.append(
            {
                "SampleID": f"s{index}",
                "file_type": "image",
                "PatientID": f"p{index}",
                "PatientSex": sex,
                "Manufacturer": maker,
                "Modality": "CT" if index % 2 == 0 else "MR",
                "filepath": f"/data/s{index}.nii.gz",
                "folder": "images",
            }
        )
    return pd.DataFrame(rows)


def kvp_frame() -> pd.DataFrame:
    """Four series for the modality filter.

    The MR row carries a kVp that must become missing. ``ct`` is lowercase
    on purpose. ``Code`` is only meaningful on CT rows.
    """
    specs = [
        ("p1", "st1", "se1", "CT", 120.0, "X"),
        ("p1", "st1", "se2", "MR", 999.0, "X"),
        ("p2", "st2", "se3", "ct", 100.0, "ok"),
        ("p2", "st2", "se4", "PT", None, "X"),
    ]
    rows = []
    for patient, study, series, modality, kvp, code in specs:
        rows.append(
            {
                "PatientID": patient,
                "StudyInstanceUID": study,
                "SeriesInstanceUID": series,
                "Modality": modality,
                "KVP": kvp,
                "Code": code,
            }
        )
    return pd.DataFrame(rows)


def wide_frame() -> pd.DataFrame:
    """Thirty-one images, each with its own region label."""
    rows = []
    for index in range(31):
        rows.append(
            {
                "SampleID": f"s{index:02d}",
                "file_type": "image",
                "Modality": "CT",
                "Region": f"L{index:02d}",
                "filepath": f"/data/s{index:02d}.nii.gz",
                "folder": "images",
            }
        )
    return pd.DataFrame(rows)


def images_only_frame() -> pd.DataFrame:
    """Images with no patient identifier, so there is no patient table."""
    return pd.DataFrame(
        {
            "SampleID": ["s1", "s2"],
            "file_type": ["image", "image"],
            "PatientSex": ["M", "F"],
            "Modality": ["CT", "MR"],
            "filepath": ["/data/s1.nii.gz", "/data/s2.nii.gz"],
            "folder": ["images", "images"],
        }
    )


@pytest.fixture
def maps_root(tmp_path: Path) -> Path:
    root = tmp_path / "maps"
    write_collection(root, "TinyMaps", maps_frame())
    return root


@pytest.fixture
def kvp_root(tmp_path: Path) -> Path:
    root = tmp_path / "kvp"
    write_collection(root, "TinyKvp", kvp_frame())
    return root


@pytest.fixture
def wide_root(tmp_path: Path) -> Path:
    root = tmp_path / "wide"
    write_collection(root, "TinyWide", wide_frame())
    return root


@pytest.fixture
def images_root(tmp_path: Path) -> Path:
    root = tmp_path / "images"
    write_collection(root, "TinyImages", images_only_frame())
    return root
