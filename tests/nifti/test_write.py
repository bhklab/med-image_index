"""Write source.json, partitioned parquet and provenance.json."""

from __future__ import annotations

import json
import subprocess
from importlib.metadata import PackageNotFoundError
from pathlib import Path

import pandas as pd
import pytest

from imgindex.nifti.build import BuildResult
from imgindex.nifti.config import load_config
from imgindex.nifti.listing import Listing
from imgindex.nifti.write import _git_state, write_collection


def test_write_collection_outputs(tmp_path: Path) -> None:
    config_path = tmp_path / "collection.yaml"
    config_path.write_text(
        """
name: Totalsegmentator
category: human
citation: 10.0000/example
description: TotalSegmentator v3 CT
source:
  source: zenodo
  file_type: nifti
  record_id: "22688904"
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
patterns:
  scan: "{ImageID}/ct.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
        encoding="utf-8",
    )
    cfg = load_config(config_path)
    listing = Listing(
        members=["s0001/ct.nii.gz", "s0001/liver.nii.gz"],
        sha256="abc123",
        listed_at="2026-12-07T00:00:00+00:00",
        pins=[{"source": "zenodo", "record_id": "22688904"}],
    )
    index = pd.DataFrame(
        {
            "SampleID": ["s0001", "s0001"],
            "Modality": ["CT", "SEG"],
            "file_type": ["scan", "mask"],
            "filepath": ["s0001/ct.nii.gz", "s0001/liver.nii.gz"],
            "BodyPartExamined": ["whole body", "whole body"],
            "ROINames": [None, "liver"],
        }
    )
    result = BuildResult(
        index=index,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=index.iloc[0:0],
        metadata_unmatched=[],
    )
    out_root = tmp_path / "indexed_datasets"
    parquet_dir = out_root / cfg.name / "parquet"
    parquet_dir.mkdir(parents=True)
    (parquet_dir / "junk.txt").write_text("stale", encoding="utf-8")

    destination = write_collection(cfg, listing, result, out_root=out_root)

    assert destination == out_root / "Totalsegmentator"
    assert not (parquet_dir / "junk.txt").exists()
    assert (parquet_dir / "Modality=CT" / "part-0.parquet").is_file()
    assert (parquet_dir / "Modality=SEG" / "part-0.parquet").is_file()

    source_text = (destination / "source.json").read_text(encoding="utf-8")
    assert source_text.startswith("{\n  ")
    source = json.loads(source_text)
    assert source["source"] == "zenodo"
    assert source["record_id"] == "22688904"
    assert source["file_type"] == "nifti"
    assert source["description"] == "TotalSegmentator v3 CT"

    provenance = json.loads(
        (destination / "provenance.json").read_text(encoding="utf-8")
    )
    assert set(provenance) == {
        "collection",
        "listed_at",
        "members_sha256",
        "n_members",
        "pins",
        "licence",
        "citation",
        "category",
        "built_at",
        "versions",
        "git",
    }
    assert provenance["collection"] == "Totalsegmentator"
    assert provenance["n_members"] == 2
    assert provenance["members_sha256"] == "abc123"
    assert provenance["licence"]["spdx"] == "CC-BY-4.0"
    assert provenance["licence"]["checked_on"] == "2026-12-07"
    assert provenance["citation"] == "10.0000/example"
    assert provenance["category"] == "human"
    assert set(provenance["versions"]) == {
        "med-imagenet",
        "med-imagetools",
        "med-image-index",
    }
    for record in provenance["versions"].values():
        assert set(record) == {"version", "source", "commit"}
        assert isinstance(record["version"], str) and record["version"]
        assert record["source"] is None or isinstance(record["source"], str)
        assert record["commit"] is None or isinstance(record["commit"], str)
    assert set(provenance["git"]) == {"commit", "dirty"}
    assert provenance["git"]["commit"]


class _Distribution:
    def __init__(self, version: str | None, direct_url: str | None) -> None:
        self.version = version
        self._direct_url = direct_url

    def read_text(self, filename: str) -> str | None:
        if filename == "direct_url.json":
            return self._direct_url
        return None


def _patch_distributions(
    monkeypatch: pytest.MonkeyPatch, records: dict[str, _Distribution]
) -> None:
    def fake_distribution(name: str) -> _Distribution:
        try:
            return records[name]
        except KeyError as exc:
            raise PackageNotFoundError(name) from exc

    monkeypatch.setattr("imgindex.nifti.write.distribution", fake_distribution)


def _provenance_from(tmp_path: Path) -> dict:
    config_path = tmp_path / "collection.yaml"
    config_path.write_text(
        """
name: Totalsegmentator
category: human
citation: 10.0000/example
description: TotalSegmentator v3 CT
source:
  source: zenodo
  file_type: nifti
  record_id: "22688904"
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
patterns:
  scan: "{ImageID}/ct.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
        encoding="utf-8",
    )
    cfg = load_config(config_path)
    listing = Listing(
        members=["s0001/ct.nii.gz"],
        sha256="abc123",
        listed_at="2026-12-07T00:00:00+00:00",
        pins=[{"source": "zenodo", "record_id": "22688904"}],
    )
    index = pd.DataFrame(
        {
            "SampleID": ["s0001"],
            "Modality": ["CT"],
            "file_type": ["scan"],
            "filepath": ["s0001/ct.nii.gz"],
            "BodyPartExamined": ["whole body"],
            "ROINames": [None],
        }
    )
    result = BuildResult(
        index=index,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=index.iloc[0:0],
        metadata_unmatched=[],
    )
    destination = write_collection(cfg, listing, result, out_root=tmp_path / "out")
    return json.loads((destination / "provenance.json").read_text(encoding="utf-8"))


