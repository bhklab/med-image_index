"""Build an index from a synthetic member list. Nothing is downloaded."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from imgindex.model import validate_index
from imgindex.nifti.build import BuildError, build_index
from imgindex.nifti.config import load_config
from imgindex.nifti.listing import Listing

LICENCE = """
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
"""


def _config(tmp_path: Path, body: str):
    path = tmp_path / "collection.yaml"
    path.write_text(body, encoding="utf-8")
    return load_config(path)


def _listing(members: list[str]) -> Listing:
    return Listing(
        members=members,
        sha256="abc",
        listed_at="2026-12-07T00:00:00+00:00",
        pins=[{"source": "zenodo", "record_id": "1"}],
    )


def _files(mapping: dict[str, str]):
    def fetch(cfg, member_id: str, dest_dir: Path) -> Path:
        destination = Path(dest_dir)
        target = destination / member_id
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_text(mapping[member_id], encoding="utf-8")
        except KeyError as exc:
            raise AssertionError(f"unexpected fetch of {member_id}") from exc
        return target

    return fetch


def test_totalsegmentator_style_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    subjects = ["s0001", "s0002"]
    rois = ["liver", "spleen", "kidney"]
    members = []
    for subject in subjects:
        root = f"Totalsegmentator_dataset_v300/{subject}"
        members.append(f"{root}/ct.nii.gz")
        members.extend(f"{root}/segmentations/{roi}.nii.gz" for roi in rois)
    cfg = _config(
        tmp_path,
        f"""
name: Totalsegmentator
category: human
description: TotalSegmentator v3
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
    extract: 'id:(s\\d+)'
  keep: [age, sex]
  rename:
    sex: PatientSex
""",
    )
    monkeypatch.setattr(
        "imgindex.nifti.build.fetch_member",
        _files(
            {
                "Totalsegmentator_dataset_v300/meta.csv": (
                    "image_id;age;sex\nid:s0001;50;M\nid:s0002;60;F\nid:s0099;70;X\n"
                )
            }
        ),
    )
    result = build_index(cfg, _listing(members), tmp_path / "build")
    index = result.index
    assert validate_index(index, "nifti") is not None
    assert list(index.columns[:9]) == [
        "SampleID",
        "Modality",
        "file_type",
        "filepath",
        "BodyPartExamined",
        "ROINames",
        "Category",
        "Licence",
        "ImageID",
    ]
    assert "PatientID" not in index.columns
    assert set(index["Category"]) == {"human"}
    assert set(index["Licence"]) == {"CC-BY-4.0"}
    assert "ROIName" not in index.columns
    assert list(index.columns[-2:]) == ["age", "PatientSex"]

    scans = index[index["file_type"] == "scan"]
    masks = index[index["file_type"] == "mask"]
    assert len(scans) == 2
    assert len(masks) == 6
    assert set(scans["Modality"]) == {"CT"}
    assert set(masks["Modality"]) == {"SEG"}
    assert set(scans["SampleID"]) == {"s0001", "s0002"}
    assert set(masks["SampleID"]) == {"s0001", "s0002"}
    assert scans["ROINames"].isna().all()
    assert set(masks["ROINames"]) == set(rois)
    assert set(index["BodyPartExamined"]) == {"WHOLEBODY"}
    ages = {
        sample: int(age)
        for sample, age in scans[["SampleID", "age"]].itertuples(index=False)
    }
    assert ages == {"s0001": 50, "s0002": 60}
    assert result.metadata_unmatched == ["s0099"]
    assert result.unmatched == []
    assert result.non_nifti == 0
    assert result.duplicates.empty


def test_amos_style_ranges_and_labels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    members = [
        "amos22/imagesTr/amos_0500.nii.gz",
        "amos22/labelsTr/amos_0500.nii.gz",
        "amos22/imagesTr/amos_0501.nii.gz",
        "amos22/labelsTr/amos_0501.nii.gz",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: AMOS
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: amos22/imagesTr/amos_{{ImageID:d}}.nii.gz
  mask: amos22/labelsTr/amos_{{ImageID:d}}.nii.gz
modality:
  placeholder: ImageID
  ranges:
    - min: 0
      max: 500
      value: CT
    - min: 501
      value: MR
body_part: ABDOMEN
roi_names:
  labels_file: amos22/dataset.json
  key: labels
  exclude: [background]
  sep: ", "
""",
    )
    monkeypatch.setattr(
        "imgindex.nifti.build.fetch_member",
        _files(
            {
                "amos22/dataset.json": (
                    '{"labels": {"0": "background", "1": "liver", "2": "spleen"}}'
                )
            }
        ),
    )
    result = build_index(cfg, _listing(members), tmp_path / "build")
    index = result.index
    scans = index[index["file_type"] == "scan"].set_index("SampleID")
    masks = index[index["file_type"] == "mask"]
    assert scans.loc["500", "Modality"] == "CT"
    assert scans.loc["501", "Modality"] == "MR"
    assert set(masks["Modality"]) == {"SEG"}
    assert set(masks["ROINames"]) == {"liver, spleen"}
    assert scans["ROINames"].isna().all()
    assert set(index["BodyPartExamined"]) == {"ABDOMEN"}
    assert set(index["ImageID"]) == {"500", "501"}
    assert result.metadata_unmatched == []


