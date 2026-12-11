# Review: Abdomen Atlas 3

Listed 2026-12-09T18:45:13.068763+00:00; members_sha256 2d893394a8dd; 417063 members.

## Source and licence

- repo_id=AbdomenAtlas/AbdomenAtlas3.0Mini, revision=f94cd3f4b9aa046e681f00b21a880af39c511146, source=huggingface

- Licence: CC-BY-NC-SA-4.0
- Evidence URL: https://huggingface.co/datasets/AbdomenAtlas/AbdomenAtlas3.0Mini/blob/main/README.md
- Checked on: 2026-12-08
- Citation: 10.48550/arXiv.2501.04678
- Category: human
- Homepage: https://huggingface.co/datasets/AbdomenAtlas/AbdomenAtlas3.0Mini
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 9262 |
| SEG | 398449 |

Samples: 9262
Scans: 9262
Masks: 398449
Distinct ROI names: 44

<details>
<summary>ROI names</summary>

- adrenal_gland_left
- adrenal_gland_right
- aorta
- bladder
- celiac_aa
- celiac_trunk
- colon
- colon_lesion
- common_bile_duct
- duodenum
- esophagus
- femur_left
- femur_right
- gall_bladder
- hepatic_vessel
- intestine
- kidney_left
- kidney_lesion
- kidney_right
- liver
- liver_lesion
- liver_segment_1
- liver_segment_2
- liver_segment_3
- liver_segment_4
- liver_segment_5
- liver_segment_6
- liver_segment_7
- liver_segment_8
- lung_left
- lung_right
- pancreas
- pancreas_body
- pancreas_head
- pancreas_tail
- pancreatic_lesion
- portal_vein_and_splenic_vein
- postcava
- prostate
- rectum
- spleen
- stomach
- superior_mesenteric_artery
- veins

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 9352

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 43, MAD 0): 183

```
BDMAP_00000004: 44
BDMAP_00000027: 44
BDMAP_00000030: 44
BDMAP_00000045: 44
BDMAP_00000069: 44
BDMAP_00000082: 44
BDMAP_00000096: 44
BDMAP_00000132: 44
BDMAP_00000138: 44
BDMAP_00000152: 44
```

showing 10 of 183

## Metadata join

Index keys matched: 9262
Index keys unmatched: 0

Metadata keys with no index match: 0

Joined columns: Sex, Age, Scanner, ContrastPhase, LiverVolumeCm3, TotalLiverLesionVolumeCm3, LiverLesionCount, LargestLiverLesionDiameterCm, LargestLiverLesionLocation, LargestLiverLesionAttenuation, PancreasVolumeCm3, TotalPancreaticLesionVolumeCm3, PancreaticLesionCount, LargestPancreaticLesionDiameterCm, LargestPancreaticLesionLocation, LargestPancreaticLesionAttenuation, LeftKidneyVolumeCm3, RightKidneyVolumeCm3, KidneyVolumeCm3, TotalKidneyLesionVolumeCm3, KidneyLesionCount, LargestKidneyLesionDiameterCm, LargestKidneyLesionLocation, LargestKidneyLesionAttenuation, SpleenVolumeCm3, TotalColonLesionVolumeCm3, ColonLesionCount, LargestColonLesionDiameterCm, LargestColonLesionAttenuation, RadiologistNote, StructuredReport, NarrativeReport, FusionStructuredReport, FusionNarrativeReport

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 9262 | 9262 |
| SEG | 398449 | 398449 |

Samples: 9262 → 9262

SampleIDs added: 9262

```
BDMAP_00000001
BDMAP_00000002
BDMAP_00000003
BDMAP_00000004
BDMAP_00000005
BDMAP_00000006
BDMAP_00000007
BDMAP_00000008
BDMAP_00000009
BDMAP_00000010
```

showing 10 of 9262

SampleIDs removed: 9262

```
BDMAP_BDMAP_00000001_BDMAP_00000232_00000001
BDMAP_BDMAP_00000001_BDMAP_00000232_00000002
BDMAP_BDMAP_00000001_BDMAP_00000232_00000003
BDMAP_BDMAP_00000001_BDMAP_00000232_00000004
BDMAP_BDMAP_00000001_BDMAP_00000232_00000005
BDMAP_BDMAP_00000001_BDMAP_00000232_00000006
BDMAP_BDMAP_00000001_BDMAP_00000232_00000007
BDMAP_BDMAP_00000001_BDMAP_00000232_00000008
BDMAP_BDMAP_00000001_BDMAP_00000232_00000009
BDMAP_BDMAP_00000001_BDMAP_00000232_00000010
```

