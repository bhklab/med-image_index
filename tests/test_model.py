"""Schema checks for DICOM and NIfTI index frames."""

from __future__ import annotations

import pandas as pd
import pytest

from imgindex.model import DICOM_BODY_PARTS, validate_index


def _nifti_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "SampleID": ["s1"],
            "Modality": ["CT"],
            "BodyPartExamined": ["ABDOMEN"],
            "filepath": ["s1/ct.nii.gz"],
            "ROINames": ["liver"],
        }
    )


def test_body_part_terms_include_annex_l_and_not_tooth() -> None:
    assert "BRAIN" in DICOM_BODY_PARTS
    assert "WHOLEBODY" in DICOM_BODY_PARTS
    assert "CHESTABDPELVIS" in DICOM_BODY_PARTS
    assert "TOOTH" not in DICOM_BODY_PARTS


def test_valid_nifti_frame_passes() -> None:
    validated = validate_index(_nifti_frame(), "nifti")
    assert validated is not None
    assert len(validated) == 1


def test_seg_without_roi_names_fails() -> None:
    frame = _nifti_frame()
    frame["Modality"] = ["SEG"]
    frame["ROINames"] = [None]
    with pytest.raises(ValueError, match="ROINames"):
        validate_index(frame, "nifti")


def test_mask_under_image_modality_fails() -> None:
    frame = _nifti_frame()
    frame["file_type"] = ["mask"]
    with pytest.raises(ValueError, match="file_type=mask"):
        validate_index(frame, "nifti")


def test_scan_under_seg_fails() -> None:
    frame = _nifti_frame()
    frame["Modality"] = ["SEG"]
    frame["file_type"] = ["scan"]
    with pytest.raises(ValueError, match="file_type=mask"):
        validate_index(frame, "nifti")


def test_mask_under_seg_passes() -> None:
    frame = _nifti_frame()
    frame["Modality"] = ["SEG"]
    frame["file_type"] = ["mask"]
    assert validate_index(frame, "nifti") is not None


def test_unknown_category_fails() -> None:
    frame = _nifti_frame()
    frame["Category"] = ["robot"]
    with pytest.raises(ValueError, match="robot"):
        validate_index(frame, "nifti")


def test_dicom_duplicate_series_uid_fails() -> None:
    frame = pd.DataFrame(
        {
            "SampleID": ["a", "b"],
            "Modality": ["CT", "MR"],
            "BodyPartExamined": ["CHEST", "HEAD"],
            "SeriesInstanceUID": ["1.2.3", "1.2.3"],
        }
    )
    with pytest.raises(ValueError, match="SeriesInstanceUID"):
        validate_index(frame, "dicom")


def test_unknown_modality_fails() -> None:
    frame = _nifti_frame()
    frame["Modality"] = ["ZZ"]
    with pytest.raises(ValueError, match="ZZ"):
        validate_index(frame, "nifti")
