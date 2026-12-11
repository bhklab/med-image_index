# Plan: NIfTI indexing skill and runner

Design: `docs/superpowers/specs/2026-12-07-nifti-indexing-skill-design.md`. Branch: `JoshuaSiraj/nifti-indexing-skill` (this repo). Each task ends with tests passing and a commit. Tasks 1–2 are small PRs in the two upstream repos; the rest land here.

## Interfaces this plan relies on (checked 2026-12-07)

- `med-imagenet` `dev`: `source.get_downloader().members -> list[str]`. For an archive inside a Zenodo record, IDs are `<archive stem>/<member path>`, e.g. `Totalsegmentator_dataset_v300/s0001/ct.nii.gz` (`archive_instance_ids`, `src/imgnet/download/utils.py`). The same IDs are accepted by `download(output_path, instance_ids=[...])`.
- `med-imagetools` `JoshuaSiraj/nifti-index`: `parse_nifti_dir(...)` in `src/imgtools/nifti/crawl/parse_niftis.py` calls `find_niftis(nifti_dir)` (rglob) and then matches relative POSIX paths; `deep=False` never opens a file.
- `imgindex.model.validate_index(df, "nifti")` and `imgindex.parquet.csv_to_parquet(df, collection_dir)`.

## Task 0: environment

- `pyproject.toml` `[tool.uv.sources]`: point `med-imagenet` at `dev` (it has `.members`; the current pin `DeclanKorda/add-more-sources` predates it) and `med-imagetools` at the commit from task 1. Add `pyyaml`.
- `pixi install`; `pixi run python -c "from imgnet.collections.source import ZenodoSource; print(ZenodoSource(file_type='nifti', record_id='22688904').get_downloader().members[:3])"` returns 3 IDs.
- Add `indexed_datasets/` and `build/` to `.gitignore`.

## Task 1: crawler accepts a file list (`med-imagetools`, branch `JoshuaSiraj/nifti-index`)

- `parse_nifti_dir(..., files: list[str] | None = None)` and `Crawler.files`. When `files` is given: require `deep=False` (raise `ValueError` otherwise), skip the `is_dir` check and `find_niftis`, filter `files` by extension, and match them as relative POSIX paths. `nifti_dir` becomes optional in that mode (used only as a label); `output_dir`/`dataset_name` required.
- Tests: a list of synthetic paths gives the same index as the same tree created on disk (`tmp_path`); `files` + `deep=True` raises; unmatched files are reported.
- Commit on the branch; record the commit SHA for task 0.

## Task 2: pin Hugging Face sources (`med-imagenet`, PR to `dev`)

- `HuggingFaceSource.revision: str | None = None`, passed to `HuggingFaceDownloader(repo_id, revision)`. Existing `source.json` files without the field still load.
- Tests: round-trip with and without `revision`; downloader receives it.

## Task 3: collection config (`src/imgindex/nifti/config.py`)

- Pydantic model loaded from `collections/<Collection>/collection.yaml`:
  `name`, `category`, `citation` (DOI), `homepage`, `source` (the `imgnet` source payload), `pin` (per source: `zenodo_record`, `hf_revision`, or `http` `{size, etag, last_modified}` filled by the runner), `licence` (`spdx | null`, `evidence_url`, `checked_on`, `note`), `patterns` (`scan`, `mask`), `modality` (`constant` or `{placeholder, rules: [{expr, value}]}`), `body_part` (`str | null`), `roi_names` (`{placeholder}` or `{labels_file, key}`), `metadata` (`{file, join_on: {index_col, metadata_col}, keep: [...], rename: {...}}`), `exclude` (`[{glob, reason}]`).
- Validation errors name the field. `licence.spdx: null` without a `note` is an error.
- Tests: valid examples for Totalsegmentator v3 and CancerVerse parse; bad configs fail with clear messages.

## Task 4: listing (`src/imgindex/nifti/listing.py`)

