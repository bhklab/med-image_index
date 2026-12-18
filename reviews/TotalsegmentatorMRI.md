# Review: TotalsegmentatorMRI

Listed 2026-12-16T16:00:41.896385+00:00; members_sha256 52abd10681eb; 66098 members.

## Source and licence

- record_id=22688334, source=zenodo

- Licence: CC-BY-4.0
- Evidence URL: https://zenodo.org/records/22688334
- Checked on: 2026-12-08
- Citation: 10.5281/zenodo.22688334
- Category: human
- Homepage: https://zenodo.org/records/22688334
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| MR | 1296 |
| SEG | 64800 |

Samples: 1296
Scans: 1296
Masks: 64800
Distinct ROI names: 50

<details>
<summary>ROI names</summary>

- adrenal_gland_left
- adrenal_gland_right
- aorta
- autochthon_left
- autochthon_right
- brain
- clavicula_left
- clavicula_right
- colon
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
- intervertebral_discs
- kidney_left
- kidney_right
- liver
- lung_left
- lung_right
- pancreas
- portal_vein_and_splenic_vein
- prostate
- sacrum
- scapula_left
- scapula_right
- small_bowel
- spinal_cord
- spleen
- stomach
- urinary_bladder
- vertebrae

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 2

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 50, MAD 0): 0

## Metadata join

Index keys matched: 1296
Index keys unmatched: 0

Metadata keys with no index match: 0

Joined columns: institute, study_type, manufacturer, scanner_model, slice_thickness, scanning_sequence, repetition_time, echo_time, magnetic_field_strength, source, split, age, gender

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| MR | 616 | 1296 |
| SEG | 30800 | 64800 |

Samples: 616 → 1296

SampleIDs added: 680

```
s0617
s0618
s0619
s0620
s0621
s0622
s0623
s0624
s0625
s0626
```

showing 10 of 680

SampleIDs removed: 0

Columns added: Category, Licence, age, echo_time, gender, institute, magnetic_field_strength, manufacturer, repetition_time, scanning_sequence, slice_thickness
Columns removed: EchoTime, InstitutionName, MagneticFieldStrength, Manufacturer, PatientAge, PatientSex, RepetitionTime, ScanningSequence, SliceThickness, class, direction, dtype_numpy, dtype_str, hash, mask.bbox.max_coord, mask.bbox.min_coord, mask.bbox.size, mask.elongation, mask.equivalent_ellipsoid_diameters, mask.equivalent_spherical_perimeter, mask.equivalent_spherical_radius, mask.feret_diameter, mask.flatness, mask.roundness, mask.volume_count, max, mean, min, ndim, nvoxels, origin, reference_scan, size, spacing, std, sum, variance

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| TotalsegmentatorMRI_dataset_v300/Totalsegmentator_dataset_v300/s0083/mri.nii.gz | scan | ok (nibabel) 512×27×512 × 0.3125×3.49996×0.3125 (SimpleITK: RuntimeError: Exception thrown in SimpleITK ImageFileReader_ReadImageInformation: /tmp/SimpleITK-build/ITK/Modules/IO/NIFTI/src/itkNiftiImageIO.cxx:2135: ITK ERROR: ITK only supports orthonormal direction cosines. No orthonormal definition found!) |
| TotalsegmentatorMRI_dataset_v300/Totalsegmentator_dataset_v300/s0789/mri.nii.gz | scan | ok 560×48×640 × 0.546875×4×0.546875 |
| TotalsegmentatorMRI_dataset_v300/Totalsegmentator_dataset_v300/s0862/mri.nii.gz | scan | ok 224×182×72 × 0.892857×0.892857×3.5 |
| TotalsegmentatorMRI_dataset_v300/Totalsegmentator_dataset_v300/s0340/segmentations/gluteus_minimus_left.nii.gz | mask | ok 512×512×31 × 0.7813×0.7813×8.8 |
| TotalsegmentatorMRI_dataset_v300/Totalsegmentator_dataset_v300/s0671/segmentations/clavicula_left.nii.gz | mask | ok 386×30×676 × 1.17188×6×1.17188 |
| TotalsegmentatorMRI_dataset_v300/Totalsegmentator_dataset_v300/s1266/segmentations/hip_right.nii.gz | mask | ok 320×240×53 × 1.25×1.25×8 |