def test_provenance_records_the_vcs_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    direct_url = json.dumps(
        {
            "url": "https://github.com/bhklab/med-imagenet.git",
            "vcs_info": {
                "vcs": "git",
                "commit_id": "0123456789abcdef",
                "requested_revision": "main",
            },
        }
    )
    _patch_distributions(
        monkeypatch,
        {
            "med-imagenet": _Distribution("0.4.2", direct_url),
            "med-imagetools": _Distribution("1.2.3", None),
        },
    )
    versions = _provenance_from(tmp_path)["versions"]
    assert versions["med-imagenet"] == {
        "version": "0.4.2",
        "source": "https://github.com/bhklab/med-imagenet.git",
        "commit": "0123456789abcdef",
    }
    assert versions["med-imagetools"] == {
        "version": "1.2.3",
        "source": None,
        "commit": None,
    }
    assert versions["med-image-index"] == {
        "version": None,
        "source": None,
        "commit": None,
    }


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-c", "user.email=test@example.com", "-c", "user.name=Test", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def test_provenance_records_editable_install_head(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = tmp_path / "local-pkg"
    repo.mkdir()
    (repo / "README").write_text("local\n", encoding="utf-8")
    _git(repo, "init")
    _git(repo, "add", "README")
    _git(repo, "commit", "-m", "init")
    head = _git(repo, "rev-parse", "HEAD")
    plain = tmp_path / "not-a-repo"
    plain.mkdir()
    _patch_distributions(
        monkeypatch,
        {
            "med-imagenet": _Distribution(
                "0.0.0",
                json.dumps(
                    {"url": repo.resolve().as_uri(), "dir_info": {"editable": True}}
                ),
            ),
            "med-imagetools": _Distribution(
                "0.0.0",
                json.dumps(
                    {"url": plain.resolve().as_uri(), "dir_info": {"editable": False}}
                ),
            ),
        },
    )
    versions = _provenance_from(tmp_path)["versions"]
    assert versions["med-imagenet"] == {
        "version": "0.0.0",
        "source": None,
        "commit": head,
    }
    assert versions["med-imagetools"]["commit"] is None
    assert versions["med-imagetools"]["source"] is None


def test_dirty_counts_only_what_shapes_an_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def git(*args: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True)

    for name in ("src/a.py", "collections/Toy/collection.yaml", "reviews/Toy.md"):
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        path.write_text("1", encoding="utf-8")
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "start")
    monkeypatch.chdir(tmp_path)

    (tmp_path / "reviews/Toy.md").write_text("2", encoding="utf-8")
    (tmp_path / "notes.html").write_text("2", encoding="utf-8")
    assert _git_state()["dirty"] is False

    new_config = tmp_path / "collections/New/collection.yaml"
    new_config.parent.mkdir()
    new_config.write_text("1", encoding="utf-8")
    assert _git_state()["dirty"] is True
    new_config.unlink()

    (tmp_path / "src/a.py").write_text("2", encoding="utf-8")
    assert _git_state()["dirty"] is True
