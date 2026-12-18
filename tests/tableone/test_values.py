"""Distinct column values, and the --all unmapped aggregate."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import yaml

from imgindex.tableone.cli import main
from tests.tableone.conftest import write_collection


def test_values_counts_units_and_patients(
    nifti_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "build"
    code = main(
        [
            "values",
            "Manufacturer",
            "TinyNifti",
            "--root",
            str(nifti_root),
            "--out",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    text = (out / "tableone" / "values" / "Manufacturer.tsv").read_text(
        encoding="utf-8"
    )

    assert code == 0
    assert (
        text == "value\tcount\tn_collections\tcollections\nSiemens\t12\t1\tTinyNifti\n"
    )
    assert "Manufacturer.tsv: 1 distinct values" in captured.out
    assert "unmapped" not in captured.out


def test_values_units_only_skips_the_patient_table(
    nifti_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "build"
    code = main(
        [
            "values",
            "Manufacturer",
            "TinyNifti",
            "--root",
            str(nifti_root),
            "--out",
            str(out),
            "--units-only",
        ]
    )

    assert code == 0
    text = (out / "tableone" / "values" / "Manufacturer.tsv").read_text(
        encoding="utf-8"
    )
    assert (
        text == "value\tcount\tn_collections\tcollections\nSiemens\t10\t1\tTinyNifti\n"
    )
    assert "1 distinct values" in capsys.readouterr().out


def test_values_uses_patients_when_the_column_is_only_there(
    dicom_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "build"
    code = main(
        [
            "values",
            "n_studies",
            "TinyDicom",
            "--root",
            str(dicom_root),
            "--out",
            str(out),
        ]
    )
    text = (out / "tableone" / "values" / "n_studies.tsv").read_text(encoding="utf-8")

    assert code == 0
    assert text == (
        "value\tcount\tn_collections\tcollections\n1\t1\t1\tTinyDicom\n2\t1\t1\tTinyDicom\n"
    )
    assert "2 distinct values" in capsys.readouterr().out

    code = main(
        [
            "values",
            "n_studies",
            "TinyDicom",
            "--root",
            str(dicom_root),
            "--out",
            str(out),
            "--units-only",
        ]
    )
    captured = capsys.readouterr()
    text = (out / "tableone" / "values" / "n_studies.tsv").read_text(encoding="utf-8")

    assert code == 0
    assert text == "value\tcount\tn_collections\tcollections\n"
    assert "0 distinct values" in captured.out
    assert "n_studies is not in the tables being counted" in captured.err


def test_values_map_reuses_shared_lookup(
    maps_root: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = tmp_path / "repo"
    _write_map(
        repo,
        "sex",
        {"Male": ["M", "m"], "Female": ["female"], "Other": ["O"]},
    )
    monkeypatch.chdir(repo)
    out = tmp_path / "build"
    code = main(
        [
            "values",
            "PatientSex",
            "TinyMaps",
            "--root",
            str(maps_root),
            "--out",
            str(out),
            "--units-only",
            "--map",
            "sex",
        ]
    )
    text = (out / "tableone" / "values" / "PatientSex.tsv").read_text(encoding="utf-8")

    assert code == 0
    assert text == (
        "value\tcount\tn_collections\tcollections\tmaps_to\n"
        "M\t1\t1\tTinyMaps\tMale\n"
        "O\t1\t1\tTinyMaps\tOther\n"
        "X\t1\t1\tTinyMaps\t\n"
        "female\t1\t1\tTinyMaps\tFemale\n"
        "m\t1\t1\tTinyMaps\tMale\n"
    )
    assert "5 distinct values, 1 unmapped" in capsys.readouterr().out


def test_values_strips_and_casefolds_through_the_shared_lookup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = tmp_path / "repo"
    _write_map(
        repo,
        "manufacturer",
        {
            "Siemens": ["SIEMENS", "Siemens Healthineers"],
            "GE Healthcare": ["GE MEDICAL SYSTEMS"],
        },
    )
    monkeypatch.chdir(repo)
    root = tmp_path / "index"
    write_collection(
        root,
        "Tiny",
        pd.DataFrame(
            {
                "SampleID": [f"s{index}" for index in range(6)],
                "file_type": "image",
                "Modality": "CT",
                "Manufacturer": [
                    "  siemens healthineers  ",
                    "Siemens",
                    "SIEMENS",
                    "GE Healthcare",
                    "unknown",
                    " NA ",
                ],
            }
        ),
    )
    out = tmp_path / "build"
    code = main(
        [
            "values",
            "Manufacturer",
            "Tiny",
            "--root",
            str(root),
            "--out",
            str(out),
            "--map",
            "manufacturer",
        ]
    )
    text = (out / "tableone" / "values" / "Manufacturer.tsv").read_text(
        encoding="utf-8"
    )

    assert code == 0
    assert "unknown" not in text
    assert "NA" not in text
    assert text == (
        "value\tcount\tn_collections\tcollections\tmaps_to\n"
        "GE Healthcare\t1\t1\tTiny\tGE Healthcare\n"
        "SIEMENS\t1\t1\tTiny\tSiemens\n"
        "Siemens\t1\t1\tTiny\tSiemens\n"
        "siemens healthineers\t1\t1\tTiny\tSiemens\n"
    )
    assert "4 distinct values, 0 unmapped" in capsys.readouterr().out


def test_values_keeps_five_collection_names_and_sorts_by_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "index"
    for index in range(1, 7):
        makers = ["Siemens"]
        if index == 1:
            makers = ["Acme", "Acme", "Acme", "Siemens"]
        write_collection(
            root,
            f"C{index}",
            pd.DataFrame(
                {
                    "SampleID": [f"s{row}" for row in range(len(makers))],
                    "file_type": "image",
                    "Modality": "CT",
                    "Manufacturer": makers,
                }
            ),
        )

    out = tmp_path / "build"
    code = main(
        ["values", "Manufacturer", "--all", "--root", str(root), "--out", str(out)]
    )
    text = (out / "tableone" / "values" / "Manufacturer.tsv").read_text(
        encoding="utf-8"
    )

    assert code == 0
    assert text == (
        "value\tcount\tn_collections\tcollections\n"
        "Siemens\t6\t6\tC1;C2;C3;C4;C5\n"
        "Acme\t3\t1\tC1\n"
    )
    assert "2 distinct values" in capsys.readouterr().out


def test_values_keeps_going_after_a_bad_collection(
    nifti_root: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    broken = nifti_root / "Broken" / "parquet" / "Modality=CT"
    broken.mkdir(parents=True)
    (broken / "part-0.parquet").write_text("not parquet", encoding="utf-8")
    out = tmp_path / "build"
    code = main(
        [
            "values",
            "Manufacturer",
            "--all",
            "--root",
            str(nifti_root),
            "--out",
            str(out),
            "--units-only",
        ]
    )
    captured = capsys.readouterr()

    assert code == 1
    assert "Broken:" in captured.err
    assert "Traceback" not in captured.err
    assert "failed: 1" in captured.err
    text = (out / "tableone" / "values" / "Manufacturer.tsv").read_text(
        encoding="utf-8"
    )
    assert "Siemens\t10\t1\tTinyNifti" in text
    assert "1 distinct values" in captured.out


def test_values_rejects_all_together_with_a_name(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = main(["values", "Manufacturer", "Tiny", "--all"])

    assert code == 2
    assert "not both" in capsys.readouterr().err


def test_build_all_aggregates_unmapped_values(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo = tmp_path / "repo"
    root = tmp_path / "index"
    repo.mkdir()
    monkeypatch.chdir(repo)
    for name, sexes in (("Alpha", ["M", "M", "F"]), ("Beta", ["F", "F", "X"])):
        config = repo / "collections" / name / "tableone.yaml"
        config.parent.mkdir(parents=True)
        config.write_text(
            yaml.safe_dump(
                {
                    "collection": name,
                    "unit": "image",
                    "variables": [
                        {
                            "source": "PatientSex",
                            "as": "Sex",
                            "type": "categorical",
                            "level": "unit",
                            "map": {"M": "Male"},
                        }
                    ],
                },
                sort_keys=False,
            ),
            encoding="utf-8",
        )
        write_collection(
            root,
            name,
            pd.DataFrame(
                {
                    "SampleID": [f"s{index}" for index in range(len(sexes))],
                    "file_type": "image",
                    "Modality": "CT",
                    "PatientSex": sexes,
                }
            ),
        )

    broken = root / "Broken" / "parquet" / "Modality=CT"
    broken.mkdir(parents=True)
    (broken / "part-0.parquet").write_text("not parquet", encoding="utf-8")
    out = tmp_path / "out"
    code = main(
        [
            "build",
            "--all",
            "--root",
            str(root),
            "--out",
            str(out),
            "--allow-unmapped",
        ]
    )
    captured = capsys.readouterr()
    text = (out / "tableone" / "unmapped.tsv").read_text(encoding="utf-8")

    assert code == 1
    assert "Alpha: sections=units unmapped=1" in captured.out
    assert "Beta: sections=units unmapped=2" in captured.out
    assert "Broken:" in captured.err
    assert "Traceback" not in captured.err
    assert "failed: 1" in captured.err
    assert text == (
        "variable\tvalue\tcount\tcollections\nSex\tF\t3\tAlpha;Beta\nSex\tX\t1\tBeta\n"
    )


def _write_map(repo: Path, stem: str, values: dict[str, list[str]]) -> None:
    path = repo / "tableone" / "maps" / f"{stem}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(
            {"description": stem, "values": values, "unmapped": "error"},
            sort_keys=False,
        ),
        encoding="utf-8",
    )
