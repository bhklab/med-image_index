# Review: Totalsegmentator

Listed 2026-12-07T18:23:14.392601+00:00; members_sha256 d0db6e9dec77; 228804 members.

## Source and licence

- record_id=22688904, source=zenodo

- Licence: CC-BY-4.0
- Evidence URL: https://zenodo.org/records/22688904
- Checked on: 2026-12-07
- Citation: 10.1148/ryai.230024
- Category: human
- Homepage: https://zenodo.org/records/22688904
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 1939 |
| SEG | 226863 |

Samples: 1939
Scans: 1939
Masks: 226863
Distinct ROI names: 117

<details>
<summary>ROI names</summary>

- adrenal_gland_left
- adrenal_gland_right
- aorta
- atrial_appendage_left
- autochthon_left
- autochthon_right
- brachiocephalic_trunk
- brachiocephalic_vein_left
- brachiocephalic_vein_right
- brain
- clavicula_left
- clavicula_right
- colon
- common_carotid_artery_left
- common_carotid_artery_right
- costal_cartilages
- duodenum
- esophagus
- femur_left
- femur_right
- gallbladder
- gluteus_maximus_left
- gluteus_maximus_right
- gluteus_medius_left
- gluteus_medius_right
- gluteus_minimus_left
- gluteus_minimus_right
- heart
- hip_left
- hip_right
- humerus_left
- humerus_right
- iliac_artery_left
- iliac_artery_right
- iliac_vena_left
- iliac_vena_right
- iliopsoas_left
- iliopsoas_right
- inferior_vena_cava
- kidney_cyst_left
- kidney_cyst_right
- kidney_left
- kidney_right
- liver
- lung_lower_lobe_left
- lung_lower_lobe_right
- lung_middle_lobe_right
- lung_upper_lobe_left
- lung_upper_lobe_right
- pancreas
- portal_vein_and_splenic_vein
- prostate
- pulmonary_vein
- rib_left_1
- rib_left_10
- rib_left_11
- rib_left_12
- rib_left_2
- rib_left_3
- rib_left_4
- rib_left_5
- rib_left_6
- rib_left_7
- rib_left_8
- rib_left_9
- rib_right_1
- rib_right_10
- rib_right_11
- rib_right_12
- rib_right_2
- rib_right_3
- rib_right_4
- rib_right_5
- rib_right_6
- rib_right_7
- rib_right_8
- rib_right_9
- sacrum
- scapula_left
- scapula_right
- skull
- small_bowel
- spinal_cord
- spleen
- sternum
- stomach
- subclavian_artery_left
- subclavian_artery_right
- superior_vena_cava
- thyroid_gland
- trachea
- urinary_bladder
- vertebrae_C1
- vertebrae_C2
- vertebrae_C3
- vertebrae_C4
- vertebrae_C5
- vertebrae_C6
- vertebrae_C7
- vertebrae_L1
- vertebrae_L2
- vertebrae_L3
- vertebrae_L4
- vertebrae_L5
- vertebrae_L6
- vertebrae_T1
- vertebrae_T10
- vertebrae_T11
- vertebrae_T12
- vertebrae_T2
- vertebrae_T3
- vertebrae_T4
- vertebrae_T5
- vertebrae_T6
- vertebrae_T7
- vertebrae_T8
- vertebrae_T9

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 2

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 117, MAD 0): 0

## Metadata join

Index keys matched: 1939
Index keys unmatched: 0

Metadata keys with no index match: 0

Joined columns: PatientAge, PatientSex, InstitutionName, study_type, split, Manufacturer, scanner_model, kvp, convolution_kernel, slice_thickness, pathology, pathology_location

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 1228 | 1939 |
| SEG | 143676 | 226863 |

Samples: 1228 → 1939

SampleIDs added: 711

```
s1430
s1431
s1432
s1433
s1434
s1435
s1436
s1437
s1438
s1439
```

showing 10 of 711

SampleIDs removed: 0

Columns added: Category, Licence, convolution_kernel, slice_thickness
Columns removed: ImageID, class, direction, dtype_numpy, dtype_str, hash, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, mask.elongation, mask.equivalent_ellipsoid_diameters, mask.equivalent_spherical_perimeter, mask.equivalent_spherical_radius, mask.feret_diameter, mask.flatness, mask.roundness, mask.volume_count, max, mean, min, ndim, nvoxels, origin, reference_scan, size, spacing, std, sum, variance

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| Totalsegmentator_dataset_v300/s0919/ct.nii.gz | scan | ok 221×168×415 × 1.5×1.5×1.5 |
| Totalsegmentator_dataset_v300/s1754/ct.nii.gz | scan | ok 93×93×73 × 1.5×1.5×1.5 |
| Totalsegmentator_dataset_v300/s1931/ct.nii.gz | scan | ok 293×293×510 × 1.5×1.5×1.5 |
| Totalsegmentator_dataset_v300/s0110/segmentations/spinal_cord.nii.gz | mask | ok 165×154×165 × 1.5×1.5×1.5 |
| Totalsegmentator_dataset_v300/s0680/segmentations/common_carotid_artery_left.nii.gz | mask | ok 289×289×449 × 1.5×1.5×1.5 |
| Totalsegmentator_dataset_v300/s1099/segmentations/iliopsoas_left.nii.gz | mask | ok 285×285×427 × 1.5×1.5×1.5 |
