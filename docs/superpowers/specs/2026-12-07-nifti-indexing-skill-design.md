# Design: agent skill for indexing NIfTI collections without downloading

Date: 2026-12-07 · Status: draft for review · Branch: `JoshuaSiraj/nifti-indexing-skill`

## Why

NIfTI collections are indexed today by one hand-run notebook per collection (`workflow/notebooks/*.ipynb`). Each notebook re-implements the same steps with different code, hard-coded local paths and, in some cases, APIs that the released client does not have. The result:

- The index cannot be rebuilt from the repo, which the *Scientific Data* paper needs: Methods must cite code that actually made the files, and the frozen snapshot must be reproducible from a tagged commit.
- Collections were built inconsistently. Some used `deep=True` and carry ~25 computed image and mask features (Totalsegmentator v2, AMOS); others used `deep=False` (CancerVerse, Abdomen Atlas 3). Methods can't describe one procedure.
- Source versions, licences, access dates and tool versions are not recorded anywhere.
- Adding a collection means downloading it, up to tens of GB.

We want any coding agent (Claude Code, Codex, Cursor) to be able to add or rebuild a NIfTI collection by following one skill, with a person reviewing the result before it reaches the published index.

## Goals

1. **One procedure for all NIfTI collections.** A declarative config per collection plus one shared runner. Methods describes the runner once; a supplementary table is generated from the configs.
2. **No image downloads.** Index from the source's remote file listing. Only small metadata files (CSV/JSON) are fetched.
3. **Provenance by construction.** Every run records the pinned source version, licence, access date, and tool versions.
4. **Human review gate.** The agent stops at a GitHub PR containing the config, the built index and a review report. It never pushes to the Hugging Face index.
5. **Agent-agnostic skill.** A plain `SKILL.md` that Claude Code, Codex and Cursor can all read.

## Non-goals

