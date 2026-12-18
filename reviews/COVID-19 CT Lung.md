# Review: COVID-19 CT Lung

Listed 2026-12-09T05:26:06.074953+00:00; members_sha256 b25ef3c7de3e; 85 members.

## Source and licence

- record_id=3757476, source=zenodo

- Licence: CC-BY-4.0
- Evidence URL: https://zenodo.org/records/3757476
- Checked on: 2026-12-09
- Citation: 10.5281/zenodo.3757476
- Category: human
- Homepage: https://zenodo.org/records/3757476
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 20 |
| SEG | 60 |

Samples: 20
Scans: 20
Masks: 60
Distinct ROI names: 3

<details>
<summary>ROI names</summary>

- Infection
- Lung
- Lung_and_Infection

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 5

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 3, MAD 0): 0

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 20 | 20 |
| SEG | 60 | 60 |

Samples: 20 → 20

SampleIDs added: 0

SampleIDs removed: 0

Columns added: Category, Licence
Columns removed: ImageID, class, direction, dtype_numpy, dtype_str, hash, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, mask.elongation, mask.equivalent_ellipsoid_diameters, mask.equivalent_spherical_perimeter, mask.equivalent_spherical_radius, mask.feret_diameter, mask.flatness, mask.roundness, mask.volume_count, max, mean, min, ndim, nvoxels, origin, reference_scan, size, spacing, std, sum, variance

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| COVID-19-CT-Seg_20cases/coronacases_002.nii.gz | scan | ok 512×512×200 × 0.683594×0.683594×1.5 |
| COVID-19-CT-Seg_20cases/radiopaedia_14_85914_0.nii.gz | scan | ok 630×401×110 × 0.683594×0.683594×2 |
| COVID-19-CT-Seg_20cases/radiopaedia_27_86410_0.nii.gz | scan | ok 630×630×66 × 0.683594×0.683594×6 |
| Infection_Mask/radiopaedia_36_86526_0.nii.gz | mask | ok 630×630×45 × 0.683594×0.683594×6 |
| Lung_Mask/radiopaedia_10_85902_3.nii.gz | mask | ok 630×630×418 × 0.683594×0.683594×1 |
| Lung_Mask/radiopaedia_14_85914_0.nii.gz | mask | ok 630×401×110 × 0.683594×0.683594×2 |
