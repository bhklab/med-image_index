"""Column profiles."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from imgindex.tableone.load import load_collection
from imgindex.tableone.profile import profile_collection, profile_frame, write_profile


def test_hints_for_ids_dates_constants_and_text(nifti_root: Path) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    columns = profile_frame(collection.units)

    assert columns["SampleID"]["hint"] == "identifier"
    assert columns["filepath"]["hint"] == "identifier"
    assert columns["Accession"]["hint"] == "identifier"
    assert columns["StudyDate"]["hint"] == "date"
    assert columns["Acquired"]["hint"] == "date"
    assert columns["Manufacturer"]["hint"] == "constant"
    assert columns["Note"]["hint"] == "free_text"
    assert columns["PatientSex"]["hint"] is None
    assert columns["PatientAge"]["hint"] is None
    assert columns["Weight"]["hint"] is None

    sex = columns["PatientSex"]
    assert sex["n_non_null"] == 9
    assert sex["missing_pct"] == 10.0
    assert sex["n_unique"] == 2
    assert len(sex["samples"]) == 5
    assert columns["Manufacturer"]["top"] == [{"value": "Siemens", "count": 10}]


def test_identifier_hint_uses_tokens_not_substrings() -> None:
    frame = pd.DataFrame(
        {
            "valid": ["a", "b", "a"],
            "PatientID": ["p1", "p2", "p3"],
            "EchoTime": [1.5, 2.5, 3.5],
        }
    )
    columns = profile_frame(frame)

    assert columns["valid"]["hint"] is None
    assert columns["PatientID"]["hint"] == "identifier"
    assert columns["EchoTime"]["hint"] is None


def test_top_values_are_capped_and_samples_are_strings() -> None:
    frame = pd.DataFrame({"label": [f"v{index % 25}" for index in range(40)]})
    column = profile_frame(frame)["label"]

    assert len(column["top"]) == 20
    assert len(column["samples"]) == 5
    assert all(isinstance(item["value"], str) for item in column["top"])


def test_profile_collection_is_json_ready(nifti_root: Path, dicom_root: Path) -> None:
    nifti = profile_collection(load_collection(nifti_root, "TinyNifti"))
    dicom = profile_collection(load_collection(dicom_root, "TinyDicom"))

    assert nifti["collection"] == "TinyNifti"
    assert nifti["kind"] == "nifti"
    assert nifti["unit_name"] == "image"
    assert nifti["counts"]["images"] == 10
    assert "PatientSex" in nifti["columns"]["units"]
    assert "PatientSex" in nifti["columns"]["patients"]

    assert dicom["kind"] == "dicom"
    assert "patients" in dicom["columns"]
    json.dumps(nifti)
    json.dumps(dicom)


def test_nifti_without_patients_omits_that_block(tmp_path: Path) -> None:
    from tests.tableone.conftest import write_collection

    root = tmp_path / "root"
    write_collection(
        root,
        "NoPatient",
        pd.DataFrame(
            {
                "SampleID": ["s1"],
                "file_type": ["image"],
                "Modality": ["MR"],
            }
        ),
    )
    profile = profile_collection(load_collection(root, "NoPatient"))

    assert "patients" not in profile["columns"]


def test_write_profile_default_location(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    path = write_profile({"collection": "X", "columns": {}})
    expected = tmp_path / "build" / "X" / "tableone" / "profile.json"

    assert path.resolve() == expected
    assert json.loads(expected.read_text(encoding="utf-8"))["collection"] == "X"
