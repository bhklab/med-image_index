# Blind re-index of the NIfTI collections: what to improve

Thirteen NIfTI collections in the published index were re-indexed by Grok 4.7 (medium) subagents. Each job got only the skill and the dataset's landing page. It had no access to the published index, the legacy notebooks or git history, and a hook enforced that. Each job worked in its own worktree without credentials. The plan is in [`../plans/2026-12-08-reindex-nifti-collections.md`](../plans/2026-12-08-reindex-nifti-collections.md).

## Outcome

Ten of the thirteen built. In all ten, the file set matches the human-curated index, or the difference is explained and the blind run is the better one. The three that didn't build all failed on the same thing: `imgnet` couldn't list their archives. The agent's judgement was not the cause.

| Collection | Result against the published index |
| --- | --- |
| COVID-19 CT Lung | Same 80 files. Licence null: Zenodo and the authors disagree. |
| Prostate158 | Same 788 files. The curated index lists 56 `empty.nii.gz` placeholders as MR scans and uses `MR`/`SEG` as ROI names. |
| HNTSMRG 2024 | Same 600 files and patients. The 300 registered copies were left out on purpose. |
| AMOS | Same 960 files. The curated index joined the per-case table; the blind run couldn't (duplicate `amos_id` 500). Not fully blind: the skill's example is AMOS. |
| KiTS 2023 | Same 978 files. The blind run joined the clinical table (43 columns against 8). |
| MSWAL | Same 968 files. Licence found in `dataset.json` (CC-BY-NC-4.0). |
| LLD-MMRI | Same 7,968 files. The curated ROI names are `MR`/`SEG`. The blind run maps PatientID (498). |
| PANORAMA | Same 4,476 files. The curated paths in batches 3 and 4 double the folder (`batch_3/batch_3/…`). The curated ROI names are `CT`/`SEG`. The blind run maps PatientID (2,224). |
| TotalsegmentatorMRI | v3.0.0: 1,296 scans, a strict superset of the 616 in v2. Spot check 5/6: SimpleITK rejects one valid header. |
| MedicalDecathlon | Same 4,369 files. Masks moved from CT/MR to SEG. Per-task ROI names lost (indexer limit). Spot check 1/6 (S3 timeouts). |
| STS-Tooth | Blocked: a 15-part split zip. Its 403 files, read by hand from the central directory, match. |
| Abdomen Atlas 3 | Blocked: Hugging Face dropped tar streams (571 GB of images), and one archive's files were silently lost. The config's paths match the published ones. |
| PanTSMini | Blocked: Hugging Face dropped tar streams. The config matches, but leaves out `combined_labels`. |

The blind runs also recorded every licence. The published index records none.

## The skill

1. **Replace the AMOS example with a made-up dataset.** It biased the AMOS job, and it's wrong today: the paths should be `amos22/…`, not `amos22/amos22/…` (current `imgnet` drops a leading folder named after the archive), and record 7155725 is v1 (v2 is 7262581).
2. **Rewrite the "listed twice" paragraph.** Duplicates appear for any archive, not only HTTP or Dropbox. For example, MedicalDecathlon on S3 had 6,085 duplicates. Explain the rule: `imgnet` lists each member with and without the archive stem, and drops a first folder that has the archive's name.
3. **Make step 5 (open a PR) opt-in.** It conflicts with how jobs run in practice and with the rule against PRs.
4. **Add a "judgement calls" section with rules:**
   - Derived copies (registered, interpolated, resampled): leave them out with a reason (HNTSMRG, KiTS).
   - Placeholder or empty files: leave them out (Prostate158).
   - Unlabelled test splits: keep them as scans. The example excludes `imagesTs`, but every agent kept them (AMOS, MedicalDecathlon), so the example is the wrong way round.
   - Licence conflicts: say which source wins. COVID-19 got `null` and AMOS got the Zenodo licence, both with a note, so the outcome differed for the same situation. Proposal: the version-specific record or dataset card wins, the note lists the other statements, and `null` only when nothing says which wins.
   - Licences inside data files (`dataset.json`, MSWAL) and data-use agreements: move the "quote the terms" line from the job prompt into the skill.
   - ROI names are structures, never modality codes.
   - 4D files (MedicalDecathlon brain and prostate) are one row each.
