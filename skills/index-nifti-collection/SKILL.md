---
name: index-nifti-collection
description: Add or rebuild a NIfTI collection in the Med-ImageNet index from the source's remote file listing, without downloading the images. Use when asked to index, add, re-index or update a NIfTI dataset (Zenodo, Hugging Face, HTTP, Dropbox, S3, GitHub) in med-image_index.
---

# Index a NIfTI collection

You write one config file, `collections/<Name>/collection.yaml`, and run the indexer until its review report is clean. The indexer lists the source's files remotely (zip tables of contents are read with HTTP range requests, Hugging Face repos through the API), matches paths to your patterns, and writes the index. Images are never downloaded. Only small files you name (a metadata CSV, a `dataset.json`) and six spot-check files are fetched.

A person reviews every result. You never publish.

The workflow below is drawn in [docs/workflows.md](../../docs/workflows.md). If you change the steps here, update that diagram too.

## Hard rules

- **Never push, upload or open a PR on the Hugging Face index** (`bhklab2026/med-image-index`). The built index stays local in `indexed_datasets/` (git-ignored).
- **Never guess a licence or a version.** Read them from the source (record page, dataset card, LICENSE file, paper, and data files such as `dataset.json`). If you can't find a licence, set `spdx: null` with a `note` saying where you looked, and say so in your final message. If the source has versions, pin the one you index.
- **Don't edit indexer code** (`src/imgindex/`) to make a collection pass. If the indexer can't express what the dataset needs, stop and report what's missing.
- **Don't hand-edit outputs** (`indexed_datasets/`, `reviews/`, `build/`). Change the config and re-run.
- Don't download whole archives or image folders.

## Setup

```bash
pixi install
pixi run test          # should pass before you start
```

## Workflow

### 1. Identify the source

From the dataset's landing page or DOI, record:

- where the files are and which source type fits (below), at a fixed version: a version-specific Zenodo record ID, a Hugging Face commit SHA, or a URL;
- the licence (SPDX id, the URL where you read it, today's date);
- the citation DOI and homepage;
- the modality of the scans, the body part as the source states it, and how masks and labels are laid out;
- the category: `human`, `phantom`, `animal` or `synthetic`.

Pinning:

- Zenodo: every version has its own record ID. Use the record of the version you index, not the concept DOI. Check whether a newer version exists: `https://zenodo.org/api/records/<id>/versions/latest`. `https://zenodo.org/api/records/<id>` shows `metadata.version`, `metadata.license` and the files.
- Hugging Face commit SHA:

```bash
pixi run python -c "from huggingface_hub import HfApi; print(HfApi().dataset_info('<org>/<repo>').sha)"
```

- A single GitHub file: pin it as an `http` source, `https://raw.githubusercontent.com/<org>/<repo>/<commit>/<path>`.
- An S3 object: pin it with `?versionId=` on the URL.

### 2. Write a first config and list the files

Create `collections/<Name>/collection.yaml` with the source, licence and your best guess at the patterns (reference below). `<Name>` is the collection name in the index; when re-indexing an existing collection, reuse its exact name.

Before the first listing, check archive sizes. List the smallest archive first so you learn the layout before spending time on the large ones. Tar archives are streamed in full to list them, so a large tar is slow and a dropped connection loses the listing. After one failed retry, stop and report what failed. Don't keep retrying.

```bash
pixi run index-nifti <Name> --no-spotcheck
```

The first run lists the source and caches the listing in `build/<Name>/members.txt`, one file ID per line. It may fail at the build step; that's expected. Read the listing:

```bash
wc -l build/<Name>/members.txt
head -50 build/<Name>/members.txt
grep -v '\.nii' build/<Name>/members.txt | head      # metadata files
sed -E 's/[0-9]+/N/g' build/<Name>/members.txt | sort | uniq -c | sort -rn | head -30   # path shapes
```

Later runs reuse the cached listing. Pass `--relist` only if the source changed.

### 3. Write the patterns and mappings

Fill in `patterns`, `modality`, `body_part`, `roi_names`, and `metadata` if the source ships a per-case table. Patterns must match the **whole** file ID, as it appears in `members.txt`.

Set `patient_id` only when a column really identifies a patient. Many sources ship a per-scan or per-study ID instead. Good evidence is the source documentation calling it a patient ID, or its distinct-value count matching the patient count the source reports. If you can't show either, leave `patient_id` out and say so in your final message. The report's `Patients:` line lets the reviewer check your evidence.

`category` and the licence are written to every row as the `Category` and `Licence` columns, so don't keep source columns with those names (rename them).

Any archive (zip or tar, on any host) is listed twice: once with the archive stem as the first folder, and once without it. `imgnet` also drops a first folder inside the archive when that folder has the archive's own name. Write patterns for the form **with** the archive stem, and check them against the real listing, so each file matches once.

`body_part` is a DICOM Body Part Examined defined term (PS3.16 CID 4031 and the correspondence table in PS3.16 Annex L, formerly PS3.3 Annex L): for example `ABDOMEN`, `KIDNEY`, `LIVER`, `PROSTATE`, `HEADNECK`, `LUNG`, `CHESTABDPELVIS`, `JAW`, `BRAIN`, `WHOLEBODY`. Keep the source's own wording in the review notes and in your final message. For a collection that spans several regions, set `body_part: null` today (see docs/nifti-collections.md).

### 4. Run and read the report

```bash
pixi run index-nifti <Name> --no-spotcheck
```

Open `reviews/<Name>.md` and work through it:

- **Unmatched NIfTI files:** every one is either fixed by a pattern or excluded with an `exclude` rule and a reason. Don't leave unexplained unmatched files.
- **Scans without masks and masks without scans:** explain them or fix the patterns. Unlabelled test scans stay in the index as scans without masks; say so in your final message.
- **Unusual mask counts:** check a few by hand in `members.txt`.
- **Metadata join:** unmatched keys usually mean `join.extract` or the key column is wrong.
- **Compared with the published collection** (when re-indexing): explain every difference in rows or samples.

Repeat until it's clean, then run once more with the spot check, which downloads three scans and three masks and reads their headers:

```bash
pixi run index-nifti <Name>
```

All six must be `ok`. If a file fails only because SimpleITK rejects a slightly non-orthonormal header, and the file is otherwise valid, say so in your final message and move on.

### 5. Hand over for review

Commit `collections/<Name>/collection.yaml` and `reviews/<Name>.md` on a branch. Open a GitHub PR on `bhklab/med-image_index` only when you were asked to. Don't commit `indexed_datasets/` or `build/`. In the report (and the PR description, when you open one), give:

- the source, its pinned version and the licence (with the evidence URL);
- rows by modality, samples, unmatched and excluded counts;
- anything you couldn't resolve, and every judgement call (exclusions, modality rules, body part, with the source's own wording for the body part).

