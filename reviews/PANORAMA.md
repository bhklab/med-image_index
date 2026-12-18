# Review: PANORAMA

Listed 2026-12-09T06:39:18.662405+00:00; members_sha256 789224f95297; 4485 members.

## Source and licence

- record_id=13715870, source=zenodo
- record_id=13742336, source=zenodo
- record_id=11034011, source=zenodo
- record_id=10999754, source=zenodo
- description=, file_type=nifti, post_download=['unzip'], repo_id=DIAGNijmegen/panorama_labels, source=github

- Licence: CC-BY-NC-4.0
- Evidence URL: https://panorama.grand-challenge.org/datasets-imaging-labels/
- Checked on: 2026-12-08
- Citation: 10.5281/zenodo.10599559
- Category: human
- Homepage: https://panorama.grand-challenge.org/
- PatientID: from PatientID (clinical_information.xlsx names this column PANORAMA_patient_id and a separate column PANORAMA_study_id. The table has 2238 studies and 2224 distinct patient ids; 11 patients have more than one study (for example 100047 has studies 00001 through 00005, with age increasing across later dates). The filename stem matches PANORAMA_study_id, not the patient id.)

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 2238 |
| SEG | 2238 |

Samples: 2238
Patients: 2224 (0 scans without a PatientID)
Scans: 2238
Masks: 2238
Distinct ROI names: 1

<details>
<summary>ROI names</summary>

- PDAC lesion, veins, arteries, pancreas parenchyma, pancreatic duct, common bile duct

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 9

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 0

## Metadata join

Index keys matched: 2238
Index keys unmatched: 0

Metadata keys with no index match: 0

Joined columns: PatientID, anonymized_study_date, patient_age, patient_sex, scanner, label, level

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 2238 | 2238 |
| SEG | 2238 | 2238 |

Samples: 2238 → 2238

SampleIDs added: 0

SampleIDs removed: 0

Columns added: Annotation, Batch, Category, Licence, PatientID, SeriesID, StudyID
Columns removed: PANORAMA_patient_id, PANORAMA_study_id, label_type, reference_scan

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| batch_1/100161_00001_0000.nii.gz | scan | ok 512×512×171 × 0.740234×0.740234×3 |
| batch_3/101566_00001_0000.nii.gz | scan | ok 512×512×334 × 0.800781×0.800781×1.5 |
| batch_4/101710_00001_0000.nii.gz | scan | ok 512×512×153 × 0.668×0.668×1.5 |
| automatic_labels/101328_00001.nii.gz | mask | ok 512×512×524 × 0.720703×0.720703×0.5 |
| manual_labels/101129_00001.nii.gz | mask | ok 512×512×42 × 0.761719×0.761719×5 |
| manual_labels/101584_00001.nii.gz | mask | ok 512×512×91 × 0.951172×0.951172×5 |
