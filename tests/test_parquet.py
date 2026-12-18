"""Hive-partitioned Parquet export."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.dataset as ds

from imgindex.parquet import csv_to_parquet


def test_csv_to_parquet_partitions_modalities_and_round_trips(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        {
            "SampleID": ["a", "b", "c"],
            "Modality": ["CT", None, "MR"],
            "BodyPartExamined": ["CHEST", "HEAD", None],
            "filepath": ["a.nii.gz", "b.nii.gz", "c.nii.gz"],
        }
    )
    output = csv_to_parquet(frame, tmp_path / "parquet")

    partitions = sorted(path.name for path in output.iterdir() if path.is_dir())
    assert partitions == ["Modality=CT", "Modality=MR", "Modality=__null__"]
    for partition in output.iterdir():
        files = list(partition.glob("*.parquet"))
        assert [path.name for path in files] == ["part-0.parquet"]

    loaded = (
        ds.dataset(output, partitioning="hive")
        .to_table()
        .to_pandas()
        .sort_values("SampleID")
        .reset_index(drop=True)
    )
    assert list(loaded["SampleID"]) == ["a", "b", "c"]
    assert list(loaded["Modality"]) == ["CT", "__null__", "MR"]
    assert list(loaded["filepath"]) == ["a.nii.gz", "b.nii.gz", "c.nii.gz"]
    assert loaded.loc[0, "BodyPartExamined"] == "CHEST"
    assert loaded.loc[1, "BodyPartExamined"] == "HEAD"
    assert pd.isna(loaded.loc[2, "BodyPartExamined"])


def test_csv_to_parquet_writes_mixed_number_and_text_as_text(tmp_path: Path) -> None:
    frame = pd.DataFrame(
        {
            "SampleID": ["a", "b"],
            "Modality": ["CT", "CT"],
            "filepath": ["a.nii.gz", "b.nii.gz"],
            "StudyYear": [2000, "2012; 2016"],
            "Age": [66.0, None],
        }
    )
    output = csv_to_parquet(frame, tmp_path / "parquet")

    loaded = ds.dataset(output, partitioning="hive").to_table().to_pandas()
    loaded = loaded.sort_values("SampleID").reset_index(drop=True)
    assert list(loaded["StudyYear"]) == ["2000", "2012; 2016"]
    assert loaded.loc[0, "Age"] == 66.0
    assert pd.isna(loaded.loc[1, "Age"])


def test_csv_to_parquet_keeps_object_columns_arrow_can_store(tmp_path: Path) -> None:
    # Object columns as a metadata join produces them: yes/no answers with a
    # gap, integers with a gap, and lists. None of these needs to be text.
    frame = pd.DataFrame(
        {
            "SampleID": ["a", "b", "c"],
            "Modality": ["CT", "CT", "CT"],
            "filepath": ["a.nii.gz", "b.nii.gz", "c.nii.gz"],
            "malignant": pd.Series([True, None, False], dtype=object),
            "pathology_t_stage": pd.Series([1, None, 3], dtype=object),
            "labels": pd.Series([["kidney", "tumor"], None, ["kidney"]], dtype=object),
            "StudyYear": pd.Series([2000, "2012; 2016", None], dtype=object),
        }
    )
    output = csv_to_parquet(frame, tmp_path / "parquet")

    schema = ds.dataset(output, partitioning="hive").schema
    assert str(schema.field("malignant").type) == "bool"
    assert str(schema.field("pathology_t_stage").type) == "int64"
    labels = schema.field("labels").type
    assert pa.types.is_list(labels)
    assert pa.types.is_string(labels.value_type)
    assert str(schema.field("StudyYear").type) == "string"
    loaded = ds.dataset(output, partitioning="hive").to_table().to_pydict()
    order = sorted(range(3), key=lambda row: loaded["SampleID"][row])
    assert [loaded["malignant"][row] for row in order] == [True, None, False]
    assert [loaded["StudyYear"][row] for row in order] == ["2000", "2012; 2016", None]
