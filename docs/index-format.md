# Index format

A collection lives in `indexed_datasets/<Name>/`. A NIfTI build writes three files there: `source.json`, a Parquet dataset, and `provenance.json`.

## Parquet

Rows are a hive-partitioned Parquet dataset, compressed with zstd. One file per modality:

```text
indexed_datasets/<Name>/parquet/Modality=<M>/part-0.parquet
```

`Modality` is the partition key. An empty or missing modality is written as the partition `__null__`. Characters that cannot appear in a path segment are replaced with `_`.

Check a local build with:

```bash
pixi run validate          # every collection under indexed_datasets/
pixi run validate <Name>   # one collection
```

## Columns

Every index includes:

| Column | Constraint |
| --- | --- |
| `SampleID` | string, not null |
| `Modality` | string, not null, one of the codes below |
| `BodyPartExamined` | string, may be null. A NIfTI build writes a DICOM Body Part Examined defined term (PS3.16 Annex L) or null |

Modality codes: `CR`, `CT`, `DX`, `FUSION`, `MG`, `MR`, `NM`, `OT`, `PR`, `PT`, `REG`, `RF`, `RTDOSE`, `RTPLAN`, `RTSTRUCT`, `RWV`, `SC`, `SEG`, `SR`, `US`, `XA`.

A DICOM index also requires `SeriesInstanceUID` (unique, not null).

A NIfTI index also requires `filepath` (unique, not null). `ROINames` may be null, except on rows with `Modality` `SEG`, where it must be present and not null. When the index has a `file_type` column, rows with `file_type` `mask` must have `Modality` `SEG`, and no other row may.

A NIfTI build also writes these columns. They are optional in the schema, so collections built before they existed still validate:

| Column | Constraint |
| --- | --- |
| `Category` | one of `human`, `phantom`, `animal`, `synthetic`; the same on every row |
| `Licence` | the source's SPDX id, the same on every row; null when the source states no licence |
| `PatientID` | string, may be null; present only when the config maps a source column to it with evidence |

## source.json

The source payload from the collection config: host, file type, and the record, revision or URL that was indexed. If that payload has no description, the collection description is copied in.

## provenance.json

Written beside the Parquet for a NIfTI build:

- `collection`, `category`, `citation`
- `licence` (`spdx`, `evidence_url`, `checked_on`, `note`)
- `listed_at`, `members_sha256`, `n_members`, `pins` (when the file list was read, its hash, and the pinned source)
- `built_at` (UTC)
- `versions` of `med-imagenet`, `med-imagetools` and `med-image-index` (version, source URL, commit)
- `git.commit` and `git.dirty` for this repository at build time. `dirty` is true when the code, the collection configs, `pixi.toml`, `pixi.lock` or `pyproject.toml` had uncommitted changes. Other files, such as reports, do not count.