5. **Decide on body part.** "Raw, as the source says it" gave `kidney`, `abdomen`, `upper abdomen` and `abdominal`, while the curated index uses DICOM-style `KIDNEY` and `ABDOMEN`. Either map to DICOM `BodyPartExamined` terms or keep raw text, but say so. Also say that multi-region collections use `null` plus a per-row column (MedicalDecathlon, TotalsegmentatorMRI).
6. **Pinning tips:**
   - Check whether a newer Zenodo version exists (AMOS, PANORAMA).
   - Pin a single GitHub file with a `raw.githubusercontent.com/<org>/<repo>/<sha>/…` URL (KiTS).
   - S3 objects can be pinned with `versionId` (MedicalDecathlon).
7. **Big archives:** check sizes before listing, and list the smallest archive first to learn the layout (the MedicalDecathlon job did this unprompted). Stop after one failed retry and report it.
8. **Spot-check exceptions:** say what to do when a file is valid for nibabel but SimpleITK rejects it (TotalsegmentatorMRI `s0083`).

## The indexer (this repo)

1. **Per-group ROI legends.** `roi_names.labels_file` gives one list for every mask. MedicalDecathlon needs one `dataset.json` per task (`{Task}/dataset.json`), and MSWAL needs a name-to-id mapping. The curated MedicalDecathlon index has per-task names, so this is a regression until it's fixed.
2. **Body part from a placeholder or metadata column**, for multi-region collections.
3. **Metadata joins:**
   - A policy for duplicate keys: report them and keep or drop them by rule, instead of failing the whole join (AMOS lost every clinical column over one row).
   - Nested JSON (LLD-MMRI annotations, KiTS nested fields).
   - More than one table (Abdomen Atlas `TrainTestIDS`).
4. **Wildcards that don't become columns.** Repeated or helper segments leak into the index: `ScanStem`/`MaskStem` (HNTSMRG), `ImageArchive`/`MaskArchive` (Abdomen Atlas). Add `{_}` or `*` for a segment that's matched but not kept.
5. **Report overlap between scan and mask patterns.** Right now the mask silently wins.
6. **Spot check:**
   - One timeout aborts the whole batch (MedicalDecathlon got 1/6 because the liver archive timed out). Download per archive and record each failure.
   - Fall back to nibabel when SimpleITK rejects a header, and report both results.
   - Prefer members from small archives.
7. **Record the GitHub commit in `listing.json`** at list time, even before `imgnet` can pin one. Then the review shows the commit (PANORAMA's `bf1d6ba` exists only in the agent's message).
8. **Comparison:** make the hand checks a command, for example `pixi run compare <Name> [--published-name …]`. It should normalise path forms, diff the file sets, and compare modality, samples, ROI names and columns. The report's comparison section only works when the names match exactly (it missed `MedicalDecathalon`).

## `imgnet` (bhklab/med-imagenet)

1. **Tar listing drops whole archives on a broken stream, with only a warning.** Abdomen Atlas lost the 232 scans of one archive and kept going, so it would have published an incomplete index. Fail loudly, or retry and resume. This is the top correctness issue in the pipeline. Speed is a separate task.
2. **Split zips** (`.z01`… plus `.zip`; STS-Tooth).
3. **A `revision` field for GitHub sources.**
4. **Path format changed with the archive-stem rule.** The published PANORAMA batch 3 and 4 paths (`batch_3/batch_3/…`) probably no longer match any member. Re-resolve every published archive collection's paths with the current `imgnet` before the next release.
5. **S3 streaming timeouts** (`FSTimeoutError` with `sock_read=300`) on 20 GB+ tars.

## Speeding up tar listing

Today `RemoteArchive._members_tar` streams every byte of a tar through `tarfile` mode `r|*`, in one GET with no resume. Listing therefore costs as much as downloading the whole archive, and a dropped connection loses it all. Measured on this machine:

| Archive | Size | Streamed (current) | Headers only (prototype) |
| --- | --- | --- | --- |
| MSD `Task02_Heart.tar` | 435 MB | 13.7 s | 10.2 s |
| MSD `Task09_Spleen.tar` | 1.5 GB | about 50 s (estimated) | 31 s |
| MSD `Task03_Liver.tar` | 28.9 GB | about 16 min (estimated) | 100 s, same 669 members as `imgnet` |
| Abdomen Atlas image `.tar.gz` | about 14 GB each, 40 archives | about 8.5 min each, about 6 h in total, with drops | not possible (gzip) |

