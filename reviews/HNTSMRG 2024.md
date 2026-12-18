# Review: HNTSMRG 2024

Listed 2026-12-09T05:31:03.242733+00:00; members_sha256 074b2923767c; 903 members.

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

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 3

Excluded: 300

- `HNTSMRG24_train/*/midRT/*_registered.nii.gz` (Registered copies of the pre-RT T2 volume and its mask, warped into mid-RT space as a convenience input for challenge Task 2. The record describes two scans per patient (pre-RT and mid-RT). These files are that same pre-RT acquisition on a new grid, so only the original pre-RT and mid-RT files are indexed.): 300

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 0

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| MR | 450 | 300 |
| SEG | 450 | 300 |

Samples: 450 → 300

SampleIDs added: 300

```
101_midRT
101_preRT
103_midRT
103_preRT
104_midRT
104_preRT
105_midRT
105_preRT
107_midRT
107_preRT
```

showing 10 of 300

SampleIDs removed: 450

```
101_midRT_101_midRT
101_midRT_101_preRT_registered
101_preRT_101_preRT
103_midRT_103_midRT
103_midRT_103_preRT_registered
103_preRT_103_preRT
104_midRT_104_midRT
104_midRT_104_preRT_registered
104_preRT_104_preRT
105_midRT_105_midRT
```

showing 10 of 450

Columns added: Category, Licence, MaskStem, PatientID, ScanStem, Timepoint
Columns removed: class, direction, dtype_numpy, dtype_str, hash, is_registered, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, mask.elongation, mask.equivalent_ellipsoid_diameters, mask.equivalent_spherical_perimeter, mask.equivalent_spherical_radius, mask.feret_diameter, mask.flatness, mask.roundness, mask.volume_count, max, mean, min, name, ndim, nvoxels, origin, patient_number, reference_scan, scan_time, size, spacing, std, sum, variance

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| HNTSMRG24_train/111/midRT/111_midRT_T2.nii.gz | scan | ok 512×512×74 × 0.5×0.5×2 |
| HNTSMRG24_train/33/preRT/33_preRT_T2.nii.gz | scan | ok 512×512×72 × 0.5×0.5×2 |
| HNTSMRG24_train/45/preRT/45_preRT_T2.nii.gz | scan | ok 512×512×67 × 0.5×0.5×2 |
| HNTSMRG24_train/179/midRT/179_midRT_mask.nii.gz | mask | ok 512×512×72 × 0.5×0.5×2 |
| HNTSMRG24_train/64/midRT/64_midRT_mask.nii.gz | mask | ok 768×768×124 × 0.677083×0.677083×1.1 |
| HNTSMRG24_train/74/preRT/74_preRT_mask.nii.gz | mask | ok 512×512×74 × 0.5×0.5×2 |
