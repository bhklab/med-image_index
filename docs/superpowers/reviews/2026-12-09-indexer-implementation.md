# Indexer improvements and the corrected NIfTI collections

Follow-up to [the blind re-index](2026-12-08-blind-reindex-review.md). The decisions from that review are implemented on `integration/indexer-improvements`. This file is the record of what landed, what each collection now contains, and draft text for project 34. Nothing here has been posted to GitHub, pushed, or published to Hugging Face.

## Where the work is

| Piece | Location | State |
| --- | --- | --- |
| Indexer, skill, configs, reviews | `integration/indexer-improvements` at `4b18b2a`, worktree `med-image_index-eng/integration` | Local. The open checkout `JoshuaSiraj/repo-cleanup` does not contain these commits. |
| Archive listing | `bhklab/med-imagenet` branch `feat/imgnet-indexing` at `051403e`, worktree `med-imagenet-worktrees/imgnet-indexing` | Local. `pixi.toml` still pins `c87be6e` (PR #62). Live runs used that worktree on `PYTHONPATH`. |
| File-list crawler | `med-imagetools` `8ed5707`, PR [#454](https://github.com/bhklab/med-imagetools/pull/454) | Already the pin in `pixi.toml`. |
| Built indexes | `indexed_datasets/<Name>/` in the integration worktree | Local and gitignored. |

Publishing a corrected collection, pushing either branch, and merging this branch into `JoshuaSiraj/repo-cleanup` are separate decisions.

## What changed in the pipeline

The blind runs were blocked by three indexer limits and by `imgnet` dropping tar listings. Those are in place now.

- **One fetched file per member.** `fetch_member` used to return any file with the same basename. MedicalDecathlon fetched `Task01_BrainTumour/dataset.json` and reused it for every task, so every mask was labelled "edema, non-enhancing tumor, enhancing tumour". A `.member-paths.json` manifest stops that reuse (`718eee8`). The rebuild deleted `fetched/` first, so the old unbound file was not bound to the wrong member.
- **Per-task ROI names and body parts.** `labels_file` can point at `{Task}/dataset.json`, and body part can vary by the same placeholder (`9604944`).
- **Duplicate metadata keys.** A `duplicates: drop` policy drops the ambiguous key and names it in the review. AMOS keeps the rest of the clinical table (`ebe87d3`).
- **Mixed Parquet columns.** A column that is an integer in one row and text in another (PanTS `StudyYear`: `2000` and `"2012; 2016"`) is written as text. Numeric columns stay numeric (`d197984`). After that fix, `pixi run test` reported 81 passed and lint was clean.
- **A failed write still leaves a review.** `cli.main` catches a write or spot-check exception and records it. The first PanTS run listed every archive, wrote the crawl, then died inside `csv_to_parquet` with no review.
- **Spot check.** Downloads are isolated per call, files from one tar stay together, and a header SimpleITK refuses is opened with nibabel. The SimpleITK error is kept on the line. TotalsegmentatorMRI was accepted at 5/6 and was not rebuilt, so `s0083/mri.nii.gz` still shows the SimpleITK error in its review.
- **Compare.** `pixi run compare <Name> [--published-name …]` diffs the file set after normalising a doubled leading folder and a leading archive segment.
- **Skill.** The AMOS example is gone. The skill now states the archive-stem rule, keeps unlabelled test scans, maps body part to DICOM `BodyPartExamined` terms (`TOOTH` is absent, so STS-Tooth uses `JAW`), and resolves a licence by the version-specific record or dataset card, with the other statements in `licence.note`.
- **`imgnet` listing.** A broken archive stream raises `ArchiveListingError`. Uncompressed `.tar` is listed from headers. `.tar.gz` resumes with `Range` from the last byte. Listings run in parallel and are cached under `~/.cache/imgnet/archive-listings`. Split zips (`.z01` and `.zip.001`) are listed. These commits are on `feat/imgnet-indexing` and are what the Atlas and PanTS listings used.

`CompositeDownloader.download` still logs the entire member list before "ids accepted". That line made the captured PanTS log unreadable. Reruns wrote stdout and stderr to a file.

## Collections

Counts below are the reviews on this branch. "Same files" means the compare found no path that exists on only one side, after the path normalisation above.

| Collection | Rows | Samples | Licence | Body part | Against the published index |
| --- | --- | --- | --- | --- | --- |
| COVID-19 CT Lung | 20 CT, 60 SEG | 20 | CC-BY-4.0 | LUNG | Same 80 files. |
| Prostate158 | 417 MR, 371 SEG | 417 | none, with the search recorded | PROSTATE | 56 `empty.nii.gz` placeholders left out (473 samples to 417). ROI names are anatomy and tumor. |
| HNTSMRG 2024 | 300 MR, 300 SEG | 300 | CC-BY-NC-4.0 | HEADNECK | 300 registered copies left out (450 samples to 300). |
| AMOS | 500 CT, 100 MR, 360 SEG | 600 | CC-BY-4.0 | ABDOMEN | Same 960 files. Clinical table joined. |
| KiTS 2023 | 489 CT, 489 SEG | 489 | CC-BY-NC-SA-4.0 | KIDNEY | Same 978 files. Clinical table joined (43 columns). |
| MSWAL | 484 CT, 484 SEG | 484 | CC-BY-NC-4.0 | ABDOMEN | Same 968 files. Licence is in `dataset.json`. |
| LLD-MMRI | 3,984 MR, 3,984 SEG | 3,984 | CC-BY-NC-4.0 | LIVER | Same 7,968 files. PatientID maps 498 patients. ROI name is "liver lesion". |
| PANORAMA | 2,238 CT, 2,238 SEG | 2,238 | CC-BY-NC-4.0 | ABDOMEN | Same 4,476 files, with single-folder paths. PatientID maps 2,224 patients. |
| TotalsegmentatorMRI | 1,296 MR, 64,800 SEG | 1,296 | CC-BY-4.0 | null | v3.0.0 (Zenodo 22688334), a superset of the published v2. Spot check 5/6. |
| MedicalDecathlon | 1,410 CT, 1,218 MR, 1,741 SEG | 2,628 | CC-BY-SA-4.0 | per task | Same 4,369 files as `MedicalDecathalon`. Masks are SEG. 887 unlabelled test scans kept. |
| STS-Tooth | 371 CT, 32 SEG | 371 | CC-BY-4.0 | JAW | Same 403 files. Sample ids no longer include the label state. |
| CancerVerse | 24,422 CT, 317,460 SEG | 24,422 | CC-BY-NC-ND-4.0 | CHESTABDPELVIS | Two scans have no mask. Spot check 6/6. |
| Abdomen Atlas 3 | 9,262 CT, 398,449 SEG | 9,262 | CC-BY-NC-SA-4.0 | ABDOMEN | Same 407,711 files. Sample ids are the BDMAP ids. |
| PanTSMini | 9,901 CT, 277,227 SEG | 9,901 | CC-BY-NC-SA-4.0 | ABDOMEN | Same scans. 9,901 `combined_labels` volumes left out. |

Notes that a table cannot carry:

- **COVID-19 CT Lung.** Zenodo record 3757476 states CC-BY-4.0. The note quotes the authors' CC BY-NC-SA 2.0 statement on the upstream volumes.
- **AMOS.** Zenodo v2 (7262581) is CC-BY-4.0. The note quotes `dataset.json` (CC-BY-SA 4.0) and the paper (CC BY-NC-SA). The clinical join matched 598 ids. Key 500 is a duplicate (two scanners) and was dropped, so `Ts_500` has no clinical row. Key 600 has no row in the table. Unlabelled test scans: 240.
- **MSWAL.** The dataset card states no licence. `dataset.json` at the pinned revision states CC-BY-NC-4.0, and that is what the config records.
- **LLD-MMRI.** The README licence is CC BY-NC 4.0. The note quotes the data-use agreement (noncommercial research, no redistribution beyond one site). Whether to publish this collection is still open. The published sample id was the patient (498); the new sample id is the lesion scan (3,984).
- **PANORAMA.** Batches 3 and 4 in the published index use `batch_N/batch_N/…`. Current `imgnet` drops a leading folder named after the archive, so those published paths do not download. The blind single-folder paths do. This is the only published collection with that doubled form (1,115 of 4,476 files).
- **MedicalDecathlon.** The published folder is `MedicalDecathalon` (project 34, card #15), so the generated review says there is no published collection of this name. `pixi run compare MedicalDecathlon --published-name MedicalDecathalon` matches all 4,369 paths and the ten ROI-name strings. The 1,741 modality disagreements are the masks: local `SEG`, published CT or MR. Body part is eight DICOM terms (BRAIN, HEART, LIVER, PROSTATE, LUNG, PANCREAS, SPLEEN, COLON) where the published index stored task-folder names. S3 objects are pinned with `versionId` (last-modified 14 Aug 2020). Spot check 6/6, including the 4D brain volume.
- **STS-Tooth.** Zenodo 10597292 is a 15-part split zip (`SD-Tooth.zip.001`–`.015`). The mask pattern does not share `LabelState` with the scan, so a published id `Integrity_Labeled_Integrity_L_001` is now `Integrity_Integrity_L_001`. 339 unlabelled scans are kept. Spot check 6/6.
- **CancerVerse.** The label tar had to be listed three times; the first two attempts died with `ClientPayloadError`. `CV_00011576` and `CV_00018563` have no mask in the archive.
- **Abdomen Atlas 3.** Hugging Face `AbdomenAtlas/AbdomenAtlas3.0Mini` at `f94cd3f4`. The earlier run was killed and had dropped one image tar; this listing completed and the file set matches. Sample ids are `BDMAP_00000001` rather than the published id that embedded the archive-range folder. The clinical table joins all 9,262 scans. 183 scans have 44 masks against a median of 43, the same spread as the published index. Spot check 6/6. `validate` accepted 407,711 rows.
- **PanTSMini.** Images are Hugging Face `BodyMaps/PanTSMini` at `3b1cd611`. The label tar is still `http://www.cs.jhu.edu/~zongwei/dataset/PanTSMini_Label.tar.gz` (15.5 GB, ETag `39f906de5-6469033c15f5e`, last-modified 22 Dec 2025). No Hugging Face or Zenodo copy of that tar turned up, which is card #8. The note quotes the paper's CC BY-NC-SA and records that the GitHub LICENSE (CC BY-NC-ND 4.0) covers the repository. `PanTS ID` is one id per scan (9,901), so PatientID is unmapped. The published index counts `combined_labels.nii.gz` as a 29th ROI (287,128 SEG rows). This index keeps the 28 per-structure masks (277,227). `PanTS_00003188` has 27 of those 28; the tar itself has 277,227 segmentation files, so the gap is in the archive. Spot check 6/6. `validate` accepted 287,128 rows. The first run failed only at the Parquet write, after the listing had finished; the rerun used the cache.

## Draft text for project 34

This text is for the board. It has not been posted.

**MSWAL card** (the card that says the dataset has no licence). Replace that with: the pinned `dataset.json` states CC-BY-NC-4.0 (`zhaodongwu/MSWAL` at `62c286b0`). The dataset card itself does not. The local index uses CC-BY-NC-4.0, evidence URL pointing at that `dataset.json`.

**LLD-MMRI.** The README states CC BY-NC 4.0 and a data-use agreement: noncommercial research only, no selling or redistribution beyond internal use at one site, and the authors may revoke access. That wording is in `licence.note`. Publishing the collection is still undecided.

**Card #8 (PanTS label host).** No formal copy of `PanTSMini_Label.tar.gz` was found on Hugging Face or Zenodo. The local index still uses `http://www.cs.jhu.edu/~zongwei/dataset/PanTSMini_Label.tar.gz`, pinned by ETag `39f906de5-6469033c15f5e` and last-modified 22 Dec 2025. The image repo is pinned at `3b1cd611`.

**Card #15 (MedicalDecathalon).** The local config and folder are `MedicalDecathlon`. The published folder is still the misspelling. Paths and ROI-name strings match. Masks in the local index are SEG. A release would rename the published folder.

**Crawler card.** The crawler this repo pins is med-imagetools PR #454, commit `8ed5707` (`feat(nifti): crawl from a list of relative paths`). PR #438 (`feat: add niftiindex command`) is a different open change.

**New cards for bugs in the published index.** Each one is fixed in the local re-index. Publishing is a separate decision.

1. ROI names are modality codes (`MR`/`SEG` or `CT`/`SEG`) on Prostate158, LLD-MMRI and PANORAMA. The local indexes use structure names.
2. MedicalDecathlon masks are filed under CT and MR. `validate` rejects that. The local index files them under SEG.
3. Prostate158 indexes 56 `empty.nii.gz` placeholders as MR scans. The local index leaves them out (473 samples to 417).
4. The published index records no licence. Every local NIfTI config has an SPDX id or an explicit null with the search recorded.
5. TotalsegmentatorMRI body part is "Full Body". The collection includes knee and head scans, so the local body part is null.
6. PANORAMA batches 3 and 4 (1,115 files) use `batch_N/batch_N/…`. Those paths do not download with current `imgnet`. The local index uses `batch_N/…`.
