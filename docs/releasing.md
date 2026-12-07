# Releasing

Publishing the index is manual and reviewed. `python -m imgindex.release` creates a branch on the Hugging Face dataset [`bhklab2026/med-image-index`](https://huggingface.co/datasets/bhklab2026/med-image-index) and uploads `indexed_datasets` there as a pull request. It does not commit straight to the dataset's main branch.

By default the command is a dry run: it prints the plan and uploads nothing. Pass `--confirm` to create the branch and upload. The monthly script `scripts/monthly_tcia_update.sh` passes `--confirm`.

The uploader names the branch `TCIA-auto-update-<dd-mm-yyyy>` and reads the built TCIA index from `data/tcia/index/indexed_datasets` (override with `--index-root`). The pull request description lists each new and updated collection with its added series count and size. A person reviews that pull request on Hugging Face before it is merged.

```bash
pixi run release             # dry run: print what would be uploaded
pixi run release --confirm   # create the branch and upload
```

Agents never run `pixi run release --confirm`. A local build under `indexed_datasets/` is not a release.
