# NIfTI collections

A NIfTI collection is indexed from the source's remote file listing. The images stay where they are. The indexer reads zip tables of contents with HTTP range requests, and Hugging Face repositories through the API, then matches paths against the config. It downloads only the small files named in the config (a metadata table, a labels file) and, unless you pass `--no-spotcheck`, six files whose headers it checks.

## Config

Each collection is one file, `collections/<Name>/collection.yaml`. `<Name>` is the collection's name in the index. The config reference, including source types, patterns, modality rules and metadata joins, is [`skills/index-nifti-collection/SKILL.md`](../skills/index-nifti-collection/SKILL.md).

`roi_names.labels_file` may contain placeholders such as `{Task}/dataset.json`. Each mask resolves that path from its own placeholder values, and each distinct file is fetched once. The label object may map ids to names or names to ids; names are written in id order.

`body_part` is a DICOM Body Part Examined defined term (PS3.16 Annex L), `null`, or a regex map on a pattern placeholder or a renamed metadata column. The first full match wins. A value that matches nothing is an error, and the message lists the map.

`metadata` is one table or a list of tables joined in order. `duplicates: drop` removes every row whose join key is duplicated and the review lists those keys and how many scans lost metadata; the default `error` fails the build. JSON tables may set `records` to a dotted path of the list of records. Nested objects become dotted column names.

`{_}` in a pattern matches one path segment, or part of one, and may be repeated. It does not become a column and it is not part of `SampleID`. A file that matches both the scan pattern and the mask pattern is indexed as a mask, and the review counts and lists those files.

## Build

```bash
pixi run index-nifti <Name> --no-spotcheck
```

The first run caches the file listing in `build/<Name>/members.txt`. Later runs reuse that cache. Pass `--relist` when the source itself has changed. If an archive in the source cannot be listed, the run stops and names it, and nothing is cached.

When the patterns match the listing, run once more so the six spot-check files are fetched and read:

```bash
pixi run index-nifti <Name>
```

## What you get

The build writes `indexed_datasets/<Name>/` (`source.json`, Parquet, `provenance.json`) and a review report, `reviews/<Name>.md`. The index directory is git-ignored. The report lists unmatched files, scans without masks, masks without scans, and, when a published collection already exists, how the new rows differ. A person reviews that report before anything is published. See [index format](index-format.md) and [releasing](releasing.md).