- Reading image headers or computing image/mask features (`deep=True`). Dropped for all collections (this also resolves issue #13).
- Harmonizing `BodyPartExamined`, ROI names or modality labels across collections (D5: left raw).
- DICOM/TCIA collections (separate pipeline, `index_tcia.py`).
- Publishing to Hugging Face or tagging/depositing the snapshot. That stays a manual step after review.
- Rewriting the client's downloaders.

## Anti-goals (failure even if it "works")

- An agent publishing index changes without a person's review.
- Index `filepath` values that `imgnet download` cannot resolve.
- Licence or version fields filled from guesswork. Unknown must stay visibly unknown (`null` + note), never invented.
- Per-collection bespoke Python that can't be re-run from the repo.

## Constraints (verified 2026-12-07)

- **Remote listing already exists in the client.** On `med-imagenet` `dev`, every downloader has a `.members` property (`src/imgnet/download/downloaders.py`), and `RemoteArchive.members` (`src/imgnet/utils/archive.py`) lists zip members with HTTP range requests and tar members by streaming. These are the same IDs the client accepts for selective download, so listing through them guarantees resolvable `filepath`s.
  - Tested: Totalsegmentator v3 (Zenodo record 22688904, one 37.4 GB zip) lists in ~1 min with 4 range requests: 232,682 entries, 1,939 `ct.nii.gz`, 226,863 masks, 117 ROI names.
  - CancerVerse: images on Hugging Face are stored file by file (listed by the HF API); labels are a 551 MB `.tar.gz` that must be streamed once to list (nothing written to disk).
- **The crawler needs files on disk.** `imgtools.nifti.crawl` (`med-imagetools` branch `JoshuaSiraj/nifti-index`, unreleased) finds files with `rglob` before matching. With `deep=False` it only uses relative paths, so a list of paths is sufficient in principle.
- **Schema.** `imgindex.model.validate_index(df, "nifti")`: `SampleID`, `Modality` (from `SUPPORTED_MODALITIES`), `BodyPartExamined`, unique `filepath`, and non-null `ROINames` on every SEG row.
- **Output layout.** `indexed_datasets/<Collection>/source.json` + `parquet/Modality=<M>/part-0.parquet` via `imgindex.parquet.csv_to_parquet`.
- **Pinning gaps in the source schemas.** `ZenodoSource.record_id` is version-specific (pinned). `HuggingFaceSource` has no `revision` field, although `HuggingFaceDownloader` accepts one. HTTP/Dropbox URLs carry no version.
- **Dependencies.** `pyproject.toml` pulls `med-imagenet` from branch `DeclanKorda/add-more-sources` and `med-imagetools` from `JoshuaSiraj/nifti-index`. The runner must run against a pinned environment (pixi lock).

## Approaches considered

1. **Skill + shared runner + per-collection config (chosen).** The agent's job is to write a config (patterns, modality/ROI rules, metadata join, licence) and iterate until the runner's report is clean. The runner is shared code.
2. **Skill with instructions only; agent writes a notebook per collection, as now.** Least to build, but every run re-invents listing and mapping code, results vary by agent, and nothing is reproducible from the repo. Rejected: it fails the paper's reproducibility need.
3. **Full `imgindex add-nifti` CLI with a config file and no agent judgment.** Most consistent, but someone still has to read the dataset's layout, licence and labels; that's the part the agent is for. Approach 1 is this shape, with the agent writing the config, so it can grow into a CLI.

Chosen for the paper: approach 1, so Methods can describe one procedure, the configs serve as the per-source provenance record, and the review report feeds Technical Validation.

## Design

### Layout (in `med-image_index`)

```
skills/index-nifti-collection/SKILL.md     # the skill (agent-agnostic)
.claude/skills/index-nifti-collection      # symlink → skills/... (Claude Code)
.agents/skills/index-nifti-collection      # symlink → skills/... (Codex)
AGENTS.md                                  # one-line pointer to the skill (Cursor and others)
collections/<Collection>/collection.yaml   # one config per NIfTI collection
src/imgindex/nifti/                        # runner: list → match → map → join → validate → write → report
reviews/<Collection>.md                    # generated review report, committed with the PR
```

### Per-collection config (`collection.yaml`)

Fields (sketch, final names are the builder's call):

- `name`, `category` (`human` / `phantom` / `animal` / `synthetic`; D2), `citation` (DOI), `homepage`.
- `source`: the exact `imgnet.collections.source` payload written to `source.json`, **pinned**:
  - Zenodo: version-specific `record_id`.
  - Hugging Face: `revision` (commit SHA). Requires adding `revision` to `HuggingFaceSource` in the client.
  - HTTP/Dropbox: `url` plus `size` and `etag`/`last-modified` recorded at listing time, so drift is detectable.
- `licence`: SPDX id, URL where it was read, date checked. `null` with a note if none found. Never inferred.
- `patterns`: `scan` and `mask` crawler patterns over the member paths.
- `modality`: a constant, or a rule on a pattern placeholder (e.g. AMOS: `ImageID <= 500 → CT, else MR`); masks → `SEG`.
- `body_part`: the raw string from the source (D5), or `null`.
- `roi_names`: from a placeholder (`{ROIName}`) or a labels file in the source (e.g. `dataset.json`).
- `metadata` (optional): which small file to fetch from the source, its join key, and which columns to keep/rename.
- `exclude` (optional): member-path globs to ignore (e.g. test splits without labels), each with a reason.

### Runner steps

1. **List.** `source.get_downloader().members` (client `dev`), cached to `build/<Collection>/members.txt` with a SHA-256 of the sorted list.
2. **Fetch metadata files only.** Single files, or single members extracted from a remote archive via `RemoteArchive.extract(filenames=[...])`.
3. **Match.** Run the crawler's pattern matching over the member list with `deep=False`. Preferred: add a `files: list[str]` input to `imgtools.nifti.crawl` (`parse_nifti_dir`) on the `nifti-index` branch so it skips `rglob`. Fallback: call its `_pattern_to_regex`/`_match_file` directly.
4. **Map.** Apply `modality`, `body_part`, `roi_names`; rename `reference_id → SampleID`.
5. **Join** optional metadata; drop merge artefacts (`*_x`, `*_y`, helper keys).
6. **Validate.** `validate_index(df, "nifti")`, plus runner checks (below).
7. **Write.** `indexed_datasets/<Collection>/source.json` and Parquet; `provenance.json` (listing date, member-list hash, source pins, `med-imagenet` / `med-imagetools` / `imgindex` versions or commits, runner commit).
8. **Report.** `reviews/<Collection>.md`.

### Review report (what the person checks)

- Rows by modality; samples; scans; masks; ROI names (full list).
- Unmatched NIfTI members: count + up to 20 examples. Non-NIfTI members ignored: count.
- Scans without masks; masks without a scan (orphans).
- Samples with an unexpected mask count.
- Metadata join: matched / unmatched keys.
- Source pin, licence and its evidence URL, citation, listing date, tool versions.
- Diff against the currently published collection, if one exists (row counts per modality, added/removed `SampleID`s).
- A spot check: download 3 random scans and 3 random masks through `imgnet download` and confirm they open (header read only). This proves `filepath`s resolve.

### Agent workflow (what `SKILL.md` tells the agent)

1. Read the source's landing page and README; record citation, licence (with URL) and version. Stop and ask if no licence can be found.
2. Write `source` (pinned) and run the listing step.
3. Inspect the member list; write `patterns`, `modality`, `body_part`, `roi_names`, `metadata`.
4. Run the runner; read the report; iterate until unmatched/orphan counts are explained (fixed, or excluded with a reason).
5. Open a GitHub PR on `med-image_index` with the config and report. The built `indexed_datasets/<Collection>/` stays local for the reviewer. Do not push to the HF index.

### First tests

The test runs are carried out by xAI's Grok Build CLI (`grok`) following `SKILL.md`, not by the agent that built the runner. This tests the skill on a different agent, which is the point of making it agent-agnostic. The build agent then reviews Grok's config, report and PR like any other reviewer.

- **Totalsegmentator v3** (Zenodo 22688904, CC BY 4.0). `meta.csv` is inside the zip.
- **CancerVerse** re-run from its config (composite HF + HTTP tarball), to compare against the published collection and exercise the tarball path.

## Decided

- Person reviews before publishing (2026-12-07).
- Approach 1, shaped so that it can become a CLI.
- Path-only indexing for all NIfTI collections; computed features dropped.
- All 15 NIfTI collections are re-run through the runner before the DOI snapshot.
- The test indexing runs are done by Grok (2026-12-07).
- Totalsegmentator v3 **replaces** the v2 collection (same collection name, `Totalsegmentator`); the review report's diff section shows v2 → v3 (2026-12-07).
- **Reviews stay local for now** (2026-12-07). The runner writes the built collection to a local `indexed_datasets/` (git-ignored) and the report to `reviews/<Collection>.md`; nothing is pushed to Hugging Face. The agent's PR on GitHub carries the config and report only.

## Left to the builder

- Exact config field names and YAML vs TOML.
- Whether the crawler change goes upstream (`files=`) or the runner calls its internals.
- Caching layout under `build/`, CLI entry point name (`pixi run index-nifti <Collection>`).
- Tests: unit tests for matching/mapping on small synthetic member lists; one recorded-listing test per source type.
