# Re-index the published NIfTI collections

Re-index the 13 NIfTI collections in the published index that have no config yet, using the `index-nifti-collection` skill. TotalSegmentator and CancerVerse are already done.

Each collection is one subagent job running Grok 4.7 at medium effort (`grok-4.7-medium`). A person reviews every result before anything is committed.

Decisions (2026-12-08): TotalsegmentatorMRI moves to v3.0.0; LLD-MMRI is indexed locally, with publishing decided later; the Decathlon config uses the corrected name `MedicalDecathlon`.

## Blind runs

The jobs are blind, to test whether the skill alone reproduces the human-curated collections. Each job gets only the collection name, the dataset's landing page and the skill. The published-index notes in the table below are for the comparison afterwards, not for the jobs.

What enforces it:

- The legacy notebooks are deleted from each worktree (uncommitted).
- `IMGNET_INDEX_DIR` points at an empty folder, so review reports have no comparison with the published collection.
- `.cursor/hooks/pretool-policy.py` (`preToolUse`, subagents only) denies any tool call that mentions:
  - the legacy notebooks, the published index (local or on Hugging Face), the main checkout, sibling repositories or another job's worktree;
  - git history commands;
  - local file access without an absolute path inside the job's own worktree.
- Cancelling a job: add its agent ID to `.cursor/hooks/cancelled-agents.txt`; its next tool call is denied.

Known leak: the skill's config example is AMOS, so the AMOS job is not fully blind.

The first wave 1 launch was not blind (its prompts had the published `source.json` and notebook names). It was cancelled and relaunched blind.

After each job, the parent agent compares the blind index with the published one: rows by modality, samples, ROI names, columns, source and licence.

## Isolation

Each job runs in its own git worktree, branched from `JoshuaSiraj/repo-cleanup`:

```text
../med-image_index-worktrees/<slug>    branch reindex/<slug>
```

Slugs: `covid-19-ct-lung`, `sts-tooth`, `prostate158`, `hntsmrg-2024`, `amos`, `kits-2023`, `mswal`, `lld-mmri`, `abdomen-atlas-3`, `panorama`, `pantsmini`, `medicaldecathlon`, `totalsegmentatormri`.

Each worktree has its own Pixi environment, `build/` and `indexed_datasets/`. The published copy in `~/.local/share/med-imagenet/indexed_datasets` is shared and only read.

Credential-free runs use the committed `blind` Pixi environment: `pixi run -e blind index-nifti <Name>`. Its activation sets `HF_TOKEN` empty, `HF_HUB_DISABLE_IMPLICIT_TOKEN=1`, `GIT_SSH_COMMAND=/bin/false` and `GIT_TERMINAL_PROMPT=0`, and points `HF_HOME`, `GH_CONFIG_DIR` and `IMGNET_INDEX_DIR` at git-ignored `.blind/hf`, `.blind/gh` and `.blind/no-published-index`. Those directories are created when the environment activates (`scripts/setup_blind_dirs.sh`). This replaces an uncommitted `[activation.env]` block in each worktree's `pixi.toml`.

Compare a built index with the published one with `pixi run compare <Name>` (`--published-name` when the published folder name differs, as with MedicalDecathlon / MedicalDecathalon). Audit a subagent transcript with `python scripts/audit_blind.py --worktree-root <worktrees-dir> <transcript.jsonl>`.

## Credentials

The datasets the jobs read are public (the five Hugging Face repos are not gated), so the jobs run with no credentials:

- **Pixi:** `pixi run -e blind <task>` uses the `blind` environment described under Isolation. Do not add a separate uncommitted `[activation.env]` block.
- **Git:** each worktree has `remote.origin.pushurl` set to an invalid URL and `core.sshCommand=/bin/false` in its worktree-only config, so `git push` fails.
- **Cursor hooks** (`.cursor/hooks.json`, uncommitted):
  - `guard-shell.py` denies publishing, pushing and credential reads by pattern.
  - `worktree-env.py` prefixes every shell command run in a worktree with the same credential-free settings.

  These are a second layer, and have to be confirmed to fire, including for subagents, before launch.

These limits stop uploads and pushes. They don't stop a job from reading `~/.cache/huggingface/token` directly with a tool other than the shell. For a hard guarantee, swap that file for a read-only token while jobs run.

## Rules for every job

- Follow `skills/index-nifti-collection/SKILL.md`. Steps 1 to 4 only.
- Work only in the job's worktree. Touch only `collections/<Name>/collection.yaml`. The indexer writes `reviews/<Name>.md`, `build/<Name>/` and `indexed_datasets/<Name>/`.
- Don't commit, push or open a PR. Run indexing with `pixi run -e blind` so credentials stay hidden.
- Don't run `pixi install`; the environment is ready.
- Don't edit `src/`, `tests/`, the skill, or another collection's files.
- Never publish anything to Hugging Face. Never run `pixi run release --confirm`.
- If a command is blocked or a credential is missing, stop and report it. Don't work around it.
- If the indexer can't express what the dataset needs, stop and report what's missing.

## Job prompt template