showing 10 of 9262

Columns added: Age, Category, ColonLesionCount, ContrastPhase, FusionNarrativeReport, FusionStructuredReport, ImageArchive, KidneyLesionCount, KidneyVolumeCm3, LargestColonLesionAttenuation, LargestColonLesionDiameterCm, LargestKidneyLesionAttenuation, LargestKidneyLesionDiameterCm, LargestKidneyLesionLocation, LargestLiverLesionAttenuation, LargestLiverLesionDiameterCm, LargestLiverLesionLocation, LargestPancreaticLesionAttenuation, LargestPancreaticLesionDiameterCm, LargestPancreaticLesionLocation, LeftKidneyVolumeCm3, Licence, LiverLesionCount, LiverVolumeCm3, MaskArchive, NarrativeReport, PancreasVolumeCm3, PancreaticLesionCount, RadiologistNote, RightKidneyVolumeCm3, Scanner, Sex, SpleenVolumeCm3, StructuredReport, TotalColonLesionVolumeCm3, TotalKidneyLesionVolumeCm3, TotalLiverLesionVolumeCm3, TotalPancreaticLesionVolumeCm3
Columns removed: BDMAP ID, age, contrast, fusion narrative report, fusion structured report, kidney volume (cm^3), largest colon lesion attenuation (hyperattenuating, isoattenuating, hypoattenuating), largest colon lesion diameter (cm), largest kidney lesion attenuation (hyperattenuating, isoattenuating, hypoattenuating), largest kidney lesion diameter (cm), largest kidney lesion location (left, right), largest liver lesion attenuation (hyperattenuating, isoattenuating, hypoattenuating), largest liver lesion diameter (cm), largest liver lesion location (1-8), largest pancreatic lesion attenuation (hyperattenuating, isoattenuating, hypoattenuating), largest pancreatic lesion diameter (cm), largest pancreatic lesion location (head, body, tail), left kidney volume (cm^3), liver volume (cm^3), narrative report, number of colon lesion instances, number of kidney lesion instances, number of liver lesion instances, number of pancreatic lesion instances, pancreas volume (cm^3), radiologist note, reference_scan, right kidney volume (cm^3), scan_number, scanner, sex, shape, spacing, spleen volume (cm^3), structured report, total colon lesion volume (cm^3), total kidney lesion volume (cm^3), total liver lesion volume (cm^3), total pancreatic lesion volume (cm^3)

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| image_only/AbdomenAtlas3_images_BDMAP_BDMAP_00000465_BDMAP_00000696/BDMAP_00000664/ct.nii.gz | scan | ok 218×157×152 × 1.5×1.5×1.5 |
| image_only/AbdomenAtlas3_images_BDMAP_BDMAP_00006265_BDMAP_00006496/BDMAP_00006312/ct.nii.gz | scan | ok 512×375×105 × 0.855469×0.855469×5 |
| image_only/AbdomenAtlas3_images_BDMAP_BDMAP_00006729_BDMAP_00006960/BDMAP_00006891/ct.nii.gz | scan | ok 512×343×162 × 0.675781×0.675781×2.5 |
| mask_only/AbdomenAtlas3_masks_BDMAP_BDMAP_00003017_BDMAP_00003248/BDMAP_00003155/segmentations/adrenal_gland_left.nii.gz | mask | ok 379×249×171 × 0.976562×0.976562×3 |
| mask_only/AbdomenAtlas3_masks_BDMAP_BDMAP_00005801_BDMAP_00006032/BDMAP_00005921/segmentations/liver_segment_4.nii.gz | mask | ok 499×308×196 × 0.79868×0.79868×2.5 |
| mask_only/AbdomenAtlas3_masks_BDMAP_BDMAP_00006033_BDMAP_00006264/BDMAP_00006230/segmentations/liver_segment_6.nii.gz | mask | ok 403×253×304 × 0.888672×0.888672×1.5 |
