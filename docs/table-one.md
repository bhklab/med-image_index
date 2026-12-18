# Table one

A table one is a cohort summary for one collection: how many patients and images or series, and the distribution of the variables that describe them. Demographics are summarised per patient when the index has a patient id. Acquisition variables are summarised per image (NIfTI) or per series (DICOM).

The numbers are computed by the build. Config files choose the variables, the parsers and the value maps. `build/` holds the reports and is not part of a release. Do not commit it. The commands do not write `indexed_datasets/` or the published index.

The workflow for writing a config is [`skills/table-one/SKILL.md`](../skills/table-one/SKILL.md). This page is the reference for the commands and the files.

The agent workflow that uses these commands is drawn in [workflows.md](workflows.md#make-a-table-1).

## Commands

Three pixi tasks, all of them `python -m imgindex.tableone`:

```bash
pixi run tableone-profile <Name> [--all] [--root PATH | --published] [--out PATH]
pixi run tableone <Name> [--all] [--root PATH | --published] [--out PATH] [--config PATH] [--allow-unmapped]
pixi run tableone-values <Column> [--all | <Name>...] [--root PATH | --published] [--out PATH] [--units-only] [--map NAME]
```

`--root` defaults to `indexed_datasets`. `--published` reads the published index (`$IMGNET_INDEX_DIR`, or `~/.local/share/med-imagenet/indexed_datasets` when that directory exists). Pass one of them. `--out` defaults to `build`.

`tableone-profile` writes a column profile and a draft config. It does not build the table. With `--all`, a collection that fails is one line on stderr and the run continues.

`tableone` builds the table from `collections/<Name>/tableone.yaml`, or for a DICOM collection from `tableone/dicom.yaml` merged with `collections/tcia/<Name>/tableone.yaml` when that file exists. `--config` uses that file instead. The process exits 1 when a strict map leaves values unmapped, unless `--allow-unmapped` is set. The unmapped list is written either way. With `--all`, each failed collection is one line, `<Name>: <ExceptionType>: <message>`, and the run continues. The same run writes `build/tableone/unmapped.tsv`.

`tableone-values` counts the distinct non-missing values of one column. Cells are stripped. Tokens in `NA_TOKENS` (`na`, `unknown`, empty, and the other placeholders in `imgindex.tableone.parse`) are missing and are not counted. The units table (images or series) is always counted. The patient table is counted as well when it has the column, unless `--units-only` is set. A NIfTI patient row is a rollup of that patient's images, so a value present on both tables is counted in both.

The command writes `build/tableone/values/<Column>.tsv`:

| column | meaning |
| --- | --- |
| `value` | stripped spelling |
| `count` | rows across the tables that were counted |
| `n_collections` | collections in which the value occurred |
| `collections` | the first five collection names, alphabetical, joined with `;` |
| `maps_to` | present only with `--map`. The canonical label, or empty when the shared map does not cover the spelling |

Rows are sorted by count, descending. The command prints the path, the number of distinct values, and, when `--map` is set, how many of those values are unmapped. `--map` names a file in `tableone/maps` and uses the same case-insensitive lookup as the build. The map's `unmapped` policy is not applied: an empty `maps_to` means the spelling is absent from the file.

## Config

A NIfTI config is `collections/<Name>/tableone.yaml`. The shared DICOM config is `tableone/dicom.yaml`. Both are a `TableOneConfig`.

### TableOneConfig

| field | meaning |
| --- | --- |
| `collection` | Collection name. Optional in the file. The build sets it to the collection it is reading, which lets the shared DICOM config omit it. |
| `unit` | `patient`, `image` or `series`. What one row of the collection is. NIfTI configs use `image`. The shared DICOM config uses `series`. |
| `groupby` | Column name, or omit. Applied only to the unit table, and only when that column is present there and is not itself a summarised column. Otherwise the table is not grouped and the report says why. |
| `variables` | Columns to summarise, in order. |
| `exclude` | Map of source column to a short reason. Excluded columns are not summarised. The profile draft lists a reason for every column it did not keep. |

### Variable

| field | meaning |
| --- | --- |
| `source` | Column name in the index table. |
| `as` | Name in the summary, and the name checked against `tableone/variables.yaml`. A name that is not listed there is a warning, not a failure. |
| `type` | `categorical` or `continuous`. |
| `parse` | `dicom_age`, `float` or `str`, or omit. `dicom_age` reads a DICOM age string (`061Y`) or a plain number as years. `float` reads a number stored as text. Unparseable cells become missing. |
| `map` | An inline map of raw spelling to canonical label, or the stem of a file in `tableone/maps` (`sex`, `manufacturer`). Omit to keep the parsed text. Matching ignores case and surrounding whitespace. |
| `level` | `patient` or `unit`. Default `unit`. Patient variables use the patient table when the collection has one, and the unit table otherwise. The report says when that fallback happens. |
| `nonnormal` | Default false. A continuous variable with `nonnormal: true` is summarised as median and interquartile range. Otherwise it is mean and standard deviation. Volumes, doses and slice thickness are nonnormal. |
| `modalities` | Modalities for which the value is meaningful (`[CT]` for kVp). Other modalities become missing, not a category and not zero. When the table has no `Modality` column the variable is entirely missing. |
| `optional` | Default false. When true, a source column that is absent is skipped. Otherwise a missing source column fails the build. The shared DICOM config marks its variables optional because not every collection has every tag. |

### Shared map

`tableone/maps/<name>.yaml`:

```yaml
description: Scanner manufacturer, with spelling variants of the same vendor collapsed.
values:                 # canonical label -> raw spellings
  Siemens: [SIEMENS, Siemens, Siemens Healthineers]
unmapped: keep          # error | keep | other
```

The canonical label is itself a spelling of that label. Missing tokens are never categories and are never unmapped.

`unmapped` says what a spelling outside the map becomes:

- `error` leaves the raw spelling in the table, lists it in `unmapped.txt`, and the build exits 1 unless `--allow-unmapped` was set. An inline map always uses `error`.
- `keep` leaves the raw spelling in the table and does not list it. Use `tableone-values --map` to see which spellings have an empty `maps_to`.
- `other` replaces the spelling with `Other` and does not list it.

### DICOM override

`collections/tcia/<Name>/tableone.yaml` is not a full config. The build reads three fields and ignores the rest:

The names below illustrate the file. A real override should name that collection's own reason.

```yaml
# The manufacturer tag on this collection is the anonymisation software,
# not the scanner. Drop it rather than teach the shared map one spelling.
drop: [Manufacturer]
groupby: BodyPartExamined    # replaces the shared groupby when set to a column
variables:
  - source: ClinicalTrialSiteID
    as: Site
    type: categorical
    level: unit
```

`drop` is a list of `as` names to remove from the shared config. A variable in `variables` replaces a shared variable with the same `as`, or is appended when the name is new. `groupby` replaces the shared groupby when it is a column name. Omitting `groupby`, or setting it null, keeps the shared one.

### Canonical names

`tableone/variables.yaml` is a list of `{name, type, level, description}`. `type` is `categorical` or `continuous`. `level` is `patient` or `unit`. Every entry needs a description. The build warns when a variable's `as` is not in this list.

## Where the output goes

| path | what |
| --- | --- |
| `build/<Name>/tableone/profile.json` | column profile |
| `build/<Name>/tableone/draft.yaml` | draft config from the profile |
| `build/<Name>/tableone/tableone.md` | the table to review, with the counts header and warnings |
| `build/<Name>/tableone/tableone.html` | the same report as HTML |
| `build/<Name>/tableone/tableone_patients.csv` | patient section, when there is one |
| `build/<Name>/tableone/tableone_units.csv` | unit section, when there is one |
| `build/<Name>/tableone/unmapped.txt` | unmapped values for that collection (`variable`, `value`, `count`) |
| `build/tableone/unmapped.tsv` | `--all` only. `variable`, `value`, `count`, `collections` |
| `build/tableone/values/<Column>.tsv` | distinct values from `tableone-values` |

`build/` is git-ignored and is not released.

## jarvais

Column types in the draft can come from jarvais. It is used for that classification only, and only when it is installed. The `tableone` pixi environment has it:

```bash
pixi run -e tableone tableone-profile <Name>
```

jarvais labels a column categorical, continuous, date or boolean. The draft then keeps, parses or excludes it. The built table does not import jarvais. Its numbers come from the `tableone` package, which is in the default environment. A profile run without jarvais uses a small heuristic instead: numeric columns are continuous, and short string columns are categorical. The draft is still written.
