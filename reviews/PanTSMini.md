# Review: PanTSMini

Listed 2026-12-09T19:12:22.487782+00:00; members_sha256 064e6406b5a3; 584171 members.

## Source and licence

- repo_id=BodyMaps/PanTSMini, revision=3b1cd61108116b58ea5c1ddb3512c1847d965f96, source=huggingface
- etag="39f906de5-6469033c15f5e", last_modified=Mon, 22 Dec 2025 20:23:37 GMT, size=15561944549, source=http, url=http://www.cs.jhu.edu/~zongwei/dataset/PanTSMini_Label.tar.gz

- Licence: CC-BY-NC-SA-4.0
- Evidence URL: https://huggingface.co/datasets/BodyMaps/PanTSMini
- Checked on: 2026-12-08
- Citation: 10.52202/085713-1065
- Category: human
- Homepage: https://github.com/MrGiovanni/PanTS
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 9901 |
| SEG | 277227 |

Samples: 9901
Scans: 9901
Masks: 277227
Distinct ROI names: 28

<details>
<summary>ROI names</summary>

- adrenal_gland_left
- adrenal_gland_right
- aorta
- bladder
- celiac_artery
- colon
- common_bile_duct
- duodenum
- femur_left
- femur_right
- gall_bladder
- kidney_left
- kidney_right
- liver
- lung_left
- lung_right
- pancreas
- pancreas_body
- pancreas_head
- pancreas_tail
- pancreatic_duct
- pancreatic_lesion
- postcava
- prostate
- spleen
- stomach
- superior_mesenteric_artery
- veins

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 14

Excluded: 297029

- `PanTS_*/segmentations/*` (HTTP listing of PanTSMini_Label.tar.gz repeats each per-structure mask without the archive name. The PanTSMini_Label/ form is indexed.): 277227
- `PanTS_*/combined_labels.nii.gz` (Duplicate listing, without the archive name, of the merged label volume excluded below.): 9901
- `PanTSMini_Label/*/combined_labels.nii.gz` (Merged label map of the same annotations as segmentations/*.nii.gz, which is the layout documented in the dataset file structure. The integer class map for this volume is in the PanTS data README.): 9901

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 28, MAD 0): 1

```
PanTS_00003188: 27
```

## Metadata join

Index keys matched: 9901
Index keys unmatched: 0

Metadata keys with no index match: 0

Joined columns: Shape, Spacing, ContrastPhase, Sex, Age, Manufacturer, ManufacturerModelName, StudyType, Site, SiteDetail, SiteNationality, StudyYear, Tumor, StructuredReport

## Compared with the published collection

| Modality | Before | After |
| --- | ---: | ---: |
| CT | 9901 | 9901 |
| SEG | 287128 | 277227 |

Samples: 9901 → 9901

SampleIDs added: 0

SampleIDs removed: 0

Columns added: Age, Bundle, Category, ContrastPhase, ImageID, Licence, Manufacturer, ManufacturerModelName, Sex, Shape, Site, SiteDetail, SiteNationality, Spacing, StructuredReport, StudyType, StudyYear, Tumor
Columns removed: PanTS ID, age, ct phase, manufacturer, manufacturer model, reference_scan, sex, shape, site, site detail, site nationality, spacing, structured report, study type, study year, throwaway, tumor?

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| PanTSMini_ImageTe_00009001_00009901/PanTS_00009664/ct.nii.gz | scan | ok 512×357×42 × 0.736328×0.736328×5 |
| PanTSMini_ImageTr_00005001_00006000/PanTS_00005411/ct.nii.gz | scan | ok 239×185×157 × 1.5×1.5×1.5 |
| PanTSMini_ImageTr_00005001_00006000/PanTS_00005990/ct.nii.gz | scan | ok 510×351×235 × 0.746094×0.746094×0.8 |
| PanTSMini_Label/PanTS_00004849/segmentations/bladder.nii.gz | mask | ok 32×365×204 × 5×0.644531×0.644531 |
| PanTSMini_Label/PanTS_00009099/segmentations/prostate.nii.gz | mask | ok 485×490×146 × 0.886719×0.886719×2.5 |
| PanTSMini_Label/PanTS_00009574/segmentations/kidney_right.nii.gz | mask | ok 512×414×236 × 0.703125×0.703125×0.8 |
