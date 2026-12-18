# TCIA collections

DICOM collections are crawled from [NBIA](https://imaging.nci.nih.gov/) metadata, the public API of The Cancer Imaging Archive. There is no per-collection config. The crawler asks NBIA for the public collection names, then for series updated since a given date.

For CT, PT and MR, it fetches the series DICOM tags and writes a header file from those tags. For every other modality it downloads the series. An imgtools DICOM crawler reads those files. The rows are validated as a DICOM index and written as Parquet (see [index format](index-format.md)). When the collection is already in the local index, the new rows are concatenated with the previous ones and de-duplicated on `SeriesInstanceUID`.

The update is monthly. `scripts/monthly_tcia_update.sh` takes the date one calendar month before today (clamped to the last day of that month), runs `pixi run index-tcia --since` that date, and then `pixi run release --confirm`. Releases stay a separate, reviewed step ([releasing](releasing.md)).

```bash
pixi run index-tcia --since dd/mm/yyyy --dry-run   # summary only
pixi run index-tcia --since dd/mm/yyyy             # download, crawl, write Parquet
```

`--dry-run` prints the new and updated collections and does not download series or write the index.