## Judgement calls

- **Derived copies** (registered, interpolated, resampled) are excluded, with a reason.
- **Placeholder or empty files** are excluded, with a reason.
- **Unlabelled test scans** are kept as scans without masks.
- **Licence conflicts:** the version-specific record, or the dataset card, wins. Quote the other statements in `licence.note`. Set `spdx: null` only when nothing settles which statement wins.
- **Licences inside data files** (`dataset.json` and similar) count. Read them.
- **A data-use agreement:** quote its terms in `licence.note`.
- **ROI names** are anatomical structures. Never use modality codes (`CT`, `MR`, `SEG`) as ROI names.
- **A 4D file** is one row.

## Config reference

The names, record and paths below are fictional. Check every real collection against its listing.

```yaml
name: NORDLIVER                # collection name in the index
category: human                # human | phantom | animal | synthetic
citation: 10.5281/zenodo.8841203
homepage: https://example.org/nordliver
description: >-                # one paragraph from the source; goes into source.json
  ...
source:                        # an imgnet source payload; file_type is always nifti
  source: zenodo
  file_type: nifti
  record_id: "8841203"         # version-specific record
licence:
  spdx: CC-BY-4.0              # or null, with a note
  evidence_url: https://zenodo.org/records/8841203
  checked_on: 2026-12-07
  note: null
patterns:                      # {Placeholder} = one path segment; {Placeholder:d} = digits
                               # {_} = one segment (or part of one) that is not a column
  scan: nordliver_v1/images/case_{CaseID:d}.nii.gz
  mask: nordliver_v1/labels/case_{CaseID:d}.nii.gz   # or omit if no masks
modality:                      # scans only; masks are always SEG
  constant: MR
body_part: LIVER               # a DICOM Body Part Examined term; null if multi-region or unstated
roi_names:                     # structures in each mask, never a modality code
  labels_file: nordliver_v1/dataset.json
  key: labels
  exclude: [background]
metadata:                      # optional per-case table from the source
  file: nordliver_v1/cases.csv
  format: csv                  # csv | tsv | xlsx | json
  sep: null
  join:
    index_col: CaseID          # a placeholder from the patterns
    metadata_col: case_id
    extract: null              # regex with one group applied to metadata_col, e.g. '(\d+)'
  keep: [sex, age_years]
  rename: {sex: PatientSex, age_years: PatientAge}
  duplicates: error            # error (default) | drop
  records: null                # json only: dotted path to the list of records
patient_id:                    # optional; omit unless the evidence holds
  column: Patient ID           # a placeholder or kept metadata column (after rename)
  evidence: >-                 # why it identifies a patient, not a scan or study
    The dataset card reports 240 patients; the column has 240 distinct values.
exclude:
  - glob: nordliver_v1/images_registered/*
    reason: Resampled copies of the original scans.
```

