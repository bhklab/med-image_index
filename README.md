# med-image_index

Index metadata for BHKLAB medical imaging collections. The `indexed_datasets` folder contains per-collection index files (e.g. `index.csv`, `crawl_db.json`, `source.json`) and `collections_summary.json`.

Data is stored on [Hugging Face Hub](https://huggingface.co/datasets/BruhJosh/med-image-index). This repo contains the code, notebooks, and documentation for managing the index.

## Quick start

```bash
pixi install
```

## Adding a NIfTI collection

NIfTI collections are indexed from the source's remote file listing, without downloading the images. Each collection has a config, `collections/<Name>/collection.yaml`, and one command builds it:

```bash
pixi run index-nifti <Name>
```

This writes `indexed_datasets/<Name>/` (`source.json`, Parquet, `provenance.json`) locally and a review report, `reviews/<Name>.md`. A person reviews the report before anything is published. Agents follow [`skills/index-nifti-collection/SKILL.md`](skills/index-nifti-collection/SKILL.md), which is also the config reference.

The notebooks in `workflow/notebooks/` are the legacy per-collection procedure and are kept for history. [docs/UPDATING_INDEX.md](docs/UPDATING_INDEX.md) describes that older procedure.

## Validate the index

```bash
pixi run validate                  # all collections
pixi run validate MyCollection     # single collection
```
