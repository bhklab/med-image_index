# Review: LLD-MMRI

Listed 2026-12-09T05:31:58.079499+00:00; members_sha256 effe31a063de; 7971 members.

## Source and licence

- repo_id=wanglab/LLD-MMRI-MedSAM2, revision=b7e8da56b267587689d8440e8298205f3fc4914e, source=huggingface

- Licence: CC-BY-NC-4.0
- Evidence URL: https://github.com/LMMMEng/LLD-MMRI-Dataset
- Checked on: 2026-12-08
- Citation: 10.1016/j.neunet.2025.107228
- Category: human
- Homepage: https://huggingface.co/datasets/wanglab/LLD-MMRI-MedSAM2
- PatientID: from PatientID (The dataset card reports 498 unique patients. The filename prefix before the category code is the Annotation_info key in LLD_MMRI_Annotation.json (MR plus an id, with a hyphen for 16 ids such as MR-398189). That prefix has 498 distinct values, and each value is shared by the eight phase scans of one patient rather than identifying a single scan.)

## Counts

| Modality | Rows |
| --- | ---: |
| MR | 3984 |
| SEG | 3984 |

Samples: 3984
Patients: 498 (0 scans without a PatientID)
Scans: 3984
Masks: 3984
Distinct ROI names: 1

<details>
<summary>ROI names</summary>

- liver lesion

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 3

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 0

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| MR | 3984 | 3984 |
| SEG | 3984 | 3984 |

Samples: 498 → 3984

SampleIDs added: 3984

```
MR-391135_1_C+A
MR-391135_1_C+Delay
MR-391135_1_C+V
MR-391135_1_C-pre
MR-391135_1_DWI
MR-391135_1_InPhase
MR-391135_1_OutPhase
MR-391135_1_T2WI
MR-398189_1_C+A
MR-398189_1_C+Delay
```

showing 10 of 3984

SampleIDs removed: 498

```
MR-391135
MR-398189
MR-398374
MR-400851
MR-401097
MR-410252
MR-411388
MR-445345
MR-451771
MR-452274
```

showing 10 of 498

Columns added: Category, LesionCategory, Licence, PatientID, Sequence
Columns removed: ImageID, Phase, class, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, origin, reference_scan, spacing

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| images/MR176861_0_C+Delay_0000.nii.gz | scan | ok 448×448×70 × 0.78125×0.78125×3.00001 |
| images/MR27649_6_C+A_0000.nii.gz | scan | ok 448×448×70 × 0.78125×0.78125×3 |
| images/MR55599_6_C+V_0000.nii.gz | scan | ok 448×448×70 × 0.78125×0.78125×3 |
| labels/MR104842_1_InPhase.nii.gz | mask | ok 512×512×20 × 0.703125×0.703125×10 |
| labels/MR180189_0_C+V.nii.gz | mask | ok 448×448×70 × 0.78125×0.78125×3 |
| labels/MR69964_6_OutPhase.nii.gz | mask | ok 512×512×20 × 0.683594×0.683594×9 |
