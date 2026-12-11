"""Offline checks for the collection validator."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from imgindex.parquet import csv_to_parquet
from imgindex.validate import main


def _frame(*, seg_roi: str | None) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "SampleID": ["s1", "s2"],
            "Modality": ["CT", "SEG"],
            "BodyPartExamined": ["ABDOMEN", "ABDOMEN"],
            "filepath": ["s1/ct.nii.gz", "s2/seg.nii.gz"],
            "ROINames": ["liver", seg_roi],
        }
    )


def test_good_nifti_collection_exits_zero(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "indexed_datasets"
    csv_to_parquet(_frame(seg_roi="liver"), root / "Toy" / "parquet")
    assert main(["--root", str(root)]) == 0
    assert capsys.readouterr().out.splitlines() == ["ok Toy 2"]


def test_bad_collection_exits_one(tmp_path: Path) -> None:
    root = tmp_path / "indexed_datasets"
    csv_to_parquet(_frame(seg_roi=None), root / "Bad" / "parquet")
    assert main(["--root", str(root)]) == 1


def test_mask_filed_under_ct_exits_one(tmp_path: Path) -> None:
    root = tmp_path / "indexed_datasets"
    frame = _frame(seg_roi="liver")
    frame["file_type"] = ["mask", "mask"]
    csv_to_parquet(frame, root / "Decathlon" / "parquet")
    assert main(["--root", str(root)]) == 1


def test_empty_root_exits_two(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    root.mkdir()
    assert main(["--root", str(root)]) == 2
