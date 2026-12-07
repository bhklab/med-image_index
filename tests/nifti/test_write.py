"""Write source.json, partitioned parquet and provenance.json."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from imgindex.nifti.build import BuildResult
from imgindex.nifti.config import load_config
from imgindex.nifti.listing import Listing
from imgindex.nifti.write import write_collection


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
    assert all(provenance["versions"].values())
    assert set(provenance["git"]) == {"commit", "dirty"}
    assert provenance["git"]["commit"]
