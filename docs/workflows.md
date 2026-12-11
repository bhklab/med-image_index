---
hide:
  - toc
---

# Agent workflows

Two agent skills live in this repository:

- [`skills/index-nifti-collection`](../skills/index-nifti-collection/SKILL.md) adds a NIfTI collection to the index.
- [`skills/table-one`](../skills/table-one/SKILL.md) writes the Table 1 (cohort summary) for a collection.

An interactive version, where clicking a step shows what it does and what each command reads, writes and fetches, is [`workflows.html`](workflows.html). It's the *Interactive* page on the docs site; from a clone, `xdg-open docs/workflows.html`. GitHub itself shows HTML files as source.

The diagrams below show who does each step. GitHub draws them from the Mermaid text in this file; edit the text to change them. The skills are the source of truth: when a skill changes, update its diagram in the same commit.

| Colour | Who |
| --- | --- |
| Blue | The agent: reads sources, writes YAML |
| Grey | Code: a `pixi run` command |
| Green | A person: reviews and decides |
| Yellow | Files written |

## How the two fit together

```mermaid
flowchart LR
    src(["Public source<br/>Zenodo, HF, HTTP, S3"])
    nbia(["TCIA / NBIA"])
    idx["index-nifti-collection skill"]
    crawl["pixi run index-tcia<br/>(maintainers only)"]
    local[("indexed_datasets/<br/>local NIfTI builds")]
    rel{{"Person reviews,<br/>then releases"}}
    pub[("Published index<br/>bhklab2026/med-image-index")]
    t1["table-one skill"]
    out[("build/&lt;Name&gt;/tableone/<br/>tableone.md, .html, .csv")]

    src --> idx --> local --> rel --> pub
    nbia --> crawl --> rel
    local -- NIfTI --> t1
    pub -- DICOM --> t1
    t1 --> out

    classDef agent fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a
    classDef code fill:#f3f4f6,stroke:#4b5563,color:#111827
    classDef human fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef data fill:#fef9c3,stroke:#a16207,color:#713f12
    class idx,t1 agent
    class crawl code
    class rel human
    class local,pub,out data
```

Neither skill publishes. Releasing the index is a separate step a person takes ([releasing](releasing.md)).

## Index a NIfTI collection

<div class="diagram-scroll" markdown>

```mermaid
flowchart LR
    start(["Asked to index or re-index a collection"])
    s1["1 · Identify the source<br/>pinned version, licence + evidence URL,<br/>citation, modality, body part, category"]
    s2["2 · Write a first collection.yaml<br/>source, licence, guessed patterns"]
    list["pixi run index-nifti &lt;Name&gt; --no-spotcheck<br/>lists files remotely, no image downloads"]
    members[/"build/&lt;Name&gt;/members.txt"/]
    listok{"Listing<br/>succeeded?"}
    retry["Retry once"]
    stop1(["Stop and report what failed"])
    s3["3 · Write patterns, modality, body_part,<br/>roi_names, metadata, patient_id (only with evidence)"]
    build["pixi run index-nifti &lt;Name&gt; --no-spotcheck"]
    report[/"reviews/&lt;Name&gt;.md"/]
    clean{"4 · Report clean?<br/>unmatched files, scans without masks,<br/>mask counts, metadata join, diff vs published"}
    canfix{"Can the config<br/>express the fix?"}
    stop2(["Stop and report what the<br/>indexer is missing"])
    spot["pixi run index-nifti &lt;Name&gt;<br/>spot check: 3 scans + 3 masks"]
    spotok{"All six ok?"}
    out[/"indexed_datasets/&lt;Name&gt;/<br/>parquet, source.json, provenance.json"/]
    hand["5 · Commit collection.yaml + review on a branch<br/>final message: source, licence, counts, judgement calls"]
    person{{"Person reviews the report and<br/>decides whether to release"}}

    start --> s1 --> s2 --> list --> listok
    listok -- yes --> members --> s3
    listok -- no --> retry --> listok
    retry -. fails again .-> stop1
    s3 --> build --> report --> clean
    clean -- no --> canfix
    canfix -- yes --> s3
    canfix -- no --> stop2
    clean -- yes --> spot --> spotok
    spotok -- no --> s3
    spotok -- yes --> out --> hand --> person

    classDef agent fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a
    classDef code fill:#f3f4f6,stroke:#4b5563,color:#111827
    classDef human fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef data fill:#fef9c3,stroke:#a16207,color:#713f12
    classDef stop fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
    class s1,s2,s3,hand,retry agent
    class list,build,spot code
    class person human
    class members,report,out data
    class stop1,stop2 stop
```