- `list_members(cfg) -> Listing(members, sha256, listed_at, pins)`. Calls `.members`, writes `build/<Collection>/members.txt`, reuses it unless `--relist`. For HTTP/Dropbox, records `Content-Length` and `ETag`/`Last-Modified` from a `Range: bytes=0-0` request; for HF, resolves `revision` to a commit SHA if a branch was given.
- `fetch_file(cfg, member_id, dest)`: downloads one small member (metadata CSV, `dataset.json`) via `download(instance_ids=[member_id])`.
- Tests with a fake downloader; one recorded-listing fixture per source type (Zenodo zip, HF tree, tarball).

## Task 5: build (`src/imgindex/nifti/build.py`)

- `match(cfg, listing)` → crawler with `files=` (task 1), `deep=False`, after `exclude` globs.
- `map_columns(df, cfg)`: `Modality` (scan → rule/constant, mask → `SEG`), `BodyPartExamined`, `ROINames`, `reference_id → SampleID` (string).
- `join_metadata(df, cfg)`: left join, keep/rename listed columns only, assert no `_x`/`_y` columns remain.
- `validate_index(df, "nifti")` with `lazy=True`; raise with the pandera report.
- Tests on synthetic listings: AMOS-style modality rule, TotalSegmentator-style per-ROI masks, CancerVerse-style two-root composite.

## Task 6: write (`src/imgindex/nifti/write.py`)

- Writes `indexed_datasets/<Collection>/source.json` (with pins), `parquet/` via `csv_to_parquet`, and `provenance.json`: `listed_at`, `members_sha256`, pins, licence, citation, versions of `med-imagenet`, `med-imagetools`, `imgindex` (+ git commit of this repo, dirty flag).
- Tests: files written; `provenance.json` schema.

## Task 7: review report (`src/imgindex/nifti/report.py`)

- `reviews/<Collection>.md` with: rows by modality; samples; scans; masks; ROI names; unmatched NIfTI members (count + 20 examples); non-NIfTI members (count); scans without masks; masks without scans; samples with an unusual mask count (outside median ± 3 MAD); metadata join matched/unmatched; pins, licence + evidence, citation, listing date, versions.
- Diff against the published collection (from `IMGNET_INDEX_DIR` or the client's index cache): rows per modality before/after, `SampleID`s added/removed (counts + examples). For Totalsegmentator this shows v2 → v3.
- Spot check (skippable with `--no-spotcheck`): download 3 random scans and 3 random masks with the client into `build/<Collection>/spotcheck/`, read each header with SimpleITK, and record pass/fail.
- Tests: report renders for a synthetic build; spot check mocked.

## Task 8: CLI

- `imgindex nifti <Collection> [--relist] [--no-spotcheck]` (console script) and `pixi run index-nifti <Collection>`. Runs tasks 4–7 in order; exits non-zero on validation failure; prints the report path.

## Task 9: the skill

- `skills/index-nifti-collection/SKILL.md`: when to use; inputs (dataset landing page / DOI); the agent workflow from the design (find licence + version, write a pinned `source`, list, inspect members, write patterns/mappings, run, iterate on the report, open a GitHub PR with config + report only; never push to HF; never invent licence or version, stop and ask instead); a worked example (Totalsegmentator v3); the config reference.
- Symlinks `.claude/skills/index-nifti-collection` and `.agents/skills/index-nifti-collection`; a pointer in `AGENTS.md`.
- README and `docs/UPDATING_INDEX.md`: point to the skill; mark `workflow/notebooks/` as legacy.

## Task 10: test runs by Grok (Claude reviews)

- Hand to Grok Build, one run each, with only `SKILL.md` as instructions:
  1. **Totalsegmentator v3** (Zenodo 22688904, replaces v2). Expect 1,939 scans and ~226,863 masks, 117 ROI names, `meta.csv` joined.
  2. **CancerVerse** (composite HF + JHU tarball). Compare with the published collection: same samples and masks.
- Claude reviews each config, report and PR; feed problems back into `SKILL.md` or the runner, not into the configs by hand.

## Out of scope here

Re-running the other 13 NIfTI collections, publishing to Hugging Face, and the DOI snapshot. They follow once the two test runs pass review.
