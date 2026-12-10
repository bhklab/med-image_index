"""Review report and header spot check. Nothing is downloaded."""

from __future__ import annotations

from pathlib import Path

import nibabel as nib
import numpy as np
import pandas as pd
import pytest
import SimpleITK as sitk
from imgnet.collections.source import CompositeSource, HttpSource

from imgindex.nifti.build import BuildResult, build_index
from imgindex.nifti.config import load_config
from imgindex.nifti.listing import Listing
from imgindex.nifti.report import render_report, run_spotcheck, write_report
from imgindex.parquet import csv_to_parquet

LICENCE = """
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
"""

DEMO = f"""
name: Demo
category: human
citation: Doe 2024
homepage: https://example.com/demo
description: synthetic review
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}/ct.nii.gz"
  mask: "{{ImageID}}/seg/{{ROIName}}.nii.gz"
modality:
  constant: CT
roi_names:
  placeholder: ROIName
metadata:
  file: meta.csv
  format: csv
  join:
    index_col: ImageID
    metadata_col: image_id
  keep: [age]
exclude:
  - glob: "holdout/*"
    reason: held-out test split
"""

MEMBERS = [
    "s1/ct.nii.gz",
    "s1/seg/liver.nii.gz",
    "s2/ct.nii.gz",
    "s2/seg/liver.nii.gz",
    "s2/seg/spleen.nii.gz",
    "other/stray.nii.gz",
    "readme.txt",
    "holdout/skip.nii.gz",
]


def _config(tmp_path: Path, body: str):
    path = tmp_path / "collection.yaml"
    path.write_text(body, encoding="utf-8")
    return load_config(path)


