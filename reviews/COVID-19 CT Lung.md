# Review: COVID-19 CT Lung

Listed 2026-12-08T16:46:53.126194+00:00; members_sha256 b25ef3c7de3e; 85 members.

## Source and licence

- record_id=3757476, source=zenodo

- Licence: none (The Zenodo record metadata says cc-by-4.0 (https://zenodo.org/api/records/3757476), but the authors state CC BY-NC-SA with no version: ReadMe.txt in COVID-19-CT-Seg_20cases.zip, the benchmark linked from the record (https://gitee.com/junma11/COVID-19-CT-Seg-Benchmark), and the paper (https://arxiv.org/abs/2004.12537). The ReadMe also points at the upstream volumes (https://academictorrents.com/details/136ffddd0959108becb2b3a86630bec049fcb0ff), which give CC BY-NC-SA 2.0. Those statements disagree, so no SPDX id is set.)
- Evidence URL: https://zenodo.org/records/3757476
- Checked on: 2026-12-08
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

Non-NIfTI members ignored: 5

Excluded: 0

## Linkage

Scans with no mask: 0

Masks with no scan: 0

Samples whose mask count differs from the median (median 3, MAD 0): 0

## Compared with the published collection

No published collection named COVID-19 CT Lung.

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| COVID-19-CT-Seg_20cases/coronacases_002.nii.gz | scan | ok 512×512×200 × 0.683594×0.683594×1.5 |
| COVID-19-CT-Seg_20cases/radiopaedia_14_85914_0.nii.gz | scan | ok 630×401×110 × 0.683594×0.683594×2 |
| COVID-19-CT-Seg_20cases/radiopaedia_27_86410_0.nii.gz | scan | ok 630×630×66 × 0.683594×0.683594×6 |
| Infection_Mask/radiopaedia_36_86526_0.nii.gz | mask | ok 630×630×45 × 0.683594×0.683594×6 |
| Lung_Mask/radiopaedia_10_85902_3.nii.gz | mask | ok 630×630×418 × 0.683594×0.683594×1 |
| Lung_Mask/radiopaedia_14_85914_0.nii.gz | mask | ok 630×401×110 × 0.683594×0.683594×2 |
