# Review: MSWAL

Listed 2026-12-09T05:30:45.778586+00:00; members_sha256 66a3494c24b4; 970 members.

## Source and licence

- repo_id=zhaodongwu/MSWAL, revision=62c286b05194bfad259de063878355766a6bed9d, source=huggingface

- Licence: CC-BY-NC-4.0
- Evidence URL: https://huggingface.co/datasets/zhaodongwu/MSWAL/blob/62c286b05194bfad259de063878355766a6bed9d/dataset.json
- Checked on: 2026-12-08
- Citation: 10.1007/978-3-032-04937-7_36
- Category: human
- Homepage: https://huggingface.co/datasets/zhaodongwu/MSWAL
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 484 |
| SEG | 484 |

Samples: 484
Scans: 484
Masks: 484
Distinct ROI names: 1

<details>
<summary>ROI names</summary>

- gallstone, kidney stone, liver tumor, kidney tumor, pancreatic cancer, liver cyst, kidney cyst

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 2

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 0

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 484 | 484 |
| SEG | 484 | 484 |

Samples: 484 → 484

SampleIDs added: 484

```
1
101
102
103
104
105
106
108
109
11
```

showing 10 of 484

SampleIDs removed: 484

```
Tr_1
Tr_101
Tr_102
Tr_103
Tr_104
Tr_105
Tr_106
Tr_108
Tr_109
Tr_11
```

showing 10 of 484

Columns added: Category, Licence
Columns removed: Split, class, direction, dtype_numpy, dtype_str, hash, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, mask.elongation, mask.equivalent_ellipsoid_diameters, mask.equivalent_spherical_perimeter, mask.equivalent_spherical_radius, mask.feret_diameter, mask.flatness, mask.roundness, mask.volume_count, max, mean, min, ndim, nvoxels, origin, reference_scan, size, spacing, std, sum, variance

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| imagesTr/MSWAL_0279_0000.nii.gz | scan | ok 512×512×177 × 0.742188×0.742188×1.25 |
| imagesTr/MSWAL_0557_0000.nii.gz | scan | ok 512×512×412 × 0.810547×0.810547×1.25 |
| imagesTr/MSWAL_0623_0000.nii.gz | scan | ok 512×512×263 × 0.683594×0.683594×1.5 |
| labelsTr/MSWAL_0032.nii.gz | mask | ok 512×512×221 × 0.742188×0.742188×1.25 |
| labelsTr/MSWAL_0311.nii.gz | mask | ok 512×512×197 × 0.703125×0.703125×1.25 |
| labelsTr/MSWAL_0656.nii.gz | mask | ok 512×512×244 × 0.615234×0.615234×0.7 |