def _listing(members: list[str]) -> Listing:
    return Listing(
        members=members,
        sha256="abcdef1234567890",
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


def _patch_downloader(monkeypatch: pytest.MonkeyPatch, writer, source_cls=None) -> None:
    class FakeDownloader:
        def download(self, output_path, instance_ids=None, **kwargs) -> None:
            writer(Path(output_path), list(instance_ids or []))

    if source_cls is None:
        target = "imgnet.collections.source.ZenodoSource.get_downloader"
        monkeypatch.setattr(target, lambda self: FakeDownloader())
        return
    monkeypatch.setattr(source_cls, "get_downloader", lambda self: FakeDownloader())


def test_report_renders_every_section(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _config(tmp_path, DEMO)
    monkeypatch.setattr(
        "imgindex.nifti.build.fetch_member",
        _files(
            {"meta.csv": "image_id,age\ns1,40\ns2,50\ns0099,70\n"},
        ),
    )
    result = build_index(cfg, _listing(MEMBERS), tmp_path / "build")
    published = result.index.loc[result.index["SampleID"].astype(str) != "s1"].copy()
    template = (
        result.index.loc[
            (result.index["SampleID"].astype(str) == "s2")
            & (result.index["file_type"] == "scan")
        ]
        .head(1)
        .copy()
    )
    template["SampleID"] = "s3"
    template["filepath"] = "s3/ct.nii.gz"
    template["ImageID"] = "s3"
    published = pd.concat([published, template], ignore_index=True)
    published_root = tmp_path / "published"
    csv_to_parquet(published, published_root / cfg.name / "parquet")

    text = render_report(
        cfg,
        _listing(MEMBERS),
        result,
        published_dir=published_root,
        spotcheck=None,
    )
    assert text == render_report(
        cfg,
        _listing(MEMBERS),
        result,
        published_dir=published_root,
        spotcheck=None,
    )
    assert text.startswith("# Review: Demo\n")
    assert "Listed 2026-12-07T00:00:00+00:00; " in text
    assert "members_sha256 abcdef123456; " in text
    assert "8 members." in text
    assert "source=zenodo" in text
    assert "record_id=1" in text
    assert "Licence: CC-BY-4.0" in text
    assert "Evidence URL: https://example.com/licence" in text
    assert "Checked on: 2026-12-07" in text
    assert "Citation: Doe 2024" in text
    assert "Category: human" in text
    assert "PatientID: not mapped" in text
    assert "Homepage: https://example.com/demo" in text
    assert "| CT | 2 |" in text
    assert "| SEG | 3 |" in text
    assert "Samples: 2\n" in text
    assert "Scans: 2" in text
    assert "Masks: 3" in text
    assert "Distinct ROI names: 2" in text
    assert "- liver\n- spleen\n" in text
    assert "Unmatched NIfTI members: 1" in text
    assert "other/stray.nii.gz" in text
    assert "Non-NIfTI members ignored: 1" in text
    assert "Excluded: 1" in text
    assert "`holdout/*` (held-out test split): 1" in text
    assert "Scans with no mask: 0" in text
    assert "Masks with no scan: 0" in text
    assert "Samples outside median ± 3·MAD (median 1.5, MAD 0.5): 0" in text
    assert "Index keys matched: 2" in text
    assert "Index keys unmatched: 0" in text
    assert "Metadata keys with no index match: 1" in text
    assert "s0099" in text
    assert "Joined columns: age" in text
    assert "| CT | 2 | 2 |" in text
    assert "| SEG | 2 | 3 |" in text
    assert "Samples: 2 → 2" in text
    added = text.split("SampleIDs added: 1", 1)[1].split("SampleIDs removed:", 1)[0]
    removed = text.split("SampleIDs removed: 1", 1)[1].split("Columns added:", 1)[0]
    assert "s1" in added
    assert "s3" not in added
    assert "s3" in removed
    assert "s1" not in removed
    assert "Columns added: none" in text
    assert "Columns removed: none" in text
    headings = [
        "## Source and licence",
        "## Counts",
        "## Matching",
        "## Linkage",
        "## Metadata join",
        "## Compared with the published collection",
    ]
    positions = [text.index(heading) for heading in headings]
    assert positions == sorted(positions)
    assert "## Build failed" not in text
    assert "## Spot check" not in text

    path = write_report(text, cfg, tmp_path / "reviews")
    assert path == tmp_path / "reviews" / "Demo.md"
    assert path.read_text(encoding="utf-8") == text


def test_mask_count_outliers_when_mad_is_zero(tmp_path: Path) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: Spread
category: phantom
source:
  source: zenodo
  file_type: nifti
  record_id: "1"
{LICENCE}
patterns:
  scan: "{{ImageID}}/ct.nii.gz"
  mask: "{{ImageID}}/mask{{ROIName}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    rows: list[dict[str, object]] = []
    for sample, n_masks in (("a", 1), ("b", 1), ("c", 1), ("d", 4)):
        rows.append(
            {
                "SampleID": sample,
                "Modality": "CT",
                "file_type": "scan",
                "filepath": f"{sample}/ct.nii.gz",
                "ROINames": pd.NA,
            }
        )
        for index in range(n_masks):
            rows.append(
                {
                    "SampleID": sample,
                    "Modality": "SEG",
                    "file_type": "mask",
                    "filepath": f"{sample}/mask{index}.nii.gz",
                    "ROINames": "liver",
                }
            )
    frame = pd.DataFrame(rows)
    result = BuildResult(
        index=frame,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=frame.iloc[0:0],
        metadata_unmatched=[],
    )
    text = render_report(
        cfg,
        _listing(["a/ct.nii.gz"]),
        result,
        published_dir=None,
        spotcheck=None,
    )
    assert (
        "Samples whose mask count differs from the median (median 1, MAD 0): 1" in text
    )
    linkage = text.split("## Linkage", 1)[1].split("## Compared", 1)[0]
    assert "d: 4" in linkage
    assert "a: 1" not in linkage


def test_error_mode_renders_build_failed(tmp_path: Path) -> None:
    cfg = _config(tmp_path, DEMO)
    text = render_report(
        cfg,
        _listing(MEMBERS),
        None,
        published_dir=None,
        spotcheck=None,
        error="pattern exploded\nsecond line",
    )
    assert "## Build failed" in text
    assert "pattern exploded" in text
    assert "second line" in text
    assert text.index("## Build failed") < text.index("## Source and licence")
    assert "Licence: CC-BY-4.0" in text
    assert "members_sha256 abcdef123456" in text
    assert "No published collection named Demo." in text
    assert "## Counts" not in text
    assert "## Matching" not in text


def _write_volume(output_path: Path, instance_ids: list[str], *, valid: bool) -> None:
    for member in instance_ids:
        target = output_path / member
        target.parent.mkdir(parents=True, exist_ok=True)
        if valid:
            sitk.WriteImage(sitk.Image([4, 4, 4], sitk.sitkUInt8), str(target))
        else:
            target.write_bytes(b"not a nifti")


def _spot_result() -> BuildResult:
    frame = pd.DataFrame(
        {
            "SampleID": ["s1", "s1"],
            "Modality": ["CT", "SEG"],
            "file_type": ["scan", "mask"],
            "filepath": ["s1/ct.nii.gz", "s1/seg/liver.nii.gz"],
            "ROINames": [pd.NA, "liver"],
        }
    )
    return BuildResult(
        index=frame,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=frame.iloc[0:0],
        metadata_unmatched=[],
    )


def test_spotcheck_reads_valid_headers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: Spot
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
    calls: list[tuple[Path, list[str]]] = []

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        calls.append((output_path, instance_ids))
        _write_volume(output_path, instance_ids, valid=True)

    _patch_downloader(monkeypatch, writer)
    result = _spot_result()
    first = run_spotcheck(cfg, result, tmp_path / "build")
    second = run_spotcheck(cfg, result, tmp_path / "build-again")
    assert first == second
    assert [kind for _, kind, _, _ in first.checks] == ["scan", "mask"]
    assert all(ok for _, _, ok, _ in first.checks)
    assert {detail for _, _, _, detail in first.checks} == {"4×4×4 × 1×1×1"}
    assert [ids for _, ids in calls] == [
        ["s1/ct.nii.gz"],
        ["s1/seg/liver.nii.gz"],
        ["s1/ct.nii.gz"],
        ["s1/seg/liver.nii.gz"],
    ]
    assert {path.parent.name for path, _ in calls} == {"spotcheck"}


def test_spotcheck_reports_a_corrupt_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: Corrupt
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
    _patch_downloader(
        monkeypatch,
        lambda output_path, instance_ids: _write_volume(
            output_path, instance_ids, valid=False
        ),
    )
    result = _spot_result()
    spot = run_spotcheck(cfg, result, tmp_path / "build", n_scans=1, n_masks=0)
    assert len(spot.checks) == 1
    member, kind, ok, detail = spot.checks[0]
    assert member == "s1/ct.nii.gz"
    assert kind == "scan"
    assert ok is False
    assert detail


def test_spotcheck_accepts_a_header_nibabel_can_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Skew")

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        affine = np.eye(4)
        # Real TotalSegmentator MRI case: sform is just off orthonormal.
        affine[0, 1] = 1.6e-4
        image = nib.Nifti1Image(np.zeros((4, 4, 4), dtype=np.uint8), affine)
        for member in instance_ids:
            target = output_path / member
            target.parent.mkdir(parents=True, exist_ok=True)
            nib.save(image, target)

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _spot_result(), tmp_path / "build", n_scans=1, n_masks=0)
    member, kind, ok, detail = spot.checks[0]
    assert (member, kind, ok) == ("s1/ct.nii.gz", "scan", True)
    assert detail.startswith("(nibabel) 4×4×4 × 1×1×1")
    assert "orthonormal" in detail
    text = render_report(
        cfg,
        _listing(["s1/ct.nii.gz"]),
        _spot_result(),
        published_dir=None,
        spotcheck=spot,
    )
    assert "ok (nibabel)" in text
    assert "SimpleITK:" in text


def _six_members() -> tuple[list[str], list[str]]:
    scans = [f"s{index}/ct.nii.gz" for index in range(1, 4)]
    masks = [f"s{index}/seg/liver.nii.gz" for index in range(1, 4)]
    return scans, masks


def _six_result() -> BuildResult:
    scans, masks = _six_members()
    rows: list[dict[str, object]] = []
    for path in scans:
        sample = path.split("/", 1)[0]
        rows.append(
            {
                "SampleID": sample,
                "Modality": "CT",
                "file_type": "scan",
                "filepath": path,
                "ROINames": pd.NA,
            }
        )
    for path in masks:
        sample = path.split("/", 1)[0]
        rows.append(
            {
                "SampleID": sample,
                "Modality": "SEG",
                "file_type": "mask",
                "filepath": path,
                "ROINames": "liver",
            }
        )
    frame = pd.DataFrame(rows)
    return BuildResult(
        index=frame,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=frame.iloc[0:0],
        metadata_unmatched=[],
    )


def _spot_cfg(tmp_path: Path, name: str):
    return _config(
        tmp_path,
        f"""
name: {name}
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


def test_spotcheck_downloads_each_loose_member_on_its_own(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Batch")
    calls: list[list[str]] = []

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        calls.append(instance_ids)
        _write_volume(output_path, instance_ids, valid=True)

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _six_result(), tmp_path / "build")
    scans, masks = _six_members()
    assert [len(call) for call in calls] == [1, 1, 1, 1, 1, 1]
    assert sorted(call[0] for call in calls) == sorted(scans + masks)
    assert [(member, kind, ok) for member, kind, ok, _ in spot.checks] == [
        *[(path, "scan", True) for path in scans],
        *[(path, "mask", True) for path in masks],
    ]


def test_spotcheck_records_a_download_error_for_every_member(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Failed")
    calls: list[list[str]] = []

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        calls.append(instance_ids)
        raise RuntimeError("tarball failed")

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _six_result(), tmp_path / "build")
    scans, masks = _six_members()
    assert [len(call) for call in calls] == [1, 1, 1, 1, 1, 1]
    assert sorted(call[0] for call in calls) == sorted(scans + masks)
    assert [(member, kind, ok, detail) for member, kind, ok, detail in spot.checks] == [
        *[(path, "scan", False, "RuntimeError: tarball failed") for path in scans],
        *[(path, "mask", False, "RuntimeError: tarball failed") for path in masks],
    ]


def test_spotcheck_downloads_a_single_tar_source_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: OneTar
category: human
source:
  source: http
  file_type: nifti
  url: https://example.com/labels.tar.gz
{LICENCE}
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    scans = ["a.nii.gz", "b.nii.gz"]
    rows = [
        {
            "SampleID": path,
            "Modality": "CT",
            "file_type": "scan",
            "filepath": path,
            "ROINames": pd.NA,
        }
        for path in scans
    ]
    frame = pd.DataFrame(rows)
    result = BuildResult(
        index=frame,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=frame.iloc[0:0],
        metadata_unmatched=[],
    )
    calls: list[list[str]] = []

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        calls.append(instance_ids)
        _write_volume(output_path, instance_ids, valid=True)

    _patch_downloader(monkeypatch, writer, HttpSource)
    spot = run_spotcheck(cfg, result, tmp_path / "build", n_scans=2, n_masks=0)
    assert len(calls) == 1
    assert sorted(calls[0]) == scans
    assert all(ok for _, _, ok, _ in spot.checks)


def test_spotcheck_keeps_a_tar_together_and_isolates_its_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: Tasks
category: human
source:
  source: composite
  file_type: nifti
  sources:
    - source: http
      file_type: nifti
      url: https://example.com/Task01_BrainTumour.tar
    - source: http
      file_type: nifti
      url: https://example.com/Task02_Heart.tar
{LICENCE}
patterns:
  scan: "{{Task}}/imagesTr/{{CaseID}}.nii.gz"
modality:
  constant: MR
roi_names:
  constant: liver
""",
    )
    brain = [
        "Task01_BrainTumour/imagesTr/a.nii.gz",
        "Task01_BrainTumour/imagesTr/b.nii.gz",
    ]
    heart = "Task02_Heart/imagesTr/c.nii.gz"
    rows = []
    for path in [*brain, heart]:
        rows.append(
            {
                "SampleID": path,
                "Modality": "MR",
                "file_type": "scan",
                "filepath": path,
                "ROINames": pd.NA,
            }
        )
    frame = pd.DataFrame(rows)
    result = BuildResult(
        index=frame,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=frame.iloc[0:0],
        metadata_unmatched=[],
    )
    calls: list[list[str]] = []

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        calls.append(instance_ids)
        if any(member.startswith("Task01_BrainTumour/") for member in instance_ids):
            raise TimeoutError("streaming Task01 timed out")
        _write_volume(output_path, instance_ids, valid=True)

    _patch_downloader(monkeypatch, writer, CompositeSource)
    spot = run_spotcheck(cfg, result, tmp_path / "build", n_scans=3, n_masks=0)
    assert sorted(tuple(sorted(call)) for call in calls) == [
        tuple(sorted(brain)),
        (heart,),
    ]
    by_member = {member: (ok, detail) for member, _kind, ok, detail in spot.checks}
    assert by_member[heart] == (True, "4×4×4 × 1×1×1")
    assert by_member[brain[0]] == (False, "TimeoutError: streaming Task01 timed out")
    assert by_member[brain[1]] == (False, "TimeoutError: streaming Task01 timed out")


def test_spotcheck_keeps_files_written_before_a_download_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Partial")

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        _write_volume(output_path, ["s1/ct.nii.gz"], valid=True)
        raise RuntimeError("stopped early")

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _spot_result(), tmp_path / "build")
    assert spot.checks == [
        ("s1/ct.nii.gz", "scan", True, "4×4×4 × 1×1×1"),
        ("s1/seg/liver.nii.gz", "mask", False, "RuntimeError: stopped early"),
    ]


