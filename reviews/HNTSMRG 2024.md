# Review: HNTSMRG 2024

Listed 2026-12-08T16:43:07.648766+00:00; members_sha256 074b2923767c; 903 members.

## Source and licence

- record_id=11199559, source=zenodo

- Licence: CC-BY-NC-4.0
- Evidence URL: https://zenodo.org/records/11199559
- Checked on: 2026-12-08
- Citation: 10.5281/zenodo.11199559
- Category: human
- Homepage: https://hntsmrg24.grand-challenge.org/
- PatientID: from PatientID (The Zenodo record says 150 unique patients are included and that anonymized patient numeric identifiers are used. The patient folder is documented as that identifier (example "2"), and the same number is the ID in ID_timepoint_image/mask.nii.gz. The folder id has 150 distinct values, one per patient, each with a pre-RT and a mid-RT scan.)

## Counts

| Modality | Rows |
| --- | ---: |
| MR | 300 |
| SEG | 300 |

Samples: 300
Patients: 150 (0 scans without a PatientID)
Scans: 300
Masks: 300
Distinct ROI names: 1

<details>
<summary>ROI names</summary>

- GTVp, GTVn

</details>

## Matching

Unmatched NIfTI members: 0

Non-NIfTI members ignored: 3

Excluded: 300

- `HNTSMRG24_train/*/midRT/*_registered.nii.gz` (Registered copies of the pre-RT T2 volume and its mask, warped into mid-RT space as a convenience input for challenge Task 2. The record describes two scans per patient (pre-RT and mid-RT). These files are that same pre-RT acquisition on a new grid, so only the original pre-RT and mid-RT files are indexed.): 300

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 0

## Compared with the published collection

No published collection named HNTSMRG 2024.

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| HNTSMRG24_train/111/midRT/111_midRT_T2.nii.gz | scan | ok 512×512×74 × 0.5×0.5×2 |
| HNTSMRG24_train/33/preRT/33_preRT_T2.nii.gz | scan | ok 512×512×72 × 0.5×0.5×2 |
| HNTSMRG24_train/45/preRT/45_preRT_T2.nii.gz | scan | ok 512×512×67 × 0.5×0.5×2 |
| HNTSMRG24_train/179/midRT/179_midRT_mask.nii.gz | mask | ok 512×512×72 × 0.5×0.5×2 |
| HNTSMRG24_train/64/midRT/64_midRT_mask.nii.gz | mask | ok 768×768×124 × 0.677083×0.677083×1.1 |
| HNTSMRG24_train/74/preRT/74_preRT_mask.nii.gz | mask | ok 512×512×74 × 0.5×0.5×2 |
