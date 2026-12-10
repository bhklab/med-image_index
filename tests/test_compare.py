"""Offline checks for the local-vs-published index comparison."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from imgindex.compare import main, normalize_filepath, normalized_paths
from imgindex.parquet import csv_to_parquet


def _frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


def _write(root: Path, name: str, rows: list[dict[str, object]]) -> None:
    csv_to_parquet(_frame(rows), root / name / "parquet")


def _row(
    sample: str,
    modality: str,
    path: str,
    *,
    roi: str = "liver",
    body: str = "ABDOMEN",
) -> dict[str, object]:
    return {
        "SampleID": sample,
        "Modality": modality,
        "BodyPartExamined": body,
        "filepath": path,
        "ROINames": roi,
    }


def test_normalize_filepath_collapses_doubled_folder_and_archive() -> None:
    assert normalize_filepath("batch_3/batch_3/scan.nii.gz") == "batch_3/scan.nii.gz"
    assert (
        normalize_filepath("batch_3.zip/batch_3/scan.nii.gz") == "batch_3/scan.nii.gz"
    )
    assert normalize_filepath("scans.tar/case/ct.nii.gz") == "scans/case/ct.nii.gz"
    assert normalize_filepath("scans.tar.gz/case/ct.nii.gz") == "scans/case/ct.nii.gz"
    assert normalize_filepath("scans.tgz/scans/ct.nii.gz") == "scans/ct.nii.gz"


def test_normalize_filepath_keeps_files_from_different_archives_apart() -> None:
    assert normalize_filepath("A.tar/x.nii.gz") != normalize_filepath("B.tar/x.nii.gz")


def test_normalized_paths_never_merge_two_files_of_one_index() -> None:
    forms = normalized_paths(["a/a/x.nii.gz", "a/x.nii.gz", "b/b/y.nii.gz"])
    assert forms == {
        "a/a/x.nii.gz": "a/a/x.nii.gz",
        "a/x.nii.gz": "a/x.nii.gz",
        "b/b/y.nii.gz": "b/y.nii.gz",
    }
    assert len(set(forms.values())) == 3


def test_compare_reports_path_and_column_differences(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    local_root = tmp_path / "local"
    published_root = tmp_path / "published"
    _write(
        local_root,
        "PANORAMA",
        [
            _row("a", "CT", "batch_3/scan.nii.gz", roi="pancreas"),
            _row("b", "SEG", "batch_3/seg.nii.gz", roi="pancreas", body="PANCREAS"),
            _row("c", "MR", "extra/mr.nii.gz", roi="liver"),
        ],
    )
    published_rows = [
        _row("a", "CT", "batch_3/batch_3/scan.nii.gz", roi="CT"),
        _row("b", "CT", "batch_3.zip/batch_3/seg.nii.gz", roi="SEG"),
        _row("d", "CT", "only/published.nii.gz", roi="CT"),
    ]
    published = _frame(published_rows)
    published["CuratedNote"] = ["yes", "yes", "yes"]
    csv_to_parquet(published, published_root / "PANORAMA" / "parquet")

    code = main(
        [
            "PANORAMA",
            "--local-dir",
            str(local_root / "PANORAMA"),
            "--published-dir",
            str(published_root),
        ]
    )
    assert code == 0
    report = capsys.readouterr().out

    assert "| CT | 1 | 3 |" in report
    assert "| SEG | 1 | 0 |" in report
    assert "Samples: 3 local, 3 published" in report
    assert "extra/mr.nii.gz" in report
    assert "only/published.nii.gz" in report
    raw, normalised = report.split("## File paths after normalisation", 1)
    assert "batch_3/batch_3/scan.nii.gz" in raw
    assert "batch_3.zip/batch_3/seg.nii.gz" in raw
    assert "batch_3/batch_3/scan.nii.gz" not in normalised
    assert "batch_3.zip/" not in normalised
    assert "extra/mr.nii.gz" in normalised
    assert "only/published.nii.gz" in normalised
    assert "batch_3/seg.nii.gz: local SEG, published CT" in report
    assert "pancreas" in report
    assert "PANCREAS" in report
    assert "Only local: none" in report
    assert "Only published: CuratedNote" in report


def test_published_name_selects_renamed_collection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    local_root = tmp_path / "local"
    published_root = tmp_path / "published"
    rows = [_row("a", "CT", "ct.nii.gz")]
    _write(local_root, "MedicalDecathlon", rows)
    _write(published_root, "MedicalDecathalon", rows)

    code = main(
        [
            "MedicalDecathlon",
            "--published-name",
            "MedicalDecathalon",
            "--local-dir",
            str(local_root / "MedicalDecathlon"),
            "--published-dir",
            str(published_root),
        ]
    )
    assert code == 0
    report = capsys.readouterr().out
    assert "MedicalDecathalon" in report
    assert "Only local: 0" in report
    assert "Only published: 0" in report


def test_missing_index_exits_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    published_root = tmp_path / "published"
    published_root.mkdir()
    code = main(
        [
            "Missing",
            "--local-dir",
            str(tmp_path / "no-local"),
            "--published-dir",
            str(published_root),
        ]
    )
    assert code == 1
    assert "no local parquet index" in capsys.readouterr().err