def test_spotcheck_reports_members_missing_after_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Missing")
    calls: list[list[str]] = []

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        calls.append(instance_ids)

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _six_result(), tmp_path / "build")
    scans, masks = _six_members()
    assert [len(call) for call in calls] == [1, 1, 1, 1, 1, 1]
    assert sorted(call[0] for call in calls) == sorted(scans + masks)
    assert [(member, kind, ok, detail) for member, kind, ok, detail in spot.checks] == [
        *[(path, "scan", False, "not downloaded") for path in scans],
        *[(path, "mask", False, "not downloaded") for path in masks],
    ]


def test_spotcheck_does_not_read_another_members_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Flat")

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        # A downloader that drops folders, and only s1/ct.nii.gz succeeds.
        for member in instance_ids:
            if member != "s1/ct.nii.gz":
                raise TimeoutError(f"{member} timed out")
            image = sitk.Image([4, 4, 4], sitk.sitkUInt8)
            sitk.WriteImage(image, str(output_path / Path(member).name))

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _six_result(), tmp_path / "build")
    by_member = {member: (ok, detail) for member, _kind, ok, detail in spot.checks}
    assert by_member["s1/ct.nii.gz"] == (True, "4×4×4 × 1×1×1")
    assert by_member["s2/ct.nii.gz"] == (False, "TimeoutError: s2/ct.nii.gz timed out")
    assert by_member["s3/ct.nii.gz"] == (False, "TimeoutError: s3/ct.nii.gz timed out")


