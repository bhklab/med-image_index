# Review: Prostate158

Listed 2026-12-08T16:45:11.235931+00:00; members_sha256 5fabccc3ee6e; 847 members.

## Source and licence

- record_id=6481141, source=zenodo

- Licence: none (The Zenodo record API for 6481141 has no metadata.license field. DataCite lists only the access right "Restricted Access" (info:eu-repo/semantics/restrictedAccess), not a data licence. The Data in Brief article (10.1016/j.dib.2022.108739) is CC-BY-4.0 and states that sharing the images is prohibited and each user must request access; that is the article licence and an access rule, not an SPDX licence for the NIfTI files. The kbressem/prostate158 code repository is MIT and does not licence the images.)
- Evidence URL: https://zenodo.org/api/records/6481141
- Checked on: 2026-12-08
- Citation: 10.5281/zenodo.6481141
- Category: human
- Homepage: https://github.com/kbressem/prostate158
- PatientID: from CaseID (The Data in Brief cohort table reports 139 training patients, and the methods kept a single MRI per patient. train.csv and valid.csv together list 139 distinct ID values, one row per case folder, with no shared IDs.)

## Counts

| Modality | Rows |
| --- | ---: |
| MR | 417 |
| SEG | 371 |

Samples: 417
Patients: 139 (0 scans without a PatientID)
Scans: 417
Masks: 371
Distinct ROI names: 2

<details>
<summary>ROI names</summary>

- anatomy
- tumor

</details>

## Matching

Unmatched NIfTI members: 0

Non-NIfTI members ignored: 3

Excluded: 56

- `prostate158_train/train/*/empty.nii.gz` (All-background stand-in named in train.csv and valid.csv as adc_tumor_reader1 when the study has no PI-RADS 4–5 lesion. It is not a scan and not a segmentation of a structure.): 56

## Linkage

Scans with no mask: 195

```
prostate158_train/train/020/dwi.nii.gz
prostate158_train/train/021/dwi.nii.gz
prostate158_train/train/022/adc.nii.gz
prostate158_train/train/022/dwi.nii.gz
prostate158_train/train/023/adc.nii.gz
prostate158_train/train/023/dwi.nii.gz
prostate158_train/train/024/adc.nii.gz
prostate158_train/train/024/dwi.nii.gz
prostate158_train/train/025/dwi.nii.gz
prostate158_train/train/026/adc.nii.gz
```

showing 10 of 195

Masks with no scan: 0

Samples outside median ± 3·MAD (median 1, MAD 1): 0

## Compared with the published collection

No published collection named Prostate158.

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| prostate158_train/train/085/t2.nii.gz | scan | ok 270×270×24 × 0.401786×0.401786×3 |
| prostate158_train/train/091/t2.nii.gz | scan | ok 270×270×26 × 0.401786×0.401786×3 |
| prostate158_train/train/149/dwi.nii.gz | scan | ok 442×442×35 × 0.271739×0.271739×3 |
| prostate158_train/train/028/t2_anatomy_reader1.nii.gz | mask | ok 270×270×26 × 0.401786×0.401786×3 |
| prostate158_train/train/070/t2_anatomy_reader1.nii.gz | mask | ok 270×270×24 × 0.401786×0.401786×3 |
| prostate158_train/train/114/adc_tumor_reader2.nii.gz | mask | ok 270×270×24 × 0.401786×0.401786×3 |
