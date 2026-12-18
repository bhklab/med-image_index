# Review: CancerVerse

Listed 2026-12-09T06:11:07.686470+00:00; members_sha256 834b5d6d72dd; 659352 members.

## Source and licence

- repo_id=BodyMaps/CancerVerse, revision=c15802c28cb31b71dee2e680319d522b3bc4cbbf, source=huggingface
- etag="20da1749-65cade35949e7", last_modified=Wed, 30 Sep 2026 07:02:53 GMT, size=551163721, source=http, url=http://www.cs.jhu.edu/~zongwei/dataset/CancerVerse_Label.tar.gz

- Licence: CC-BY-NC-ND-4.0
- Evidence URL: https://huggingface.co/datasets/BodyMaps/CancerVerse
- Checked on: 2026-12-07
- Citation: 10.1007/978-3-032-38470-6_8
- Category: human
- Homepage: https://huggingface.co/datasets/BodyMaps/CancerVerse
- PatientID: from Patient ID (The dataset card reports 24,422 CT scans from 14,599 patients. Patient ID has 14,599 distinct values across the 24,422 scans, with none blank.)

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 24422 |
| SEG | 317460 |

Samples: 24422
Patients: 14599 (0 scans without a PatientID)
Scans: 24422
Masks: 317460
Distinct ROI names: 13

<details>
<summary>ROI names</summary>

- adrenal_gland_lesion
- bladder_lesion
- colon_lesion
- duodenum_lesion
- esophagus_lesion
- gallbladder_lesion
- kidney_lesion
- liver_lesion
- pancreatic_lesion
- prostate_lesion
- spleen_lesion
- stomach_lesion
- uterus_lesion

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 10

Excluded: 317460

- `CancerVerse/CancerVerse/*` (Duplicate listing of CancerVerse_Label.tar.gz. The same mask paths are also listed under CancerVerse_Label/, and only that form is indexed.): 317460

## Linkage

Scans with no mask: 2

```
CancerVerse/CV_00011576/ct.nii.gz
CancerVerse/CV_00018563/ct.nii.gz
```

Masks with no scan: 0

Samples whose mask count differs from the median (median 13, MAD 0): 2

```
CV_00011576: 0
CV_00018563: 0
```

## Metadata join

Index keys matched: 24422
Index keys unmatched: 0

Metadata keys with no index match: 0

Joined columns: CancerVerse ID, Encrypted Accession Number, Patient ID, sex, age, phase, exam_date, scanner, study_description, series_description, protocol_name, icd10_code, report

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 24420 | 24422 |
| SEG | 317460 | 317460 |

Samples: 24420 → 24422

SampleIDs added: 2

```
CV_00011576
CV_00018563
```

SampleIDs removed: 0

Columns added: Category, Licence, PatientID
Columns removed: Patient ID, reference_id, reference_scan, scan_number_x, scan_number_y

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| CancerVerse/CV_00001327/ct.nii.gz | scan | ok 512×512×591 × 0.798828×0.798828×2.5 |
| CancerVerse/CV_00012624/ct.nii.gz | scan | ok 776×512×209 × 0.47502×0.475019×1 |
| CancerVerse/CV_00013782/ct.nii.gz | scan | ok 512×512×252 × 0.810547×0.810547×1 |
| CancerVerse_Label/CancerVerse/CancerVerse/CV_00010443/segmentations/adrenal_gland_lesion.nii.gz | mask | ok 512×512×623 × 0.949219×0.949219×1 |
| CancerVerse_Label/CancerVerse/CancerVerse/CV_00019600/segmentations/gallbladder_lesion.nii.gz | mask | ok 512×512×415 × 0.722656×0.722656×1 |
| CancerVerse_Label/CancerVerse/CancerVerse/CV_00020622/segmentations/pancreatic_lesion.nii.gz | mask | ok 512×512×173 × 0.660156×0.660156×1 |