</div>

A spot-check file that SimpleITK rejects but nibabel reads counts as ok; say so in the final message.

## Make a Table 1

<div class="diagram-scroll" markdown>

```mermaid
flowchart LR
    start(["Asked for a Table 1"])
    kind{"NIfTI or DICOM?"}

    subgraph nifti ["NIfTI · one config per collection"]
        direction LR
        prof["pixi run tableone-profile &lt;Name&gt;"]
        pfiles[/"profile.json + draft.yaml"/]
        read["Read the profile, provenance.json,<br/>source.json and collection.yaml"]
        cfg["Write collections/&lt;Name&gt;/tableone.yaml<br/>unit, variables, parsers, maps,<br/>every other column excluded with a reason"]
        nb["pixi run tableone &lt;Name&gt;"]
    end

    subgraph dicom ["DICOM · one shared config for all collections"]
        direction LR
        da["pixi run tableone --all --published --allow-unmapped"]
        dv["pixi run tableone-values &lt;Column&gt; --all --published --map &lt;m&gt;"]
        dfiles[/"build/tableone/unmapped.tsv<br/>build/tableone/values/*.tsv"/]
        curate["Curate tableone/maps/*.yaml across all collections<br/>switch a covered map from keep to error"]
        ovr["Override collections/tcia/&lt;Name&gt;/tableone.yaml<br/>only when the shared config can't fit"]
        db["pixi run tableone --all --published"]
    end

    unm{"Unmapped<br/>values?"}
    evid{"Spelling in the data, and<br/>relabel backed by a source?"}
    addmap["Add the map entry<br/>shared map or inline"]
    leave["Leave the raw value<br/>and report it"]
    md[/"build/&lt;Name&gt;/tableone/<br/>tableone.md, .html, .csv"/]
    review{"Review checklist passes?<br/>n, age range, sex labels,<br/>no codes or ids, missingness noted"}
    final["Final message: tables built, map entries added,<br/>decisions with evidence, open questions"]
    person{{"Person reviews the tables"}}

    start --> kind
    kind -- NIfTI --> prof --> pfiles --> read --> cfg --> nb --> unm
    kind -- DICOM --> da --> dv --> dfiles --> curate --> ovr --> db --> unm
    unm -- yes --> evid
    evid -- yes --> addmap
    evid -- no --> leave
    addmap --> unm
    leave --> md
    unm -- no --> md --> review
    review -- no --> cfg
    review -- "no (DICOM)" --> curate
    review -- yes --> final --> person

    classDef agent fill:#dbeafe,stroke:#1d4ed8,color:#1e3a8a
    classDef code fill:#f3f4f6,stroke:#4b5563,color:#111827
    classDef human fill:#dcfce7,stroke:#15803d,color:#14532d
    classDef data fill:#fef9c3,stroke:#a16207,color:#713f12
    class read,cfg,curate,ovr,addmap,leave,final agent
    class prof,nb,da,dv,db code
    class person human
    class pfiles,dfiles,md data
```

</div>

The code computes every number in a table. The agent only writes YAML and never edits `build/`. Outputs stay in `build/`, which is not committed or released.

## What each command does

Every grey box is one of these `pixi run` tasks (defined in `pixi.toml`). "Network" means the command contacts a remote host.

### Indexing