1. **Uncompressed `.tar`: read only the headers.** Each member is a 512-byte header followed by its data padded to 512 bytes. The size field gives the next header's offset, so listing takes one small range request per member, no matter how big the archive is. The time depends on the number of members and the request latency (about 0.15 s each), not on size. The prototype is in `/tmp/tar_header_seek.py`. For `imgnet` it needs PAX (`x`/`g`) headers handled as well as GNU long names, and a fallback to streaming when the server ignores `Range`.
2. **`.tar.gz`: you can't seek, so make streaming robust and parallel.**
   - **Resume on drops:** wrap the HTTP body in a raw reader that tracks its byte position and, on a broken read, reconnects with `Range: bytes=<position>-`. `tarfile`'s gzip layer above it sees one unbroken stream, so no decompressor state needs saving. This alone would have saved Abdomen Atlas and PanTSMini.
   - **Several archives at once:** use a thread pool. zlib releases the GIL, and a single Hugging Face stream ran at about 20 MB/s, so four to eight streams should cut the Abdomen Atlas listing from about 6 hours to about 1 hour, if the link has the bandwidth.
   - **Cache each archive's listing,** keyed by URL plus revision, ETag or `versionId`. A rerun then skips archives already listed. Today `listing.py` only caches the full result, so a failure in archive 30 of 40 throws away the first 29.
3. **Fail, don't drop.** The `except Exception: logger.warning(...)` around archive listing in the Hugging Face and GitHub downloaders (`downloaders.py` lines 279 and 785) must re-raise, or return the failed archives so the indexer can refuse to build.
4. **The spot check uses the same fix.** Extracting one member from a `.tar` can seek straight to it using the header offsets recorded during listing, instead of streaming up to it. That would fix MedicalDecathlon's 1/6 timeouts.
5. **Optional: a member list from a template and an ID list.** For tarballs named by ID range (Abdomen Atlas, PanTSMini), the members could be generated from the metadata table's IDs and checked by the spot check. That's instant, but it's an assumption rather than a listing, so use it only as an explicit, reviewed opt-in.

Order: 3 (correctness), then 2 resume and 2 per-archive cache (robustness), then 1 (big `.tar` speed-up), then 2 parallel (`.tar.gz` speed-up). All of it belongs in `imgnet/utils/archive.py` and `download/downloaders.py`, in bhklab/med-imagenet.

## Bugs in the published index

The blind runs found these. Fix them by publishing the re-indexed collections, not by patching the notebooks:

- Modality codes stored as ROI names (Prostate158, LLD-MMRI, PANORAMA).
- Masks filed under CT/MR (MedicalDecathlon). `validate` now rejects this.
- Placeholder files indexed as scans (Prostate158).
- No licence anywhere.
- Doubled folder paths (PANORAMA).
- `Full Body` for TotalsegmentatorMRI, which has knee and head scans.
- The misspelt name `MedicalDecathalon`.

## The agent workflow

- Changes to Cursor hooks need a window reload. Until then, nothing is enforced, and a cancelled job kept writing files. Check that hooks fire before every wave.
- Turn the blind audit and the comparison into repo scripts without machine-specific paths. They're in `.cursor/hooks/` and uncommitted for now.
- The credential-hiding change to each worktree's `pixi.toml` is clumsy. A `blind` pixi environment or task with the same variables would be cleaner.
- The model worked well. Grok 4.7 medium found licences the curators missed, stopped when blocked as told, and explained every call. Its mistakes all came from limits in the skill and tools listed above.

## Priority order

1. Make `imgnet` fail loudly when a tar listing is incomplete (correctness).
2. Per-group ROI legends and body part from a placeholder (unblocks MedicalDecathlon at parity).
3. Skill fixes 1 to 5 (cheap, and they remove the inconsistencies seen here).
4. A duplicate-key policy for metadata, and wildcards that don't become columns.
5. A more robust spot check and a `compare` command.
6. Split zips, GitHub pinning and tar speed in `imgnet`.
7. Re-resolve published archive paths, then publish the corrected collections after review.
