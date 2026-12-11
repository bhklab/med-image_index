"""Building and rendering the two table-one sections."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import yaml

from imgindex.tableone.build import build_tables
from imgindex.tableone.cli import main
from imgindex.tableone.config import TableOneConfig, Variable
from imgindex.tableone.load import load_collection
from imgindex.tableone.normalise import Folded
from imgindex.tableone.render import render
from tests.tableone.conftest import dicom_frame, write_collection

REPO = Path(__file__).resolve().parents[2]


def test_patient_and_unit_sections(nifti_root: Path) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    cfg = TableOneConfig(
        collection="TinyNifti",
        unit="image",
        groupby="Modality",
        variables=[
            Variable(
                source="PatientSex",
                as_="Sex",
                type="categorical",
                level="patient",
                map={"M": "Male", "F": "Female"},
            ),
            Variable(
                source="Manufacturer",
                as_="Manufacturer",
                type="categorical",
                level="unit",
            ),
        ],
        exclude={},
    )
    result = build_tables(collection, cfg, REPO)

    assert result.patients is not None
    assert result.units is not None
    assert result.patients_n == 2
    assert result.units_n == 10
    assert result.patients_unit == "patient"
    assert result.patients_title == "Patients"
    assert result.units_unit == "image"
    assert result.units_groupby == "Modality"
    assert result.unmapped == []
    assert result.warnings == []
    assert "CT" in result.units.to_csv()
    assert "CT" not in result.patients.to_csv()


def test_patient_variables_fall_back_to_the_unit(images_root: Path) -> None:
    collection = load_collection(images_root, "TinyImages")
    assert collection.patients is None
    cfg = TableOneConfig(
        collection="TinyImages",
        unit="image",
        variables=[
            Variable(
                source="PatientSex",
                as_="Sex",
                type="categorical",
                level="patient",
                map={"M": "Male", "F": "Female"},
            )
        ],
        exclude={},
    )
    result = build_tables(collection, cfg, REPO)

    assert result.patients is not None
    assert result.units is None
    assert result.patients_unit == "image"
    assert result.patients_title == "Images (patient variables)"
    assert result.patients_n == 2
    assert any("no patient table" in warning for warning in result.warnings)


def test_folding_is_recorded_on_the_build(wide_root: Path) -> None:
    collection = load_collection(wide_root, "TinyWide")
    cfg = TableOneConfig(
        collection="TinyWide",
        unit="image",
        variables=[Variable(source="Region", as_="Region", type="categorical")],
        exclude={},
    )
    result = build_tables(collection, cfg, REPO)
    text = result.units.to_csv() if result.units is not None else ""

    assert result.folded == [Folded("Region", 2)]
    assert any("Region" in warning for warning in result.warnings)
    assert "Other (2 levels)" in text
    assert "L28" in text
    assert "L29" not in text
    assert "L30" not in text


def test_render_writes_the_report_and_the_licence(
    nifti_root: Path, tmp_path: Path
) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    folder = nifti_root / "TinyNifti"
    (folder / "provenance.json").write_text(
        json.dumps(
            {
                "licence": {
                    "spdx": "CC-BY-4.0",
                    "evidence_url": "https://example.test/licence",
                    "checked_on": "2020-01-01",
                    "note": "",
                },
                "citation": "Doe 2020",
                "built_at": "2020-01-02T00:00:00+00:00",
            }
        ),
        encoding="utf-8",
    )
    (folder / "source.json").write_text(
        json.dumps(
            {
                "host": "zenodo",
                "description": "A <script>alert(1)</script> collection",
            }
        ),
        encoding="utf-8",
    )
    repo = tmp_path / "repo"
    _write_canonical(repo, ["Age", "Sex"])
    cfg = TableOneConfig(
        collection="TinyNifti",
        unit="image",
        groupby="Modality",
        variables=[
            Variable(
                source="PatientAge",
                as_="Age",
                type="continuous",
                parse="dicom_age",
                level="patient",
                nonnormal=True,
            ),
            Variable(
                source="PatientSex",
                as_="Sex",
                type="categorical",
                level="patient",
                map={"M": "Male", "F": "Female"},
            ),
            Variable(
                source="Manufacturer",
                as_="Manufacturer",
                type="categorical",
                level="unit",
            ),
        ],
        exclude={},
    )
    result = build_tables(collection, cfg, repo)
    out = tmp_path / "build" / "TinyNifti" / "tableone"
    render(result, out, folder)
    markdown = (out / "tableone.md").read_text(encoding="utf-8")
    document = (out / "tableone.html").read_text(encoding="utf-8")

    assert (out / "tableone_patients.csv").is_file()
    assert (out / "tableone_units.csv").is_file()
    assert "CC-BY-4.0" in markdown
    assert "CC-BY-4.0" in document
    assert "Doe 2020" in markdown
    assert "2020-01-02T00:00:00+00:00" in markdown
    assert "zenodo" in document
    assert "patients: 2" in markdown
    assert "images: 10" in markdown
    assert "masks: 1" in markdown
    assert "## Patients" in markdown
    assert "## Images" in markdown
    assert "Manufacturer is not listed in tableone/variables.yaml" in markdown
    assert "&lt;script&gt;" in document
    assert "<script>" not in document


def test_build_command_writes_unmapped_and_clears_a_stale_file(
    nifti_root: Path, tmp_path: Path
) -> None:
    out = tmp_path / "build"
    config = tmp_path / "strict.yaml"
    _write_config(config, {"M": "Male"})
    args = [
        "build",
        "TinyNifti",
        "--root",
        str(nifti_root),
        "--out",
        str(out),
        "--config",
        str(config),
    ]
    unmapped = out / "TinyNifti" / "tableone" / "unmapped.txt"

    assert main(args) == 1
    text = unmapped.read_text(encoding="utf-8")
    assert "Sex" in text
    assert "F" in text
    assert (out / "TinyNifti" / "tableone" / "tableone.md").is_file()

    assert main([*args, "--allow-unmapped"]) == 0
    assert unmapped.is_file()

    _write_config(config, {"M": "Male", "F": "Female"})
    assert main(args) == 0
    assert not unmapped.exists()


def test_build_all_continues_and_reports_each_collection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = tmp_path / "repo"
    root = tmp_path / "index"
    repo.mkdir()
    monkeypatch.chdir(repo)
    _write_canonical(repo, ["Sex"])
    (repo / "tableone" / "dicom.yaml").write_text(
        yaml.safe_dump(
            {
                "unit": "series",
                "groupby": "Modality",
                "variables": [
                    {
                        "source": "PatientSex",
                        "as": "Sex",
                        "type": "categorical",
                        "level": "unit",
                        "optional": True,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    nifti_config = repo / "collections" / "TinyNifti" / "tableone.yaml"
    nifti_config.parent.mkdir(parents=True)
    nifti_config.write_text(
        yaml.safe_dump(
            {
                "collection": "TinyNifti",
                "unit": "image",
                "variables": [
                    {
                        "source": "PatientSex",
                        "as": "Sex",
                        "type": "categorical",
                        "level": "unit",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    write_collection(
        root,
        "TinyNifti",
        pd.DataFrame(
            {
                "SampleID": ["s1", "s2"],
                "file_type": ["image", "image"],
                "Modality": ["CT", "MR"],
                "PatientSex": ["M", "F"],
            }
        ),
    )
    write_collection(root, "TinyDicom", dicom_frame())
    broken = root / "Broken" / "parquet" / "Modality=CT"
    broken.mkdir(parents=True)
    (broken / "part-0.parquet").write_text("not parquet", encoding="utf-8")

    code = main(["build", "--all", "--root", str(root), "--out", str(tmp_path / "out")])
    captured = capsys.readouterr()

    assert code == 1
    assert "TinyDicom: sections=units unmapped=0" in captured.out
    assert "TinyNifti: sections=units unmapped=0" in captured.out
    assert "Broken:" in captured.err
    assert "Traceback" not in captured.err
    assert "failed: 1" in captured.err
    aggregate = tmp_path / "out" / "tableone" / "unmapped.tsv"
    assert aggregate.read_text(encoding="utf-8") == (
        "variable\tvalue\tcount\tcollections\n"
    )


def _write_config(path: Path, sex_map: dict[str, str]) -> None:
    payload = {
        "collection": "TinyNifti",
        "unit": "image",
        "variables": [
            {
                "source": "PatientSex",
                "as": "Sex",
                "type": "categorical",
                "level": "patient",
                "map": sex_map,
            }
        ],
    }
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")


def _write_canonical(repo: Path, names: list[str]) -> None:
    entries = [
        {
            "name": name,
            "type": "categorical" if name != "Age" else "continuous",
            "level": "patient" if name in {"Age", "Sex"} else "unit",
            "description": name,
        }
        for name in names
    ]
    path = repo / "tableone" / "variables.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(entries, sort_keys=False), encoding="utf-8")


def test_grouped_markdown_has_flat_headers() -> None:
    from imgindex.tableone.render import _markdown_table
    from tableone import TableOne

    frame = pd.DataFrame(
        {"Size": [1.0, 2.0, 3.0, 4.0], "Modality": ["CT", "CT", "MR", "MR"]}
    )
    table = TableOne(
        frame, columns=["Size"], continuous=["Size"], groupby="Modality", pval=False
    )
    header = _markdown_table(table).splitlines()[0]

    assert "variable" in header
    assert "level_0" not in header
    assert "Grouped by" not in header
    assert "CT" in header and "MR" in header


def test_empty_variable_is_left_out_with_a_warning(tmp_path: Path) -> None:
    from imgindex.tableone.build import build_tables
    from imgindex.tableone.config import TableOneConfig, Variable
    from imgindex.tableone.load import Collection

    units = pd.DataFrame(
        {"Size": [1.0, 2.0], "KVP": [None, None], "Modality": ["MR", "MR"]}
    )
    collection = Collection(
        name="X",
        kind="dicom",
        patients=None,
        units=units,
        unit_name="series",
        counts={},
    )
    cfg = TableOneConfig(
        unit="series",
        variables=[
            Variable(source="Size", as_="Size", type="continuous"),
            Variable(source="KVP", as_="KVP", type="continuous"),
        ],
        exclude={},
    )
    result = build_tables(collection, cfg, tmp_path)

    assert result.units is not None
    assert "KVP: no values in this collection; left out" in result.warnings
