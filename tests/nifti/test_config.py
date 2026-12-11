"""Config parsing for NIfTI collections."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from imgindex.nifti.config import (
    Metadata,
    ModalityConstant,
    RoiLabelsFile,
    RoiPlaceholder,
    load_config,
)

SHA = "a" * 40

LICENCE = """
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
  note: null
"""


def _write(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "collection.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def test_totalsegmentator_config_parses(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: Totalsegmentator
category: human
citation: null
homepage: https://zenodo.org/records/22688904
description: TotalSegmentator v3 CT
source:
  source: zenodo
  file_type: nifti
  record_id: "22688904"
{LICENCE}
patterns:
  scan: Totalsegmentator_dataset_v300/{{ImageID}}/ct.nii.gz
  mask: Totalsegmentator_dataset_v300/{{ImageID}}/segmentations/{{ROIName}}.nii.gz
modality:
  constant: CT
body_part: WHOLEBODY
roi_names:
  placeholder: ROIName
metadata:
  file: Totalsegmentator_dataset_v300/meta.csv
  format: csv
  sep: ";"
  join:
    index_col: ImageID
    metadata_col: image_id
  keep: [age, sex]
""",
    )
    cfg = load_config(path)
    assert cfg.name == "Totalsegmentator"
    assert cfg.category == "human"
    assert cfg.source_obj.source == "zenodo"
    assert cfg.source_obj.record_id == "22688904"
    assert cfg.patterns.scan.endswith("{ImageID}/ct.nii.gz")
    assert cfg.patterns.mask is not None
    assert cfg.patterns.mask.endswith("{ROIName}.nii.gz")
    assert isinstance(cfg.modality, ModalityConstant)
    assert cfg.modality.constant == "CT"
    assert isinstance(cfg.roi_names, RoiPlaceholder)
    assert cfg.roi_names.placeholder == "ROIName"
    assert cfg.metadata is not None
    assert cfg.metadata.file == "Totalsegmentator_dataset_v300/meta.csv"
    assert cfg.metadata.sep == ";"
    assert cfg.metadata.join.index_col == "ImageID"
    assert cfg.metadata.join.metadata_col == "image_id"


def test_cancerverse_composite_parses(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: CancerVerse
category: synthetic
description: images on Hugging Face, labels in a tarball
source:
  source: composite
  file_type: nifti
  sources:
    - source: huggingface
      file_type: nifti
      repo_id: bhklab/cancerverse
      revision: {SHA}
    - source: http
      file_type: nifti
      url: https://example.com/CancerVerse_labels.tar.gz
{LICENCE}
patterns:
  scan: images/{{ImageID}}/ct.nii.gz
  mask: labels/{{ImageID}}/{{ROIName}}.nii.gz
modality:
  constant: CT
roi_names:
  placeholder: ROIName
""",
    )
    cfg = load_config(path)
    assert cfg.source_obj.source == "composite"
    huggingface, http = cfg.source_obj.sources
    assert huggingface.revision == SHA
    assert http.url.endswith("CancerVerse_labels.tar.gz")


def test_huggingface_revision_must_be_pinned(tmp_path: Path) -> None:
    unpinned = _write(
        tmp_path,
        f"""
name: Unpinned
category: human
source:
  source: huggingface
  file_type: nifti
  repo_id: org/dataset
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: lesion
""",
    )
    with pytest.raises(ValidationError, match="source.revision"):
        load_config(unpinned)

    branched = _write(
        tmp_path,
        f"""
name: Branched
category: human
source:
  source: huggingface
  file_type: nifti
  repo_id: org/dataset
  revision: main
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: lesion
""",
    )
    with pytest.raises(ValidationError, match="pin"):
        load_config(branched)


def test_licence_requires_note_when_spdx_missing(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        """
name: Unlicensed
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
licence:
  spdx: null
  evidence_url: null
  checked_on: 2026-12-07
patterns:
  scan: "{ImageID}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: lesion
""",
    )
    with pytest.raises(ValidationError, match="licence.note"):
        load_config(path)


def test_patient_id_requires_evidence(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: Unvouched
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: lesion
patient_id:
  column: ImageID
  evidence: "  "
""",
    )
    with pytest.raises(ValidationError, match="patient_id.evidence"):
        load_config(path)


def test_body_part_must_be_a_dicom_term(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: Tooth
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
body_part: TOOTH
roi_names:
  constant: lesion
""",
    )
    with pytest.raises(ValidationError, match="body_part"):
        load_config(path)


def test_body_part_placeholder_rule_parses(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: Regions
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{Task}}/{{ImageID}}.nii.gz"
modality:
  constant: MR
body_part:
  placeholder: Task
  values:
    "Task01.*": BRAIN
    "Task03.*": LIVER
roi_names:
  constant: lesion
""",
    )
    cfg = load_config(path)
    assert cfg.body_part.values["Task03.*"] == "LIVER"


def test_unknown_modality_rejected(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: BadModality
category: phantom
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: MRI
roi_names:
  constant: lesion
""",
    )
    with pytest.raises(ValidationError, match="modality.constant"):
        load_config(path)


def test_extra_keys_rejected(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        f"""
name: Extra
category: animal
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  labels_file: dataset.json
  key: labels
  exclude: [background]
surprise: true
""",
    )
    with pytest.raises(ValidationError, match="surprise"):
        load_config(path)
    # The labels-file form itself is a valid roi rule; sanity-check the type
    # on a config that does not carry the extra key.
    ok = _write(
        tmp_path,
        f"""
name: Labels
category: animal
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  placeholder: ImageID
  ranges:
    - min: 0
      max: 500
      value: CT
    - min: 501
      value: MR
roi_names:
  labels_file: dataset.json
  key: labels
  exclude: [background]
  sep: ", "
""",
    )
    cfg = load_config(ok)
    assert isinstance(cfg.roi_names, RoiLabelsFile)
    assert cfg.roi_names.exclude == ["background"]
    assert cfg.modality.ranges[1].max is None


def _metadata(rename: dict[str, str]) -> dict[str, object]:
    return {
        "file": "meta.csv",
        "format": "csv",
        "join": {"index_col": "ImageID", "metadata_col": "image_id"},
        "keep": list(rename),
        "rename": rename,
    }


def test_rename_to_a_misspelt_dicom_keyword_is_an_error() -> None:
    with pytest.raises(ValidationError, match="did you mean 'ManufacturerModelName'"):
        Metadata.model_validate(_metadata({"manufacturer model": "ManufacturerModel"}))


def test_rename_to_keywords_and_own_names_is_fine() -> None:
    rename = {"age": "PatientAge", "site": "Site", "liver (cm^3)": "LiverVolumeCm3"}
    assert Metadata.model_validate(_metadata(rename)).rename == rename