def test_archive_stem_twins_anchored_pattern_builds(tmp_path: Path) -> None:
    members = [
        "labels.tar/s0001/ct.nii.gz",
        "s0001/ct.nii.gz",
        "labels.tar/s0002/ct.nii.gz",
        "s0002/ct.nii.gz",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: Loose
category: human
source:
  source: http
  file_type: nifti
  url: https://example.com/labels.tar.gz
{LICENCE}
patterns:
  scan: "{{ImageID}}/ct.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    result = build_index(cfg, _listing(members), tmp_path / "build")
    assert sorted(result.index["filepath"]) == ["s0001/ct.nii.gz", "s0002/ct.nii.gz"]
    assert result.duplicates.empty


def test_duplicate_normalized_placeholders(tmp_path: Path) -> None:
    members = [
        "amos22/imagesTr/amos_0007.nii.gz",
        "amos22/imagesTr/amos_007.nii.gz",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: Normalized
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: amos22/imagesTr/amos_{{ImageID:d}}.nii.gz
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    with pytest.raises(BuildError, match="placeholder") as caught:
        build_index(cfg, _listing(members), tmp_path / "build")
    assert len(caught.value.duplicates) == 2


def test_excluded_and_non_nifti_counts(tmp_path: Path) -> None:
    members = [
        "data/s0001/ct.nii.gz",
        "data/s0002/ct.nii.gz",
        "data/s0002/notes.txt",
        "data/readme.txt",
        "data/s0001/notes.json",
        "other/stray.nii.gz",
        "data/s0004/ct.nii",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: Filtered
category: phantom
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: data/{{ImageID}}/ct.nii.gz
modality:
  constant: CT
body_part: null
roi_names:
  constant: phantom
exclude:
  - glob: "data/s0002/*"
    reason: held-out test split
""",
    )
    result = build_index(cfg, _listing(members), tmp_path / "build")
    assert result.excluded == [
        "data/s0002/ct.nii.gz",
        "data/s0002/notes.txt",
    ]
    assert result.non_nifti == 2
    assert set(result.unmatched) == {"other/stray.nii.gz", "data/s0004/ct.nii"}
    assert set(result.index["SampleID"]) == {"s0001"}
    assert result.index["BodyPartExamined"].isna().all()


def test_modality_miss_names_the_file(tmp_path: Path) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: Unruled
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
    listing = _listing(["p/abc.nii.gz"])
    with pytest.raises(BuildError, match="p/abc.nii.gz"):
        build_index(cfg, listing, tmp_path / "build")


def _patient_config(tmp_path: Path, *, patient_id: str, licence: str = LICENCE):
    return _config(
        tmp_path,
        f"""
name: Patients
category: animal
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{licence}
patterns:
  scan: data/{{ImageID}}/ct.nii.gz
modality:
  constant: CT
roi_names:
  constant: liver
metadata:
  file: data/meta.csv
  format: csv
  join:
    index_col: ImageID
    metadata_col: scan
  keep: [subject, age]
{patient_id}
""",
    )


PATIENT_MEMBERS = [
    "data/s1/ct.nii.gz",
    "data/s2/ct.nii.gz",
    "data/s3/ct.nii.gz",
]
# s1 and s2 are the same subject; s3 has no subject recorded.
PATIENT_META = {"data/meta.csv": "scan,subject,age\ns1,7,50\ns2,7,51\ns3,,60\n"}


def test_patient_id_mapped_from_metadata_column(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _patient_config(
        tmp_path,
        patient_id="""
patient_id:
  column: subject
  evidence: The source README says subject is the patient number.
""",
    )
    monkeypatch.setattr("imgindex.nifti.build.fetch_member", _files(PATIENT_META))

    index = build_index(cfg, _listing(PATIENT_MEMBERS), tmp_path / "build").index

    assert validate_index(index, "nifti") is not None
    assert list(index.columns[:2]) == ["SampleID", "PatientID"]
    assert "subject" not in index.columns
    patient_by_sample = dict(zip(index["SampleID"], index["PatientID"], strict=True))
    assert patient_by_sample["s1"] == "7"
    assert patient_by_sample["s2"] == "7"
    assert pd.isna(patient_by_sample["s3"])
    assert set(index["Category"]) == {"animal"}


def test_patient_id_column_must_exist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _patient_config(
        tmp_path,
        patient_id="""
patient_id:
  column: participant
  evidence: The README says so.
""",
    )
    monkeypatch.setattr("imgindex.nifti.build.fetch_member", _files(PATIENT_META))

    with pytest.raises(BuildError, match="participant"):
        build_index(cfg, _listing(PATIENT_MEMBERS), tmp_path / "build")


def test_unvouched_patient_id_column_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _patient_config(tmp_path, patient_id="")
    cfg.metadata.rename = {"subject": "PatientID"}
    monkeypatch.setattr("imgindex.nifti.build.fetch_member", _files(PATIENT_META))

    with pytest.raises(BuildError, match="patient_id"):
        build_index(cfg, _listing(PATIENT_MEMBERS), tmp_path / "build")


def test_body_part_from_placeholder_and_column(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    members = [
        "Task01_Brain/imagesTr/a.nii.gz",
        "Task03_Liver/imagesTr/b.nii.gz",
    ]
    cfg = _config(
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
  scan: "{{Task}}/imagesTr/{{CaseID}}.nii.gz"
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
    index = build_index(cfg, _listing(members), tmp_path / "build").index
    by_case = dict(zip(index["CaseID"], index["BodyPartExamined"], strict=True))
    assert by_case == {"a": "BRAIN", "b": "LIVER"}

    column_cfg = _config(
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
  scan: "{{Task}}/imagesTr/{{CaseID}}.nii.gz"
modality:
  constant: MR
body_part:
  column: Organ
  values:
    "liver": LIVER
    "brain": BRAIN
roi_names:
  constant: lesion
metadata:
  file: meta.csv
  format: csv
  join:
    index_col: CaseID
    metadata_col: case_id
  keep: [organ]
  rename:
    organ: Organ
""",
    )
    monkeypatch.setattr(
        "imgindex.nifti.build.fetch_member",
        _files({"meta.csv": "case_id,organ\na,brain\nb,liver\n"}),
    )
    index = build_index(column_cfg, _listing(members), tmp_path / "build-col").index
    by_case = dict(zip(index["CaseID"], index["BodyPartExamined"], strict=True))
    assert by_case == {"a": "BRAIN", "b": "LIVER"}


def test_body_part_unmatched_lists_the_values(tmp_path: Path) -> None:
    cfg = _config(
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
  scan: "{{Task}}.nii.gz"
modality:
  constant: CT
body_part:
  placeholder: Task
  values:
    "Task01.*": BRAIN
roi_names:
  constant: lesion
""",
    )
    with pytest.raises(BuildError, match="Task99") as caught:
        build_index(cfg, _listing(["Task99.nii.gz"]), tmp_path / "build")
    assert "BRAIN" in str(caught.value)
    assert "Task01.*" in str(caught.value)


def test_labels_file_per_group_and_both_map_shapes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    members = [
        "Task01_Brain/imagesTr/BRATS_001.nii.gz",
        "Task01_Brain/labelsTr/BRATS_001.nii.gz",
        "Task01_Brain/imagesTr/BRATS_002.nii.gz",
        "Task01_Brain/labelsTr/BRATS_002.nii.gz",
        "Task03_Liver/imagesTr/liver_01.nii.gz",
        "Task03_Liver/labelsTr/liver_01.nii.gz",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: Decathlon
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{Task}}/images{{Split}}/{{CaseID}}.nii.gz"
  mask: "{{Task}}/labels{{Split}}/{{CaseID}}.nii.gz"
modality:
  constant: MR
body_part: null
roi_names:
  labels_file: "{{Task}}/dataset.json"
  key: labels
  exclude: [background]
""",
    )
    fetched: list[str] = []

    def fetch(cfg, member_id: str, dest_dir: Path) -> Path:
        fetched.append(member_id)
        return _files(
            {
                # id -> name, inserted out of id order (Medical Decathlon).
                "Task01_Brain/dataset.json": (
                    '{"labels": {"2": "edema", "0": "background", "1": "necrotic"}}'
                ),
                # name -> id (MSWAL).
                "Task03_Liver/dataset.json": (
                    '{"labels": {"liver": 1, "background": 0, "tumour": 2}}'
                ),
            }
        )(cfg, member_id, dest_dir)

    monkeypatch.setattr("imgindex.nifti.build.fetch_member", fetch)
    index = build_index(cfg, _listing(members), tmp_path / "build").index
    masks = index[index["file_type"] == "mask"]
    by_task = {task: set(group["ROINames"]) for task, group in masks.groupby("Task")}
    assert by_task == {
        "Task01_Brain": {"necrotic, edema"},
        "Task03_Liver": {"liver, tumour"},
    }
    assert fetched == [
        "Task01_Brain/dataset.json",
        "Task03_Liver/dataset.json",
    ]


def test_duplicate_metadata_keys_can_be_dropped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    members = [
        "amos22/imagesTr/amos_0500.nii.gz",
        "amos22/imagesTr/amos_0501.nii.gz",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: AMOS
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: amos22/imagesTr/amos_{{ImageID:d}}.nii.gz
modality:
  constant: CT
body_part: ABDOMEN
roi_names:
  constant: liver
metadata:
  file: labeled_data_meta.csv
  format: csv
  duplicates: drop
  join:
    index_col: ImageID
    metadata_col: amos_id
  keep: [sex]
""",
    )
    monkeypatch.setattr(
        "imgindex.nifti.build.fetch_member",
        _files({"labeled_data_meta.csv": ("amos_id,sex\n500,M\n500,F\n501,F\n")}),
    )
    result = build_index(cfg, _listing(members), tmp_path / "build")
    by_id = dict(zip(result.index["ImageID"], result.index["sex"], strict=True))
    assert by_id["501"] == "F"
    assert pd.isna(by_id["500"])
    note = result.metadata_notes[0]
    assert note.dropped_keys == ["500"]
    assert note.scans_lost == 1

    from imgindex.nifti.report import render_report

    text = render_report(
        cfg, _listing(members), result, published_dir=None, spotcheck=None
    )
    assert "Dropped duplicate metadata keys: 1" in text
    assert "500" in text
    assert "Scans that lost metadata: 1" in text


def test_nested_json_records_and_a_second_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    members = ["data/s1/ct.nii.gz", "data/s2/ct.nii.gz"]
    cfg = _config(
        tmp_path,
        f"""
name: Nested
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: data/{{ImageID}}/ct.nii.gz
modality:
  constant: CT
roi_names:
  constant: liver
metadata:
  - file: cases.json
    format: json
    records: dataset.cases
    join:
      index_col: ImageID
      metadata_col: id
    keep: [patient.age]
    rename:
      patient.age: PatientAge
  - file: sites.csv
    format: csv
    join:
      index_col: ImageID
      metadata_col: scan
    keep: [site]
""",
    )
    monkeypatch.setattr(
        "imgindex.nifti.build.fetch_member",
        _files(
            {
                "cases.json": (
                    '{"dataset": {"cases": ['
                    '{"id": "s1", "patient": {"age": 40}},'
                    '{"id": "s2", "patient": {"age": 55}}'
                    "]}}"
                ),
                "sites.csv": "scan,site\ns1,east\ns2,west\n",
            }
        ),
    )
    index = build_index(cfg, _listing(members), tmp_path / "build").index
    by_id = index.set_index("ImageID")
    assert int(by_id.loc["s1", "PatientAge"]) == 40
    assert by_id.loc["s2", "site"] == "west"
    assert list(index.columns[-2:]) == ["PatientAge", "site"]


def test_wildcard_is_not_a_column_and_overlap_is_listed(tmp_path: Path) -> None:
    members = [
        "ImageArchive/images/s1/ct.nii.gz",
        "MaskArchive/labels/s1/liver.nii.gz",
        "shared/both.nii.gz",
    ]
    cfg = _config(
        tmp_path,
        f"""
name: Wild
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{_}}/images/{{ImageID}}/ct.nii.gz"
  mask: "{{_}}/labels/{{ImageID}}/{{_}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    result = build_index(cfg, _listing(members), tmp_path / "build")
    assert set(result.index["SampleID"]) == {"s1"}
    assert not any(column.startswith("_w") for column in result.index.columns)
    assert "_" not in result.index.columns
    assert result.pattern_overlaps == []

    overlap_cfg = _config(
        tmp_path,
        f"""
name: Overlap
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "shared/{{ImageID}}.nii.gz"
  mask: "shared/{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    overlap = build_index(overlap_cfg, _listing(members), tmp_path / "overlap")
    assert list(overlap.index["file_type"]) == ["mask"]
    assert overlap.pattern_overlaps == ["shared/both.nii.gz"]

    from imgindex.nifti.report import render_report

    text = render_report(
        overlap_cfg,
        _listing(members),
        overlap,
        published_dir=None,
        spotcheck=None,
    )
    assert "Files matched by both scan and mask patterns: 1" in text
    assert "shared/both.nii.gz" in text


def test_wildcard_matches_part_of_a_segment(tmp_path: Path) -> None:
    members = ["img_extra_s1.nii.gz", "img_other_tail_s2.nii.gz"]
    cfg = _config(
        tmp_path,
        f"""
name: Partial
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "img_{{_}}_{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    index = build_index(cfg, _listing(members), tmp_path / "build").index
    assert set(index["SampleID"]) == {"s1", "s2"}
    assert list(index.columns) == [
        "SampleID",
        "Modality",
        "file_type",
        "filepath",
        "BodyPartExamined",
        "ROINames",
        "Category",
        "Licence",
        "ImageID",
    ]


def test_missing_licence_gives_null_licence_column(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    no_licence = """
licence:
  spdx: null
  evidence_url: null
  checked_on: 2026-12-08
  note: No licence on the record page or in the README.
"""
    cfg = _patient_config(tmp_path, patient_id="", licence=no_licence)
    monkeypatch.setattr("imgindex.nifti.build.fetch_member", _files(PATIENT_META))

    index = build_index(cfg, _listing(PATIENT_MEMBERS), tmp_path / "build").index

    assert index["Licence"].isna().all()
