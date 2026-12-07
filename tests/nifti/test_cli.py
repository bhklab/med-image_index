"""Command line for the NIfTI indexer. The downloader is local."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from imgindex.nifti.cli import main, published_root

LICENCE = """
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
"""


def _write_config(path: Path, body: str) -> None:
    path.write_text(body, encoding="utf-8")


def _patch_downloader(monkeypatch: pytest.MonkeyPatch, members: list[str]) -> None:
    class FakeDownloader:
        @property
        def members(self) -> list[str]:
            return list(members)

        def download(self, output_path, instance_ids=None, **kwargs) -> None:
            raise AssertionError("unexpected download")

    monkeypatch.setattr(
        "imgnet.collections.source.ZenodoSource.get_downloader",
        lambda self: FakeDownloader(),
    )


def test_cli_writes_index_and_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "collection.yaml"
    _write_config(
        config,
        f"""
name: Toy
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}/ct.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    _patch_downloader(monkeypatch, ["s1/ct.nii.gz"])
    out = tmp_path / "indexed_datasets"
    reviews = tmp_path / "reviews"
    code = main(
        [
            "Toy",
            "--config",
            str(config),
            "--no-spotcheck",
            "--out",
            str(out),
            "--reviews",
            str(reviews),
            "--build",
            str(tmp_path / "build"),
            "--published",
            str(tmp_path / "published"),
        ]
    )
    assert code == 0
    assert (out / "Toy" / "parquet").is_dir()
    report = reviews / "Toy.md"
    assert report.is_file()
    assert report.read_text(encoding="utf-8").startswith("# Review: Toy\n")
    summary = capsys.readouterr().out.splitlines()
    assert summary == [
        "rows: 1",
        "samples: 1",
        "unmatched: 0",
        f"report: {report}",
        f"output: {out / 'Toy'}",
    ]


def test_cli_broken_pattern_writes_a_failure_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "collection.yaml"
    _write_config(
        config,
        f"""
name: Broken
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "p/{{ImageID}}.nii.gz"
modality:
  placeholder: ImageID
  values:
    "^[0-9]+$": CT
roi_names:
  constant: lesion
""",
    )
    _patch_downloader(monkeypatch, ["p/abc.nii.gz"])
    reviews = tmp_path / "reviews"
    out = tmp_path / "indexed_datasets"
    code = main(
        [
            "Broken",
            "--config",
            str(config),
            "--no-spotcheck",
            "--out",
            str(out),
            "--reviews",
            str(reviews),
            "--build",
            str(tmp_path / "build"),
            "--published",
            str(tmp_path / "empty"),
        ]
    )
    captured = capsys.readouterr()
    assert code == 1
    assert captured.out == ""
    assert "p/abc.nii.gz" in captured.err
    report = (reviews / "Broken.md").read_text(encoding="utf-8")
    assert "Build failed" in report
    assert "p/abc.nii.gz" in report
    assert not (out / "Broken" / "parquet").exists()


def test_cli_invalid_config_exits_without_a_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "collection.yaml"
    _write_config(
        config,
        """
name: Bad
category: plant
""",
    )
    reviews = tmp_path / "reviews"
    code = main(
        [
            "Bad",
            "--config",
            str(config),
            "--no-spotcheck",
            "--reviews",
            str(reviews),
            "--build",
            str(tmp_path / "build"),
            "--out",
            str(tmp_path / "out"),
        ]
    )
    assert code == 1
    assert capsys.readouterr().err.strip()
    assert list(reviews.glob("*.md")) == []


def test_published_root(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    explicit = tmp_path / "explicit"
    env_dir = tmp_path / "from-env"
    monkeypatch.setenv("IMGNET_INDEX_DIR", str(env_dir))
    assert published_root(explicit) == explicit
    assert published_root(None) == env_dir

    monkeypatch.setenv("IMGNET_INDEX_DIR", "  ")
    shared = tmp_path / ".local" / "share" / "med-imagenet" / "indexed_datasets"
    shared.mkdir(parents=True)
    monkeypatch.setattr(
        "imgindex.nifti.cli.Path.home",
        classmethod(lambda cls: tmp_path),
    )
    assert published_root(None) == shared
    shared.rmdir()
    assert published_root(None) is None


def test_module_help() -> None:
    completed = subprocess.run(
        [sys.executable, "-m", "imgindex.nifti", "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0
    assert "--no-spotcheck" in completed.stdout
    assert "collection" in completed.stdout
