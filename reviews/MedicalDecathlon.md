# Review: MedicalDecathlon

Listed 2026-12-09T07:19:43.514387+00:00; members_sha256 fb57fc0d2817; 12253 members.

## Source and licence

- etag="dfd1b5a5df62dadb48cad3d347148c70-907", last_modified=Fri, 14 Aug 2020 09:11:05 GMT, size=7608266240, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task01_BrainTumour.tar?versionId=GGb3au0oJ_TTvN7jw0HE17RKvzVTFj0R
- etag="97314f628d2575c7608f8b310465accd-55", last_modified=Fri, 14 Aug 2020 09:11:06 GMT, size=455721472, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task02_Heart.tar?versionId=x53E84pgydUwV5P3n.X6nGYeVR.8rXnP
- etag="288b95e0d9ead5215f43f2aa9d786f2e-3449", last_modified=Fri, 14 Aug 2020 09:11:06 GMT, size=28925891584, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task03_Liver.tar?versionId=OqOCHSBBkJfAa17hvCBHYSXFDa7V7tp4
- etag="81aa748a1df6d95ecb6f1b5812f132b1-4", last_modified=Fri, 14 Aug 2020 09:11:06 GMT, size=28425216, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task04_Hippocampus.tar?versionId=jTBN5vvBRZ2p_cVsYxV7iZLZPX.CCbtM
- etag="db8d37ca8a0acb20f0e6f044dc000d99-29", last_modified=Fri, 14 Aug 2020 09:11:06 GMT, size=239839232, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task05_Prostate.tar?versionId=7tf8LEfV.WJrOwkEBXOjI.0dau5ngIgR
- etag="2300833f4f186bb04eb81014f857eeea-1093", last_modified=Fri, 14 Aug 2020 09:11:22 GMT, size=9163696640, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task06_Lung.tar?versionId=sPj6vnq7pgN1UEeh9nb8vGP0_2ZufMcA
- etag="7b7524e869b49821724aa61235443ae1-1466", last_modified=Fri, 14 Aug 2020 09:12:34 GMT, size=12289971712, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task07_Pancreas.tar?versionId=lVhRU5n2ulILHz6suffqgfgJ__KFj.3q
- etag="306e13e5f17d89b62a34ae2f6d58063d-1115", last_modified=Fri, 14 Aug 2020 09:13:39 GMT, size=9347254784, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task08_HepaticVessel.tar?versionId=d30uHpFgWhrmuYotTRybXM.p.XOTko9M
- etag="a9423005e6378fc0dd63c7ff21dbe64e-192", last_modified=Fri, 14 Aug 2020 09:55:58 GMT, size=1610352640, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task09_Spleen.tar?versionId=u9MV3mfxTN7wGVSoym.9ILtE6QMxdFu9
- etag="6b639adce21b4e4fffc3b61ee5682559-745", last_modified=Fri, 14 Aug 2020 10:05:25 GMT, size=6242760704, source=http, url=https://msd-for-monai.s3-us-west-2.amazonaws.com/Task10_Colon.tar?versionId=ex4QMP5cErA.m.bE_IPN8xacTja3qjd3

- Licence: CC-BY-SA-4.0
- Evidence URL: http://medicaldecathlon.com/
- Checked on: 2026-12-08
- Citation: 10.48550/arXiv.1902.09063
- Category: human
- Homepage: http://medicaldecathlon.com/
- PatientID: not mapped

## Counts

| Modality | Rows |
| --- | ---: |
| CT | 1410 |
| MR | 1218 |
| SEG | 1741 |

Samples: 2628
Scans: 2628
Masks: 1741
Distinct ROI names: 15

<details>
<summary>ROI names</summary>

- Anterior
- PZ
- Posterior
- TZ
- Tumour
- Vessel
- cancer
- colon cancer primaries
- edema
- enhancing tumour
- left atrium
- liver
- non-enhancing tumor
- pancreas
- spleen

</details>

## Matching

Unmatched NIfTI members: 0

Files matched by both scan and mask patterns: 0

Non-NIfTI members ignored: 84

Excluded: 7800

- `images*/*` (Duplicate listing of each tar without the task folder. The same files are indexed under TaskXX_*/.): 3669
- `labels*/*` (Duplicate listing of each tar without the task folder. The same files are indexed under TaskXX_*/.): 2416
- `*/*/._*` (macOS AppleDouble sidecar, not an image or a mask.): 1715

## Linkage

Scans with no mask: 887

```
Task01_BrainTumour/imagesTs/BRATS_485.nii.gz
Task01_BrainTumour/imagesTs/BRATS_486.nii.gz
Task01_BrainTumour/imagesTs/BRATS_487.nii.gz
Task01_BrainTumour/imagesTs/BRATS_488.nii.gz
Task01_BrainTumour/imagesTs/BRATS_489.nii.gz
Task01_BrainTumour/imagesTs/BRATS_490.nii.gz
Task01_BrainTumour/imagesTs/BRATS_491.nii.gz
Task01_BrainTumour/imagesTs/BRATS_492.nii.gz
Task01_BrainTumour/imagesTs/BRATS_493.nii.gz
Task01_BrainTumour/imagesTs/BRATS_494.nii.gz
```

showing 10 of 887

Masks with no scan: 0

Samples whose mask count differs from the median (median 1, MAD 0): 887

```
Task01_BrainTumour_Ts_BRATS_485: 0
Task01_BrainTumour_Ts_BRATS_486: 0
Task01_BrainTumour_Ts_BRATS_487: 0
Task01_BrainTumour_Ts_BRATS_488: 0
Task01_BrainTumour_Ts_BRATS_489: 0
Task01_BrainTumour_Ts_BRATS_490: 0
Task01_BrainTumour_Ts_BRATS_491: 0
Task01_BrainTumour_Ts_BRATS_492: 0
Task01_BrainTumour_Ts_BRATS_493: 0
Task01_BrainTumour_Ts_BRATS_494: 0
```

showing 10 of 887

## Compared with the published collection

No published collection named MedicalDecathlon.

## Spot check

| Member | Kind | Result |
| --- | --- | --- |
| Task01_BrainTumour/imagesTr/BRATS_166.nii.gz | scan | ok 240×240×155×4 × 1×1×1×1 |
| Task07_Pancreas/imagesTr/pancreas_104.nii.gz | scan | ok 512×512×100 × 0.898438×0.898438×2.5 |
| Task07_Pancreas/imagesTr/pancreas_321.nii.gz | scan | ok 512×512×117 × 0.894531×0.894531×2.5 |
| Task03_Liver/labelsTr/liver_121.nii.gz | mask | ok 512×512×463 × 0.794922×0.794922×1.5 |
| Task07_Pancreas/labelsTr/pancreas_012.nii.gz | mask | ok 512×512×97 × 0.787109×0.787109×2.5 |
| Task07_Pancreas/labelsTr/pancreas_098.nii.gz | mask | ok 512×512×147 × 0.927734×0.927734×2.5 |
