"""Resolving a NIfTI config and merging a DICOM override."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from imgindex.tableone.config import (
    TableOneConfig,
    Variable,
    dump_config,
    load_canonical_names,
    load_config,
    resolve_config,
)
from imgindex.tableone.load import Collection, load_collection

REPO = Path(__file__).resolve().parents[2]


def test_nifti_without_config_names_the_draft(nifti_root: Path, tmp_path: Path) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    try:
        resolve_config(collection, tmp_path)
    except FileNotFoundError as exc:
        message = str(exc)
    else:
        raise AssertionError("missing NIfTI config should fail")

    assert "build/TinyNifti/tableone/draft.yaml" in message
    assert "Run profile" in message


def test_nifti_config_is_read_from_the_collection(
    nifti_root: Path, tmp_path: Path
) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    path = tmp_path / "collections" / "TinyNifti" / "tableone.yaml"
    path.parent.mkdir(parents=True)
    path.write_text(
        yaml.safe_dump(
            {
                "unit": "image",
                "variables": [
                    {
                        "source": "PatientAge",
                        "as": "Age",
                        "type": "continuous",
                        "level": "patient",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    cfg = resolve_config(collection, tmp_path)

    assert cfg.collection == "TinyNifti"
    assert cfg.variables[0].as_ == "Age"
    assert cfg.variables[0].level == "patient"


def test_shipped_dicom_config_and_canonical_names(dicom_root: Path) -> None:
    collection = load_collection(dicom_root, "TinyDicom")
    cfg = resolve_config(collection, REPO)
    by_as = {variable.as_: variable for variable in cfg.variables}

    assert cfg.collection == "TinyDicom"
    assert cfg.unit == "series"
    assert cfg.groupby == "Modality"
    assert by_as["Manufacturer"].map == "manufacturer"
    assert by_as["Manufacturer"].source == "Manufacturer"
    assert by_as["ScannerModel"].source == "ManufacturerModelName"
    assert by_as["SliceThickness"].nonnormal is True
    assert by_as["SliceThickness"].type == "continuous"
    assert by_as["KVP"].modalities == ["CT"]
    assert by_as["KVP"].nonnormal is True
    assert by_as["MagneticFieldStrength"].modalities == ["MR"]
    assert by_as["Radiopharmaceutical"].modalities == ["PT"]
    assert by_as["Radiopharmaceutical"].type == "categorical"
    assert by_as["Contrast"].source == "ContrastBolusAgent"
    assert by_as["Contrast"].modalities == ["CT", "MR"]
    assert by_as["BodyPart"].source == "BodyPartExamined"
    assert all(variable.optional for variable in cfg.variables)
    assert all(variable.level == "unit" for variable in cfg.variables)
    # A subset: curating collections adds names, and that must not break this.
    assert load_canonical_names(REPO) >= {
        "Age",
        "Sex",
        "Weight",
        "Manufacturer",
        "ScannerModel",
        "SliceThickness",
        "KVP",
        "MagneticFieldStrength",
        "Radiopharmaceutical",
        "Contrast",
        "BodyPart",
        "ContrastPhase",
        "Split",
        "Modality",
        "Site",
        "Task",
        "Sequence",
        "Timepoint",
        "Subset",
        "LabelState",
        "BMI",
        "Malignancy",
        "Histology",
        "TStage",
        "NStage",
        "MStage",
        "Grade",
        "SmokingHistory",
        "RiskCategory",
        "Pathology",
        "PathologyLocation",
        "StudyType",
        "Diagnosis",
        "ReferenceStandard",
        "Tumor",
        "Country",
        "DataSource",
        "LiverVolume",
        "PancreasVolume",
        "KidneyVolume",
        "SpleenVolume",
    }


def test_dicom_override_replaces_appends_and_drops(
    dicom_root: Path, tmp_path: Path
) -> None:
    loaded = load_collection(dicom_root, "TinyDicom")
    _write_shared(tmp_path)
    _write_override(
        tmp_path,
        "TinyDicom",
        {
            "groupby": None,
            "drop": ["SliceThickness"],
            "variables": [
                {
                    "source": "Maker",
                    "as": "Manufacturer",
                    "type": "categorical",
                    "map": "manufacturer",
                },
                {
                    "source": "Agent",
                    "as": "Contrast",
                    "type": "categorical",
                    "optional": True,
                },
            ],
        },
    )
    kept = resolve_config(loaded, tmp_path)

    assert [variable.as_ for variable in kept.variables] == [
        "Manufacturer",
        "KVP",
        "Contrast",
    ]
    assert kept.variables[0].source == "Maker"
    assert kept.variables[0].map == "manufacturer"
    assert kept.groupby == "Modality"
    assert kept.variables[2].optional is True

    other = Collection(
        name="OtherDicom",
        kind=loaded.kind,
        patients=loaded.patients,
        units=loaded.units,
        unit_name=loaded.unit_name,
        counts=loaded.counts,
    )
    _write_override(tmp_path, "OtherDicom", {"groupby": "BodyPart"})
    changed = resolve_config(other, tmp_path)

    assert changed.groupby == "BodyPart"
    assert [variable.as_ for variable in changed.variables] == [
        "Manufacturer",
        "SliceThickness",
        "KVP",
    ]


def test_new_variable_fields_roundtrip(tmp_path: Path) -> None:
    cfg = TableOneConfig(
        collection=None,
        unit="series",
        groupby="Modality",
        variables=[
            Variable(
                source="KVP",
                as_="KVP",
                type="continuous",
                nonnormal=True,
                modalities=["CT"],
                optional=True,
                map="kvp",
            )
        ],
    )
    path = dump_config(cfg, tmp_path / "dicom.yaml")
    text = path.read_text(encoding="utf-8")

    assert "collection:" not in text
    assert "nonnormal: true" in text
    assert "optional: true" in text
    assert "map: kvp" in text
    loaded = load_config(path)
    assert loaded.collection is None
    assert loaded.variables[0].modalities == ["CT"]
    assert loaded.variables[0].map == "kvp"
    assert loaded.variables[0].nonnormal is True


def test_dicom_source_that_misspells_a_keyword_is_an_error(
    dicom_root: Path, tmp_path: Path
) -> None:
    loaded = load_collection(dicom_root, "TinyDicom")
    _write_shared(tmp_path)
    _write_override(
        tmp_path,
        "TinyDicom",
        {
            "variables": [
                {
                    "source": "Radiopharmaceutcal",
                    "as": "Radiopharmaceutical",
                    "type": "categorical",
                    "optional": True,
                }
            ]
        },
    )
    with pytest.raises(ValueError, match="did you mean 'Radiopharmaceutical'"):
        resolve_config(loaded, tmp_path)


def _write_shared(repo: Path) -> None:
    path = repo / "tableone" / "dicom.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            {
                "unit": "series",
                "groupby": "Modality",
                "variables": [
                    {
                        "source": "Manufacturer",
                        "as": "Manufacturer",
                        "type": "categorical",
                    },
                    {
                        "source": "SliceThickness",
                        "as": "SliceThickness",
                        "type": "continuous",
                        "nonnormal": True,
                    },
                    {
                        "source": "KVP",
                        "as": "KVP",
                        "type": "continuous",
                        "modalities": ["CT"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def _write_override(repo: Path, name: str, payload: dict[str, object]) -> None:
    path = repo / "collections" / "tcia" / name / "tableone.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
