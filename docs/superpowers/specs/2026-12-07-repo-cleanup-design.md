# Design: reorganize and clean up med-image_index

Date: 2026-12-07 · Status: draft for review · Runs after `JoshuaSiraj/nifti-indexing-skill` merges, on a fresh branch from `main` · Done by Grok Build, reviewed by Claude.

## Who it's for

A general viewer landing on the GitHub repo. In two minutes they should know: what this repo is (the code that builds the Med-ImageNet index), where the index itself lives (Hugging Face `bhklab2026/med-image-index`), how DICOM (TCIA) and NIfTI collections get into it, and how to run it.

## Goals

- A README that answers those four questions first, with one diagram-free paragraph each and the three commands that matter.
- A layout where every top-level folder has an obvious purpose.
- Nothing stale: no dead commands, old repo links, old file formats, or machine-specific paths.
- Tests and lint run in CI.

## Non-goals

- Changing what the NIfTI or TCIA indexers produce. Index output must be byte-identical for the same inputs.
- Touching remote branches (`JoshuaSiraj/dev`, `JoshuaSiraj/refactor-parquet` and `DeclanKorda/auto-update-TCIA-index` may hold unmerged work).
- Running anything that talks to Hugging Face, NBIA or TCIA.

## Target layout

```
README.md                  # what, where the index lives, how collections get in, quick start
AGENTS.md                  # agent rules + pointer to the skill
collections/<Name>/collection.yaml
reviews/<Name>.md
docs/
  nifti-collections.md     # how NIfTI indexing works (links the skill for the config reference)
  tcia-collections.md      # how the TCIA index is crawled and updated
  releasing.md             # how a new index version reaches Hugging Face (manual, reviewed)
  index-format.md          # Parquet layout, required columns (from imgindex.model), source.json, provenance.json
  superpowers/             # design docs and plans (unchanged)
skills/index-nifti-collection/SKILL.md (+ .claude/.agents symlinks)
src/imgindex/
  model.py, parquet.py     # shared schema and writer
  nifti/                   # unchanged
  tcia/                    # + __main__.py / cli.py replacing workflow/scripts/index_tcia.py
  release.py               # was workflow/scripts/create_new_release.py
tests/
  nifti/ (unchanged), tcia/, test_model.py, test_parquet.py, test_release.py
legacy/notebooks/          # the 28 old notebooks, outputs stripped
.github/workflows/ci.yml   # pixi run test + ruff check + ruff format --check
```

`workflow/` goes away; `cron_job.sh` becomes `scripts/monthly_tcia_update.sh` calling the new CLIs (or a pixi task).

## Changes

1. **Junk:** remove the empty `med-image-index` gitlink; ignore `.pytest_cache/`, `.ruff_cache/`; set a real `pyproject` description.
2. **README:** rewrite for a general viewer (sections: What this is · Where the index lives · How collections get in (NIfTI / TCIA) · Quick start · Repository layout · Licence). Remove `pixi run validate` (or point to the real task, below), the `BruhJosh` link, `index.csv`/`crawl_db.json`.
3. **Docs:** split into the four pages above. `docs/UPDATING_INDEX.md` is replaced by `nifti-collections.md` and `releasing.md`; content that describes the legacy notebook flow moves to `legacy/README.md`.
4. **Notebooks:** move to `legacy/notebooks/` with outputs stripped (`nbstripout` or `jupyter nbconvert --clear-output`), plus `legacy/README.md`: "superseded by collections/*.yaml; kept until every NIfTI collection has a config". Absolute `/home/...` paths in code cells stay (history) but outputs go.
5. **TCIA entry points:** `python -m imgindex.tcia --since dd/mm/yyyy [--dry-run]` replaces `workflow/scripts/index_tcia.py`; fix `--apply` (currently `type=bool`, so any value is true) by replacing it with `--dry-run`. pixi task `index-tcia`.
6. **Release:** `src/imgindex/release.py` with `python -m imgindex.release --confirm`; without `--confirm` it is a dry run that prints what it would upload. pixi task `release`. Never run by agents (AGENTS.md says so).
7. **Validation:** pixi task `validate` that runs `validate_index` over local `indexed_datasets/*` (or one named collection), so the README command is real.
8. **Dependencies:** Jupyter, notebook, pixi-kernel into an optional `legacy` pixi feature/environment; pin `nbia-toolkit` to its current commit SHA instead of a branch; keep the med-imagenet and med-imagetools commit pins.
9. **Tests:** add unit tests for `model.validate_index`, `parquet.csv_to_parquet`, the TCIA CLI argument handling and `release` dry run (all offline).
10. **CI:** GitHub Actions on push/PR: `pixi run test`, `ruff check`, `ruff format --check`.

## Done means

- `pixi run test`, `ruff check src tests`, `ruff format --check src tests` pass.
- `pixi run index-nifti Totalsegmentator --no-spotcheck` gives the same Parquet as before the cleanup (compare row counts and a hash of the sorted `filepath` column).
- `grep -r "BruhJosh\|crawl_db\|index.csv\|/home/gpudual" README.md docs AGENTS.md skills` finds nothing.
- Every top-level folder is described in the README's layout section.
