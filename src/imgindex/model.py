"""Pandera schemas and validation for med-image index DataFrames.

Defines shared and index-type-specific column constraints for DICOM and NIfTI
indexes, plus helpers to validate index CSVs before downstream use.
"""

from __future__ import annotations

from typing import Literal

import pandas as pd
import pandera.pandas as pa
from pandera.typing import Series

IndexType = Literal["dicom", "nifti"]

MODALITY_COLUMN = "Modality"
ROI_NAMES_COLUMN = "ROINames"
FILE_TYPE_COLUMN = "file_type"
SEGMENTATION_MODALITY = "SEG"
MASK_FILE_TYPE = "mask"

CATEGORIES = ["human", "phantom", "animal", "synthetic"]

SUPPORTED_MODALITIES = [
    "CR",
    "CT",
    "DX",
    "FUSION",
    "MG",
    "MR",
    "NM",
    "OT",
    "PR",
    "PT",
    "REG",
    "RF",
    "RTDOSE",
    "RTPLAN",
    "RTSTRUCT",
    "RWV",
    "SC",
    "SEG",
    "SR",
    "US",
    "XA",
]


class BaseSchema(pa.DataFrameModel):
    """Shared columns required by all med-image index files."""

    SampleID: str = pa.Field(nullable=False)
    Modality: str = pa.Field(isin=SUPPORTED_MODALITIES, nullable=False)
    BodyPartExamined: str = pa.Field(nullable=True)


class DicomIndex(BaseSchema):
    """Schema for DICOM index CSVs keyed by series instance UID."""

    SeriesInstanceUID: str = pa.Field(unique=True, nullable=False)


class NiftiIndex(BaseSchema):
    """Schema for NIfTI index CSVs keyed by file path."""

    filepath: str = pa.Field(unique=True, nullable=False)
    ROINames: str | None = pa.Field(nullable=True)

    # Optional so that collections built before these columns existed still
    # validate. The NIfTI indexer always writes Category and Licence.
    PatientID: Series[str] | None = pa.Field(nullable=True)
    Category: Series[str] | None = pa.Field(isin=CATEGORIES, nullable=False)
    Licence: Series[str] | None = pa.Field(nullable=True)

    @pa.dataframe_check(
        error=(
            "If any row has Modality=SEG, ROINames must be present and "
            "non-null for those rows"
        ),
    )
    @classmethod
    def seg_requires_roi_names(cls, index_df: pd.DataFrame) -> bool:
        """Require ROINames for segmentation rows.

        Args:
            index_df: NIfTI index data under validation.

        Returns:
            True when every ``Modality=SEG`` row has a non-null ``ROINames`` value.

        Notes:
            Returns True when no segmentation rows are present.
        """
        is_segmentation_row = index_df[MODALITY_COLUMN] == SEGMENTATION_MODALITY
        if not is_segmentation_row.any():
            return True
        if ROI_NAMES_COLUMN not in index_df.columns:
            return False
        return index_df.loc[is_segmentation_row, ROI_NAMES_COLUMN].notna().all()

    @pa.dataframe_check(
        error=(
            "Rows with file_type=mask must have Modality=SEG, and only mask "
            "rows may have Modality=SEG"
        ),
    )
    @classmethod
    def masks_are_seg(cls, index_df: pd.DataFrame) -> bool:
        """Keep masks out of the image modality partitions.

        A mask filed under ``CT`` or ``MR`` is returned by a query for scans
        of that modality, and the collection then looks unannotated.

        Args:
            index_df: NIfTI index data under validation.

        Returns:
            True when ``file_type`` and ``Modality`` agree on every row.

        Notes:
            Returns True when the index has no ``file_type`` column.
        """
        if FILE_TYPE_COLUMN not in index_df.columns:
            return True
        is_mask_row = index_df[FILE_TYPE_COLUMN] == MASK_FILE_TYPE
        is_segmentation_row = index_df[MODALITY_COLUMN] == SEGMENTATION_MODALITY
        return bool((is_mask_row == is_segmentation_row).all())


def get_index_schema(index_type: IndexType) -> type[BaseSchema]:
    """Return the Pandera schema for an index type.

    Args:
        index_type: Either ``"dicom"`` or ``"nifti"``.

    Returns:
        The schema class used to validate the requested index format.
    """
    if index_type == "dicom":
        return DicomIndex
    return NiftiIndex


def validate_index(
    index_df: pd.DataFrame,
    index_type: str,
    *,
    lazy: bool = False,
) -> pd.DataFrame | None:
    """Validate an index DataFrame against the appropriate schema.

    Args:
        index_df: Raw or partially cleaned index data loaded from CSV.
        index_type: Either ``"dicom"`` or ``"nifti"``.
        lazy: When True, collect all validation errors and return ``None`` on
            failure instead of raising immediately.

    Returns:
        The validated DataFrame when checks pass, or ``None`` when ``lazy``
        is True and validation fails.

    Raises:
        ValueError: When ``lazy`` is False and the index fails validation.

    Notes:
        Assumes ``index_df`` already represents a single collection index and
        has not been mutated by prior validation calls.
    """
    index_schema = get_index_schema(index_type)

    try:
        validated_index_df = index_schema.validate(index_df, lazy=lazy)
    except (pa.errors.SchemaError, pa.errors.SchemaErrors) as validation_error:
        if not lazy:
            raise ValueError(
                f"Invalid {index_type.upper()} index: {validation_error}"
            ) from validation_error
        print(f"Invalid {index_type.upper()} index: {validation_error}")
        return None

    return validated_index_df


if __name__ == "__main__":
    sample_index_df = pd.read_csv(
        "notebooks/indexed_datasets/.imgtools/Totalsegmentator/index.csv"
    )
    validate_index(sample_index_df, "nifti", lazy=True)