```text
Re-index the NIfTI collection "<Name>" in the git worktree
/home/joshua-siraj/Documents/BHKLAB/projects/med-imagenet/med-image_index-worktrees/<slug>
by following skills/index-nifti-collection/SKILL.md, steps 1 to 4.
Run every command from that directory. Read the whole skill first.

The published index has this collection; its source.json is at
~/.local/share/med-imagenet/indexed_datasets/<PublishedName>/source.json
and reads:
<source.json payload>

The legacy notebook legacy/notebooks/<Notebook>.ipynb shows how it was
indexed before: patterns, metadata joins, exclusions. Use it as a hint,
not as the source of truth.

Rules:
- Work only inside your worktree. Only create or edit
  collections/<Name>/collection.yaml.
- Do not commit, push, open a PR, run pixi install, or edit src/, tests/,
  the skill, other collections, or pixi.toml. Run the indexer with
  `pixi run -e blind`.
- Never upload to Hugging Face or run `pixi run release --confirm`.
- The job runs without credentials on purpose. If a command is blocked or
  needs a login, stop and report it; do not work around it.
- If the indexer cannot express what the dataset needs, stop and report it.

Collection notes:
<per-collection notes>

Finish when the review report is clean and the spot check is 6/6, or when
you are blocked. Final message:
- source, pinned version, licence with evidence URL
- rows by modality, samples, unmatched and excluded counts
- every difference from the published collection, explained
- PatientID: mapped (with evidence) or not, and why
- every judgement call and anything unresolved
```

## Collections

| Name | Source in the published index | Notes for the job |
| --- | --- | --- |
| AMOS | Zenodo 7155725 | Confirm 7155725 is a version-specific record, not the concept record. CT and MR are told apart by image ID. |
| Abdomen Atlas 3 | HF `AbdomenAtlas/AbdomenAtlas3.0Mini`, unpinned | The repo changed on the day the published index was built, so pin today's SHA and explain row differences. Rows carry report text: list every free-text column kept. Check whether `BDMAP ID` identifies a patient or a scan. |
| COVID-19 CT Lung | Zenodo 3757476 | Confirm the record is version-specific. |
| HNTSMRG 2024 | Zenodo 11199559 | Check whether `patient_number` identifies a patient. |
| KiTS 2023 | HF `neheller/KiTS-Challenge-Imaging`, unpinned | Pin the SHA. |
| LLD-MMRI | HF `wanglab/LLD-MMRI-MedSAM2`, unpinned | Pin the SHA. Record the data agreement's wording in `licence.note`; whether to publish is decided later. |
| MSWAL | HF `zhaodongwu/MSWAL`, unpinned | Pin the SHA. The card states no licence: use `spdx: null` with a note on where you looked. |
| MedicalDecathlon | S3 `msd-for-monai` | Name the config `MedicalDecathlon`. The published copy is `MedicalDecathalon` (misspelt; card #15), so the report won't compare against it: compare rows by modality and samples by hand against `~/.local/share/med-imagenet/indexed_datasets/MedicalDecathalon/parquet`. The published masks are under CT and MR; the new index must put them under `SEG`. The S3 source can't be pinned: say so. Task tarballs are large, so the spot check may be slow. |
| PANORAMA | GitHub `DIAGNijmegen/panorama_labels` and 4 Zenodo records | The GitHub source can't be pinned to a commit: record the current commit in the final message. Check whether `PANORAMA_patient_id` identifies a patient. |
| PanTSMini | HF `BodyMaps/PanTSMini`, unpinned, plus a label tarball on `cs.jhu.edu` | Pin the SHA. The label host is informal (card #8): look for a formal copy (HF or Zenodo) and use it if it exists. Check whether `PanTS ID` identifies a patient. |
| Prostate158 | Zenodo 6481141 | No data licence found so far (the GitHub MIT licence covers code). Use `spdx: null` with a note unless the record states one. |
| STS-Tooth | Zenodo 10597292 | Confirm the record is version-specific. |
| TotalsegmentatorMRI | Dropbox `TotalsegmentatorMRI_dataset_v200.zip` | Index v3.0.0 from its version-specific Zenodo record, replacing v2.0.0, as was done for TotalSegmentator (see `collections/Totalsegmentator/collection.yaml`). Confirm the v3 licence on the record. Explain every count and metadata difference from v2. |

## Launch

1. Confirm the Cursor hooks fire, including for a subagent, with a harmless blocked command such as `echo git push`. Each worktree already passes `pixi run test`.
2. Run in waves of up to four, so listings and spot checks don't compete for bandwidth:
   - Wave 1: COVID-19 CT Lung, STS-Tooth, Prostate158, HNTSMRG 2024
   - Wave 2: AMOS, KiTS 2023, MSWAL, LLD-MMRI
   - Wave 3: Abdomen Atlas 3, PANORAMA, PanTSMini
   - Wave 4: MedicalDecathlon, TotalsegmentatorMRI (large archives)
3. After each job:
   - In its worktree, read the diff and review report, and run `pixi run validate <Name>`.
   - Commit only `collections/<Name>/collection.yaml` and `reviews/<Name>.md` on `reindex/<slug>`, never `pixi.toml`.
   - Cherry-pick that commit into `JoshuaSiraj/repo-cleanup`.
   - Copy `indexed_datasets/<Name>/` into the main checkout (not committed).
   - Remove the worktree with `git worktree remove`.
