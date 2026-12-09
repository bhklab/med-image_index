# Review: AMOS

Listed 2026-12-09T05:32:32.690896+00:00; members_sha256 bd4dafdac4d9; 1202 members.

## Source and licence

- record_id=7262581, source=zenodo

- Licence: CC-BY-4.0
- Evidence URL: https://zenodo.org/records/7262581
- Checked on: 2026-12-08
- Citation: 10.5281/zenodo.7262581
- Category: human
- Homepage: https://jiyuanfeng.github.io/AMOS/
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 500 |
| MR | 100 |
| SEG | 360 |

Samples: 600
Scans: 600
Masks: 360
Distinct ROI names: 15

<details>
<summary>ROI names</summary>

- arota
- bladder
- duodenum
- esophagus
- gall bladder
- left adrenal gland
- left kidney
- liver
- pancreas
- postcava
- prostate/uterus
- right adrenal gland
- right kidney
- spleen
- stomach

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 6

Excluded: 236

- `amos22/__MACOSX/*` (macOS AppleDouble sidecars, not NIfTI volumes.): 236

## Linkage

Scans with no mask: 240

```
amos22/imagesTs/amos_0002.nii.gz
amos22/imagesTs/amos_0003.nii.gz
amos22/imagesTs/amos_0012.nii.gz
amos22/imagesTs/amos_0020.nii.gz
amos22/imagesTs/amos_0026.nii.gz
amos22/imagesTs/amos_0028.nii.gz
amos22/imagesTs/amos_0031.nii.gz
amos22/imagesTs/amos_0037.nii.gz
amos22/imagesTs/amos_0039.nii.gz
amos22/imagesTs/amos_0046.nii.gz
```

showing 10 of 240

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 240

```
Ts_100: 0
Ts_101: 0
Ts_107: 0
Ts_114: 0
Ts_12: 0
Ts_122: 0
Ts_130: 0
Ts_139: 0
Ts_145: 0
Ts_146: 0
```

showing 10 of 240

## Metadata join

Index keys matched: 598
Index keys unmatched: 2

```
500
600
```

Metadata keys with no index match: 0

Dropped duplicate metadata keys: 1

```
500
```

Scans that lost metadata: 1

Joined columns: BirthDate, PatientSex, PatientAge, ScannerModel, Manufacturer, AcquisitionDate, Site

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 500 | 500 |
| MR | 100 | 100 |
| SEG | 360 | 360 |

Samples: 600 → 600

SampleIDs added: 0

SampleIDs removed: 0

Columns added: AcquisitionDate, BirthDate, Category, Licence, Manufacturer, PatientAge, PatientSex, ScannerModel, Site
Columns removed: class, direction, dtype_numpy, dtype_str, hash, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, mask.elongation, mask.equivalent_ellipsoid_diameters, mask.equivalent_spherical_perimeter, mask.equivalent_spherical_radius, mask.feret_diameter, mask.flatness, mask.roundness, mask.volume_count, max, mean, min, ndim, nvoxels, origin, reference_scan, size, spacing, std, sum, variance

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| amos22/imagesTr/amos_0071.nii.gz | scan | ok 512×512×135 × 0.835×0.835×5 |
| amos22/imagesTs/amos_0455.nii.gz | scan | ok 512×512×203 × 0.568359×0.568359×2 |
| amos22/imagesTs/amos_0491.nii.gz | scan | ok 512×512×77 × 0.703125×0.703125×5 |
| amos22/labelsTr/amos_0245.nii.gz | mask | ok 512×512×221 × 0.8125×0.8125×2.5 |
| amos22/labelsVa/amos_0041.nii.gz | mask | ok 512×512×82 × 0.782×0.782×5 |
| amos22/labelsVa/amos_0117.nii.gz | mask | ok 768×768×103 × 0.507812×0.507812×5 |