| Command | What it does | Reads | Writes | Network |
| --- | --- | --- | --- | --- |
| `pixi run index-nifti <Name> --no-spotcheck` | Lists the source's files remotely (zip tables of contents by HTTP range requests, Hugging Face through its API), matches them to the config's patterns, joins the metadata table, builds the rows, validates them and writes the index and a review report. Compares the result with the published collection when there is one. Images are never downloaded. | `collections/<Name>/collection.yaml`; the cached listing `build/<Name>/members.txt` if present | `build/<Name>/` (listing, fetched metadata), `indexed_datasets/<Name>/` (Parquet, `source.json`, `provenance.json`), `reviews/<Name>.md` | Lists the source; fetches only small named files such as a metadata CSV or `dataset.json` |
| `pixi run index-nifti <Name>` | The same, plus the spot check: downloads three scans and three masks and reads their headers (SimpleITK, falling back to nibabel). | as above | as above, plus the spot-check files under `build/<Name>/` | Also downloads the six spot-check files |
| `... --relist` | Ignores the cached listing and lists the source again. Use only when the source changed. | | | Lists again |
| `pixi run validate [Name ...]` | Checks local Parquet indexes against the index format: required columns, modality codes, unique ids, mask rows. | `indexed_datasets/` | nothing | no |
| `pixi run compare <Name>` | Compares a local collection with its published copy: rows by modality, samples, file paths, and files whose modality changed. | `indexed_datasets/<Name>/` and the published copy | nothing | no |
| `pixi run index-tcia --since dd/mm/yyyy --dry-run` | Asks NBIA which public series changed since the date and prints the new and updated collections. | NBIA | nothing | Queries NBIA |
| `pixi run index-tcia --since dd/mm/yyyy` | **Maintainers only; agents never run it.** Fetches DICOM tags (CT, MR, PT) or downloads series (other modalities), crawls them and writes the TCIA index. | NBIA | `data/tcia/index/` | Downloads from NBIA |
| `pixi run release` | Dry run: prints the plan for uploading the TCIA index to Hugging Face as a pull request. | `data/tcia/index/` | nothing | no |
| `pixi run release --confirm` | **Maintainers only; agents never run it.** Publishes: creates the branch and uploads the index to `bhklab2026/med-image-index`. | `data/tcia/index/` | the Hugging Face dataset | Uploads |

### Table 1

| Command | What it does | Reads | Writes | Network |
| --- | --- | --- | --- | --- |
| `pixi run tableone-profile <Name>` (`--all`, `--published`) | Loads a collection, drops mask rows, reduces it to one row per image (NIfTI) or per series (DICOM), plus a patient table when there is a `PatientID`. Profiles every column (type, missing %, distinct and top values, a hint such as identifier or date) and writes a first-guess config. | `indexed_datasets/<Name>/` or, with `--published`, the published index | `build/<Name>/tableone/profile.json`, `draft.yaml` | no |
| `pixi run tableone <Name>` (`--all`, `--published`) | Builds the table. Resolves the config (`collections/<Name>/tableone.yaml` for NIfTI; `tableone/dicom.yaml` plus any `collections/tcia/<Name>/` override for DICOM), parses values, applies the value maps, folds categories past 30, and runs `TableOne`. Fails if a strict map meets a value it doesn't cover, unless `--allow-unmapped`. | the index, the configs, `tableone/maps/*.yaml` | `build/<Name>/tableone/tableone.md`, `.html`, `tableone_patients.csv`, `tableone_units.csv`, `unmapped.txt` when needed; with `--all`, `build/tableone/unmapped.tsv` | no |
| `pixi run tableone-values <Column> --all` (`--published`, `--map <m>`, `--units-only`) | Counts every distinct value of one column across collections and, with `--map`, shows what each maps to. This is the evidence for writing map entries. | the index | `build/tableone/values/<Column>.tsv` | no |

### Checks

| Command | What it does |
| --- | --- |
| `pixi run test` | Runs the test suite (`pytest tests`) on small synthetic fixtures. |
| `pixi run lint` | `ruff check` and `ruff format --check` on `src` and `tests`. |
