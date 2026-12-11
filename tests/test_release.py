"""Release plan and dry run. The Hugging Face client is replaced."""

from __future__ import annotations

import datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from imgindex.release import build_plan, main

EXPECTED_SUMMARY = (
    "\nNew Collections:\n\n"
    "NewColl:\n"
    "    +3 series\n"
    "    +1.50 GB GB\n"
    "\n"
    "\nUpdated Collections:\n\n"
    "OldColl:\n"
    "    +2 series\n"
    "    +1.0 MB GB\n"
    "\n"
    "    "
)


def _write_index(tmp_path: Path) -> Path:
    root = tmp_path / "data" / "tcia" / "index"
    indexed = root / "indexed_datasets"
    (indexed / "Alpha").mkdir(parents=True)
    (indexed / "Beta").mkdir(parents=True)
    (indexed / "README.txt").write_text("not a collection", encoding="utf-8")
    (root / "new_collections_table.csv").write_text(
        "Collection,SeriesCount,Size (GB)\nNewColl,3,1.5\n",
        encoding="utf-8",
    )
    (root / "updated_collections_table.csv").write_text(
        "Collection,SeriesCount,Size (GB)\nOldColl,2,0.001\n",
        encoding="utf-8",
    )
    return root


def _patch_api(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    import huggingface_hub

    fake = MagicMock(name="HfApi")
    monkeypatch.setattr(huggingface_hub, "HfApi", fake)
    return fake


def test_build_plan_delete_patterns_and_summary(tmp_path: Path) -> None:
    root = _write_index(tmp_path)
    plan = build_plan(root)
    assert plan.repo_id == "bhklab2026/med-image-index"
    assert plan.branch_name == (
        f"TCIA-auto-update-{datetime.date.today().strftime('%d-%m-%Y')}"
    )
    assert plan.folder == root / "indexed_datasets"
    assert sorted(plan.delete_patterns) == [
        "indexed_datasets/Alpha/**",
        "indexed_datasets/Beta/**",
    ]
    assert plan.summary == EXPECTED_SUMMARY


def test_dry_run_does_not_call_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_index(tmp_path)
    monkeypatch.chdir(tmp_path)
    fake = _patch_api(monkeypatch)
    assert main([]) == 0
    fake.assert_not_called()
    assert (
        "dry run: nothing uploaded (pass --confirm to upload)"
        in capsys.readouterr().out
    )


def test_confirm_uploads_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _write_index(tmp_path)
    monkeypatch.chdir(tmp_path)
    fake = _patch_api(monkeypatch)
    assert main(["--confirm"]) == 0

    plan = build_plan()
    fake.assert_called_once_with()
    api = fake.return_value
    api.create_branch.assert_called_once_with(
        repo_id=plan.repo_id,
        branch=plan.branch_name,
        repo_type="dataset",
        exist_ok=True,
    )
    api.upload_folder.assert_called_once_with(
        folder_path=str(plan.folder),
        path_in_repo="indexed_datasets",
        repo_id=plan.repo_id,
        repo_type="dataset",
        create_pr=True,
        commit_message="TCIA index update",
        commit_description=plan.summary,
        delete_patterns=plan.delete_patterns,
    )
