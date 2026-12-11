---
name: table-one
description: "Write or update the Table 1 (cohort summary) for a collection in the Med-ImageNet index, NIfTI or DICOM, by writing a table-one config and value maps and running the build. Use when asked to make, fix or review a table one / cohort table / demographics table for a dataset in med-image_index."
---

# Table one for a collection

You write YAML and run the build. The code computes every number in the table. A person reviews the markdown. You never publish.

The workflow below is drawn in [docs/workflows.md](../../docs/workflows.md). If you change the steps here, update that diagram too.

## What you do, and what the code does

The code computes every count, mean, median and missing percentage. You only write YAML and review the output:

- `collections/<Name>/tableone.yaml` for a NIfTI collection
- `collections/tcia/<Name>/tableone.yaml` when one DICOM collection needs an override
- `tableone/maps/*.yaml` for spellings shared across collections
- `tableone/variables.yaml` when you need a new canonical name

Never hand-edit `build/`. If a number looks wrong, change the YAML and re-run.

## Hard rules

- **Never push, upload or open a PR on the Hugging Face index** (`bhklab2026/med-image-index`). Built indexes stay local in `indexed_datasets/` (git-ignored).
- **Never run `pixi run release --confirm`.** That publishes the index. `pixi run release` is a dry run.
- **Never run `pixi run index-tcia` without `--dry-run`.** That downloads series from NBIA and writes the TCIA index.
- **Never run `scripts/monthly_tcia_update.sh`.** It indexes TCIA and then runs `pixi run release --confirm`.
- **Never write to `indexed_datasets/` or the published index directory.** Table one reads the index. It does not rebuild it.
- **Don't edit `src/imgindex/` to make a collection pass.** If a column or a parser is missing, stop and report what's missing.
- **Never invent a value.** Every map entry is a spelling that occurs in the data (check with `pixi run tableone-values`). Every relabel is supported by the source (data dictionary, paper, dataset card) or is an unambiguous spelling variant. `SIEMENS` and `Siemens` are the same vendor. A code you have not seen defined is not a category.
- **`as` names come from `tableone/variables.yaml` when one fits.** Add a new canonical name there, with a description, only when none fits.

## Setup

```bash
pixi install
pixi run test          # should pass before you start
```

DICOM collections are read from the published index. Pass `--published` on every table-one command for them. NIfTI collections are read from `indexed_datasets/` (the default root).

## Workflow: NIfTI collection

### 1. Profile

```bash
pixi run tableone-profile <Name>
```

Read:

- `build/<Name>/tableone/profile.json` and `build/<Name>/tableone/draft.yaml`
- `indexed_datasets/<Name>/provenance.json` and `source.json`
- `collections/<Name>/collection.yaml` — its `metadata` section says where each column came from

The draft is a starting point. Copy the parts you keep into `collections/<Name>/tableone.yaml`. Do not commit the draft.

### 2. Decide the unit

`unit` is `image`. Patient variables (`level: patient`) need a real patient table. If the collection has no `PatientID`, say in the final message that patient variables are counted per image.

### 3. Choose variables

Include demographics (Age, Sex, Weight), acquisition (Manufacturer, ScannerModel, Modality, ContrastPhase, SliceThickness, and other acquisition columns that vary), dataset structure (Split, Site, Task), and clinical variables only when they describe the cohort (stage, histology, malignancy).

Exclude ids, paths, free text, dates, and per-lesion measurements unless one is clearly a cohort descriptor. Exclude anything near-constant. Put every excluded column in `exclude` with a reason.

### 4. Parsers

Use `dicom_age` for `061Y` and for plain numbers in an age column. Use `float` for other numbers stored as text. Set `nonnormal: true` for skewed measures (volumes, doses, slice thickness). Age is usually fine either way.

### 5. Maps

Use a shared map (`sex`, `manufacturer`, and the other files in `tableone/maps`) for a variable that means the same thing across collections. Use an inline map for collection-specific codes. Map `0` / `1` to Benign / Malignant only when a source says so.

### 6. Build, and clear unmapped values

```bash
pixi run tableone <Name>
```

Fix every line of `build/<Name>/tableone/unmapped.txt` by adding a map entry. For a shared map with `unmapped: keep`, decide whether the spelling deserves an entry. `keep` leaves the raw spelling in the table and does not list it in `unmapped.txt`. See those spellings with:

```bash
pixi run tableone-values <Column> <Name> --map <name>
```

An empty `maps_to` cell is a spelling the map does not cover. Add an entry only for a spelling that occurs in that file.

### 7. Review

Open `build/<Name>/tableone/tableone.md` and work through the checklist below. Change the YAML and re-run until it is clean.

## Workflow: DICOM collections

DICOM collections share `tableone/dicom.yaml`. A `source` in a DICOM config is a DICOM keyword; one that is almost a keyword (`Radiopharmaceutcal`) is an error that names the keyword. Curate the shared maps across all collections at once.

```bash
pixi run tableone --all --published --allow-unmapped
pixi run tableone-values Manufacturer --all --published --map manufacturer
```

Read `build/tableone/unmapped.tsv` and the values dumps for the shared variables (`build/tableone/values/<Column>.tsv`). `unmapped.tsv` lists values a strict map rejected. A map with `unmapped: keep` is reviewed from the values dump, where `maps_to` is empty for a spelling the map does not cover.

Write `collections/tcia/<Name>/tableone.yaml` only when a collection needs something the shared config cannot give (a variable to drop, a collection-specific variable). Explain why in a YAML comment. The override may set `drop` (canonical names to remove), `variables` (replace a variable with the same `as`, or append one), and `groupby`.

## Curating a shared map

Merge only spellings of the same thing (`SIEMENS`, `Siemens Healthineers` to Siemens). Do not merge distinct companies or acquisitions. Toshiba and Canon stay apart. GE and a GE subsidiary stay apart unless they are the same imaging business. Keep a vendor's research-lab or software name out of a scanner vendor unless the data shows it is on scanner series.

Values that are software or toolkits rather than scanners (`pydicom-seg`, `3D Slicer Community`, `QIICR`) map to `Software`. Placeholders (`Unknown manufacturer`) map to `Unknown`.

Once a shared map covers the values in the index, switch its `unmapped` policy from `keep` to `error` so a new spelling fails the build instead of appearing raw.

## Review checklist

- `n` matches the counts header.
- Ages fall within 0–110, and the median is plausible for the cohort.
- Sex categories are only Male, Female, Other, or Unknown.
- No category is really a code or an id.
- No variable with more than 30% missing, unless the markdown notes why.
- No leftover raw spelling sits next to its canonical form.
- Grouped columns make sense.
- Warnings in the markdown are understood.

## Final message

Report:

- what was built (collections, sections, variables)
- maps changed, and the entries added
- decisions, with the evidence (URLs or file paths)
- anything left unmapped or uncertain
- the paths of the markdown files to review
