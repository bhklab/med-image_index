"""Loading NIfTI and DICOM collections into analysis units."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from imgindex.tableone.load import _patients_first_value, load_collection
from tests.tableone.conftest import write_collection


def test_nifti_drops_masks_and_duplicate_samples(nifti_root: Path) -> None:
    collection = load_collection(nifti_root, "TinyNifti")

    assert collection.kind == "nifti"
    assert collection.unit_name == "image"
    assert collection.counts == {"patients": 2, "images": 10, "masks": 1}
    assert len(collection.units) == 10
    assert collection.units["SampleID"].is_unique
    assert set(collection.units["file_type"]) == {"image"}
    assert "999Y" not in set(collection.units["PatientAge"])
    assert "Modality" in collection.units.columns


def test_nifti_patient_rollup_uses_first_non_null(nifti_root: Path) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    assert collection.patients is not None

    patients = collection.patients.set_index("PatientID")
    assert list(patients.index) == ["p1", "p2"]
    assert patients.loc["p1", "PatientAge"] == "061Y"
    assert patients.loc["p1", "PatientSex"] == "M"
    assert patients.loc["p2", "PatientSex"] == "F"
    assert patients.loc["p1", "Modality"] in {"CT", "MR"}


def test_first_non_null_keeps_earlier_value_when_both_present() -> None:
    frame = pd.DataFrame(
        {
            "PatientID": ["p1", "p1"],
            "PatientSex": ["M", "F"],
            "PatientAge": [None, "045Y"],
        }
    )
    patients = _patients_first_value(frame).set_index("PatientID")

    assert patients.loc["p1", "PatientSex"] == "M"
    assert patients.loc["p1", "PatientAge"] == "045Y"


def test_nifti_without_patient_id(tmp_path: Path) -> None:
    root = tmp_path / "root"
    write_collection(
        root,
        "NoPatient",
        pd.DataFrame(
            {
                "SampleID": ["s1", "s2"],
                "file_type": ["image", "mask"],
                "Modality": ["CT", "CT"],
            }
        ),
    )
    collection = load_collection(root, "NoPatient")

    assert collection.patients is None
    assert collection.counts == {"images": 1, "masks": 1}
    assert list(collection.units["SampleID"]) == ["s1"]


def test_dicom_drops_derived_series_but_counts_them(dicom_root: Path) -> None:
    collection = load_collection(dicom_root, "TinyDicom")

    assert collection.kind == "dicom"
    assert collection.unit_name == "series"
    assert collection.counts == {"patients": 2, "studies": 3, "series": 5}
    assert set(collection.units["SeriesInstanceUID"]) == {"se1", "se2", "se4"}
    assert set(collection.units["Modality"]) == {"CT", "MR"}

    assert collection.patients is not None
    patients = collection.patients.set_index("PatientID")
    assert int(patients.loc["p1", "n_studies"]) == 2
    assert int(patients.loc["p1", "n_series"]) == 3
    assert patients.loc["p1", "modalities"] == ("CT", "MR", "SEG")
    assert int(patients.loc["p2", "n_series"]) == 2
    assert patients.loc["p2", "modalities"] == ("CT", "SR")


def test_missing_collection_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_collection(tmp_path, "Missing")
