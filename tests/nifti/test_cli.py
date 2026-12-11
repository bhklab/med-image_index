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


TOY = f"""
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
"""


def _run(tmp_path: Path, config: Path, name: str = "Toy") -> int:
    return main(
        [
            name,
            "--config",
            str(config),
            "--no-spotcheck",
            "--out",
            str(tmp_path / "indexed_datasets"),
            "--reviews",
            str(tmp_path / "reviews"),
            "--build",
            str(tmp_path / "build"),
            "--published",
            str(tmp_path / "published"),
        ]
    )


def test_cli_reviews_a_metadata_file_that_cannot_be_fetched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "collection.yaml"
    _write_config(
        config,
        TOY
        + """
metadata:
  file: tables/meta.csv
  format: csv
  join:
    index_col: ImageID
    metadata_col: image_id
  keep: [age]
""",
    )
    _patch_downloader(monkeypatch, ["s1/ct.nii.gz", "tables/meta.csv"])

    def missing(cfg, member_id, dest_dir):
        raise FileNotFoundError(f"source download did not produce {member_id}")

    monkeypatch.setattr("imgindex.nifti.build.fetch_member", missing)

    code = _run(tmp_path, config)

    err = capsys.readouterr().err.splitlines()
    assert code == 1
    assert (
        err[-1] == "FileNotFoundError: source download did not produce tables/meta.csv"
    )
    report = (tmp_path / "reviews" / "Toy.md").read_text(encoding="utf-8")
    assert "Build failed" in report
    assert "tables/meta.csv" in report
    assert not (tmp_path / "indexed_datasets" / "Toy" / "parquet").exists()


def test_cli_keeps_the_previous_index_when_the_write_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = tmp_path / "collection.yaml"
    _write_config(config, TOY)
    _patch_downloader(monkeypatch, ["s1/ct.nii.gz"])
    assert _run(tmp_path, config) == 0
    collection = tmp_path / "indexed_datasets" / "Toy"
    before = {
        path.relative_to(collection).as_posix(): path.read_bytes()
        for path in collection.rglob("*")
        if path.is_file()
    }

    def broken(index, output_dir, **kwargs):
        Path(output_dir).mkdir(parents=True)
        (Path(output_dir) / "half-written.parquet").write_bytes(b"")
        raise OSError("disk full")

    monkeypatch.setattr("imgindex.nifti.write.csv_to_parquet", broken)
    _patch_downloader(monkeypatch, ["s1/ct.nii.gz", "s2/ct.nii.gz"])

    assert _run(tmp_path, config) == 1
    after = {
        path.relative_to(collection).as_posix(): path.read_bytes()
        for path in collection.rglob("*")
        if path.is_file()
    }
    assert after == before
    assert sorted(path.name for path in collection.iterdir()) == [
        "parquet",
        "provenance.json",
        "source.json",
    ]
    report = (tmp_path / "reviews" / "Toy.md").read_text(encoding="utf-8")
    assert "OSError: disk full" in report


def test_cli_ends_a_failed_listing_on_its_cause(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "collection.yaml"
    _write_config(config, TOY)

    class FailingDownloader:
        @property
        def members(self) -> list[str]:
            raise RuntimeError("Failed to list GitHub repository org/labels@main: 403")

    monkeypatch.setattr(
        "imgnet.collections.source.ZenodoSource.get_downloader",
        lambda self: FailingDownloader(),
    )

    assert _run(tmp_path, config) == 1
    err = capsys.readouterr().err.splitlines()
    assert err[-1] == (
        "listing failed: RuntimeError: "
        "Failed to list GitHub repository org/labels@main: 403"
    )
    assert not (tmp_path / "build" / "Toy" / "members.txt").exists()
