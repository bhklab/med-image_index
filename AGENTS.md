# AGENTS.md

Instructions for coding agents working in this repo.

- **Adding or re-indexing a NIfTI collection:** follow [`skills/index-nifti-collection/SKILL.md`](skills/index-nifti-collection/SKILL.md). Don't write a new notebook; `legacy/notebooks/` is the old procedure.
- **Making a Table 1 for a collection:** follow [`skills/table-one/SKILL.md`](skills/table-one/SKILL.md).
- **Never push, upload or open a PR on the Hugging Face index** (`bhklab2026/med-image-index`). Built indexes stay local in `indexed_datasets/`.
- **Never run `pixi run release --confirm`.** That publishes the index. `pixi run release` is a dry run.
- **Never run `pixi run index-tcia` without `--dry-run`.** That downloads series from NBIA and writes the TCIA index.
- **Never run `scripts/monthly_tcia_update.sh`.** It indexes TCIA and then runs `pixi run release --confirm`.
- How indexing, the TCIA crawl, releases and the file format work: [`docs/`](docs/).
- Tests: `pixi run test`. Lint: `pixi run lint`.
