# med-image_index

## What this is

This repository builds the Med-ImageNet index: a catalogue of public medical imaging collections. It covers DICOM series from The Cancer Imaging Archive (TCIA) and the Imaging Data Commons (IDC), and NIfTI collections from public file hosts. Each row points at a file or a series and records a few identifying fields. The images themselves are not stored here.

## Where the index lives

The published index is the Hugging Face dataset [bhklab2026/med-image-index](https://huggingface.co/datasets/bhklab2026/med-image-index). The [`imgnet` client](https://github.com/bhklab/med-imagenet) reads that dataset. A build in this repository writes a local copy under `indexed_datasets/`, which is not committed. Publishing that copy is a separate, reviewed step.

## How collections get in

**NIfTI.** Each collection has a config, `collections/<Name>/collection.yaml`. `pixi run index-nifti <Name>` lists the source's files remotely and writes the local index plus a review report, `reviews/<Name>.md`. Images are not downloaded. A person reviews the report before anything is published. Details: [docs/nifti-collections.md](docs/nifti-collections.md).

**TCIA.** DICOM collections are crawled from NBIA metadata: public collection names, then series updated since a given date. Details: [docs/tcia-collections.md](docs/tcia-collections.md).

## Quick start

```bash
pixi install
pixi run test
pixi run index-nifti Totalsegmentator --no-spotcheck
```

`pixi install` creates the environment. `pixi run test` runs the test suite. The third command rebuilds the TotalSegmentator index from its config and skips the six-file spot check.

## Repository layout

- `src/` — the `imgindex` package: shared schema and Parquet writer, NIfTI indexer, TCIA indexer.
- `tests/` — the test suite.
- `collections/` — one `collection.yaml` per NIfTI collection.
- `reviews/` — the review report written for each NIfTI build.
- `docs/` — how NIfTI collections, the TCIA crawl, releases and the index format work.
- `docs/superpowers/` — design documents and implementation plans.
- `skills/` — the agent skill for adding or rebuilding a NIfTI collection.
- `legacy/` — the old per-collection notebooks, kept until each NIfTI collection has a config.
- `scripts/` — the monthly TCIA update script.
- `.github/` — continuous integration.

## Licence

MIT. See [LICENSE](LICENSE).
