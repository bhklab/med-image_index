# med-image_index

## What this is

This repository builds the Med-ImageNet index: a catalogue of public medical imaging collections. It covers DICOM series from The Cancer Imaging Archive (TCIA) and the Imaging Data Commons (IDC), and NIfTI collections from public file hosts. Each row points at a file or a series and records a few identifying fields. The images themselves are not stored here.

## Where the index lives

The published index is the Hugging Face dataset [bhklab2026/med-image-index](https://huggingface.co/datasets/bhklab2026/med-image-index). The [`imgnet` client](https://github.com/bhklab/med-imagenet) reads that dataset. A build in this repository writes a local copy under `indexed_datasets/`, which is not committed. Publishing that copy is a separate, reviewed step.

## How collections get in

**NIfTI.** Each collection has a config, `collections/<Name>/collection.yaml`. `pixi run index-nifti <Name>` lists the source's files remotely and writes the local index plus a review report, `reviews/<Name>.md`. Images are not downloaded. A person reviews the report before anything is published. Details: [docs/nifti-collections.md](docs/nifti-collections.md).

**TCIA.** DICOM collections are crawled from NBIA metadata: public collection names, then series updated since a given date. Details: [docs/tcia-collections.md](docs/tcia-collections.md).

**Agent workflows.** Two agent skills do the per-collection work: indexing a NIfTI collection, and writing its Table 1 (cohort summary). Diagrams of both, and of how they fit together: [docs/workflows.md](docs/workflows.md), or the clickable [docs/workflows.html](docs/workflows.html) (open it from a clone).

## Quick start

```bash
pixi install
pixi run test
pixi run index-nifti Totalsegmentator --no-spotcheck
```

`pixi install` creates the environment. `pixi run test` runs the test suite. The third command rebuilds the TotalSegmentator index from its config and skips the six-file spot check.

## Documentation site

The pages in `docs/`, the agent skills and this README are also built into a documentation site with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/) (`mkdocs.yml`). It renders the workflow diagrams and hosts the interactive workflow page.

```bash
pixi run -e docs docs-serve   # preview at http://127.0.0.1:8000
pixi run -e docs docs-build   # build into site/; fails on broken links
```

`.github/workflows/docs.yml` builds it on every pull request and publishes it to GitHub Pages from `main`.

## Repository layout

- `src/` — the `imgindex` package: shared schema and Parquet writer, NIfTI indexer, TCIA indexer.
- `tests/` — the test suite.
- `collections/` — one `collection.yaml` per NIfTI collection, plus its `tableone.yaml`.
- `reviews/` — the review report written for each NIfTI build.
- `docs/` — how NIfTI collections, the TCIA crawl, releases and the index format work.
- `docs/superpowers/` — design documents and implementation plans.
- `skills/` — the agent skills: adding or rebuilding a NIfTI collection, and writing a collection's Table 1 ([workflow diagrams](docs/workflows.md)).
- `tableone/` — shared Table 1 settings: the DICOM config, canonical variable names and value maps.
- `legacy/` — the old per-collection notebooks, kept until each NIfTI collection has a config.
- `scripts/` — the monthly TCIA update script, and the MkDocs hook that pulls the README and skills into the site.
- `.github/` — continuous integration.

## Licence

MIT. See [LICENSE](LICENSE).