def test_spotcheck_ignores_files_from_an_earlier_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _spot_cfg(tmp_path, "Stale")
    build = tmp_path / "build"
    _write_volume(build / "spotcheck", ["s1/ct.nii.gz"], valid=True)

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        raise ConnectionError("network down")

    _patch_downloader(monkeypatch, writer)
    spot = run_spotcheck(cfg, _spot_result(), build)
    assert [ok for _member, _kind, ok, _detail in spot.checks] == [False, False]


def test_spotcheck_refuses_an_ambiguous_basename_in_one_call(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg = _config(
        tmp_path,
        f"""
name: OneTar
category: human
source:
  source: http
  file_type: nifti
  url: https://example.com/images.tar.gz
{LICENCE}
patterns:
  scan: "{{ImageID}}/ct.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
    )
    scans = ["a/ct.nii.gz", "b/ct.nii.gz"]
    frame = pd.DataFrame(
        {
            "SampleID": ["a", "b"],
            "Modality": ["CT", "CT"],
            "file_type": ["scan", "scan"],
            "filepath": scans,
            "ROINames": [pd.NA, pd.NA],
        }
    )
    result = BuildResult(
        index=frame,
        unmatched=[],
        non_nifti=0,
        excluded=[],
        duplicates=frame.iloc[0:0],
        metadata_unmatched=[],
    )

    def writer(output_path: Path, instance_ids: list[str]) -> None:
        # Both members share one tar call; the downloader flattens them, so
        # the second write overwrites the first.
        for _member in instance_ids:
            sitk.WriteImage(
                sitk.Image([4, 4, 4], sitk.sitkUInt8), str(output_path / "ct.nii.gz")
            )

    _patch_downloader(monkeypatch, writer, HttpSource)
    spot = run_spotcheck(cfg, result, tmp_path / "build", n_scans=2, n_masks=0)
    assert [(ok, detail) for _m, _k, ok, detail in spot.checks] == [
        (False, "not downloaded"),
        (False, "not downloaded"),
    ]