Other forms:

- `modality: {constant: CT}` or `modality: {placeholder: Sequence, values: {"t2.*": MR, "ct": CT}}` (regex, first full match wins).
- `body_part` is a DICOM Body Part Examined defined term (PS3.16 Annex L; the CID 4031 code meanings in the short form used for the tag), `null`, or a regex map. First full match wins. An unmatched value is an error that lists the map. `column` is a metadata column after `rename`.

```yaml
body_part:
  placeholder: Task
  values:
    "Task01.*": BRAIN
    "Task03.*": LIVER
# or
body_part:
  column: Organ
  values:
    "liver": LIVER
```
- `roi_names: {placeholder: ROIName}` when each mask file is one structure (e.g. `.../segmentations/{ROIName}.nii.gz`), or `roi_names: {constant: "liver, liver tumour"}`.
- `roi_names.labels_file` may contain `{Placeholder}` tokens, resolved per mask from that mask's placeholder values. Each distinct file is fetched once. The `labels` object may be id->name (`{"0": "background", "1": "liver"}`, Medical Decathlon) or name->id (`{"background": 0, "liver": 1}`, MSWAL). Names are written in id order. `exclude` drops names before joining.

```yaml
roi_names:
  labels_file: "{Task}/dataset.json"
  key: labels
  exclude: [background]
```
- Sources: `{source: huggingface, repo_id: org/name, revision: <40-hex SHA>}` (required), `{source: http, url: ...}`, `{source: dropbox, url: ...}`, `{source: s3, ...}`, `{source: github, repo_id: ...}`, or `{source: composite, sources: [...]}` for data split across hosts (e.g. images on Hugging Face, labels as a tarball).
- `metadata.duplicates: drop` removes every metadata row whose join key is duplicated, joins the rest, and the review lists those keys and how many scans lost metadata. `error` (the default) fails the build, which is what a duplicated key did before.
- `metadata.rename` targets are DICOM keywords where one fits (`PatientAge`, `ManufacturerModelName`) and your own names otherwise (`LiverVolumeCm3`). A target that is almost a keyword (`KVp`, `ManufacturerModel`) is an error that names the keyword.
- `metadata.records` (JSON only) is a dotted path to the list of records. Nested objects are flattened to dotted column names, so `keep` and `rename` can name them (`patient.age`).
- `metadata` may be a list of tables. They are joined in order.

```yaml
metadata:
  - file: cases.json
    format: json
    records: dataset.cases
    join:
      index_col: ImageID
      metadata_col: id
    keep: [patient.age]
  - file: sites.csv
    format: csv
    duplicates: drop
    join:
      index_col: ImageID
      metadata_col: scan
    keep: [site]
```

- `{_}` matches one path segment, or part of one, the same way `{Name}` does. It may be repeated. It is not a column and it is not part of `SampleID`, so a directory or archive stem that is only there to make the path match does not need a helper placeholder.

```yaml
patterns:
  scan: "{_}/images/{ImageID}.nii.gz"
  mask: "{_}/labels/{ImageID}.nii.gz"
```

- `SampleID` comes from the placeholders shared by the scan and mask patterns, so name them identically in both. A file that matches both patterns is indexed as a mask, and the review lists those files.

Modalities must be one of `imgindex.model.SUPPORTED_MODALITIES` (CT, MR, PT, US, CR, DX, MG, NM, ...).

## Outputs

| Path | What | Committed |
| --- | --- | --- |
| `collections/<Name>/collection.yaml` | the config | yes |
| `reviews/<Name>.md` | the review report | yes |
| `indexed_datasets/<Name>/` | `source.json`, `parquet/Modality=*/part-0.parquet`, `provenance.json` | no (reviewed locally) |
| `build/<Name>/` | listing cache, crawl output, fetched metadata, spot-check files | no |
