"""Render a review of one NIfTI index and spot-check file headers."""

from __future__ import annotations

import random
import shutil
import statistics
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath
from urllib.parse import urlparse

import pandas as pd
import pyarrow.parquet as pq
from imgnet.utils.archive import TAR_EXTENSIONS, RemoteArchive

from imgindex.nifti.build import BuildResult, MetadataJoinNote
from imgindex.nifti.config import (
    CollectionConfig,
    Metadata,
    RoiLabelsFile,
    metadata_tables,
)
from imgindex.nifti.listing import Listing

_EXAMPLE_LIMIT = 10
_UNMATCHED_LIMIT = 20


@dataclass(frozen=True)
class SpotCheck:
    """Header reads for a random sample of indexed files.

    ``checks`` holds ``(member, kind, ok, detail)``. ``kind`` is ``scan`` or
    ``mask``. ``detail`` is size×spacing when ``ok`` is true, with a nibabel
    note when SimpleITK refused the file. Otherwise it is that file's error.
    """

    checks: list[tuple[str, str, bool, str]]


def render_report(
    cfg: CollectionConfig,
    listing: Listing,
    result: BuildResult | None,
    *,
    published_dir: Path | None,
    spotcheck: SpotCheck | None,
    error: str | None = None,
) -> str:
    """Render the review as Markdown.

    When ``error`` is set, the failure is placed first and only the sections
    that can be filled from the remaining inputs are included.
    """
    parts = [_title(cfg, listing)]
    if error is not None:
        parts.append(_error_section(error))
    parts.append(_source_section(cfg, listing))
    if result is not None:
        parts.append(_counts_section(cfg, result.index))
        parts.append(_matching_section(cfg, listing, result))
        parts.append(_linkage_section(cfg, result.index))
        parts.append(_metadata_section(cfg, result))
    parts.append(_published_section(cfg, result, published_dir))
    if spotcheck is not None:
        parts.append(_spot_section(spotcheck))
    body = "\n\n".join(part.strip("\n") for part in parts if part.strip())
    return body + "\n"


def write_report(
    text: str,
    cfg: CollectionConfig,
    reviews_dir: str | Path = Path("reviews"),
) -> Path:
    """Write ``reviews/<name>.md`` and return its path."""
    directory = Path(reviews_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{cfg.name}.md"
    payload = text if text.endswith("\n") else text + "\n"
    path.write_text(payload, encoding="utf-8")
    return path


def run_spotcheck(
    cfg: CollectionConfig,
    result: BuildResult,
    build_dir: str | Path,
    n_scans: int = 3,
    n_masks: int = 3,
    seed: int = 0,
) -> SpotCheck:
    """Download a seeded sample of files and read each NIfTI header.

    Candidates of each ``file_type`` are sorted before sampling so the seed
    does not depend on row order. One bad file does not stop the rest.
    """
    rng = random.Random(seed)
    chosen: list[tuple[str, str]] = []
    for kind, count in (("scan", n_scans), ("mask", n_masks)):
        paths = sorted(_filepaths(result.index, kind))
        if count <= 0 or not paths:
            continue
        for member in rng.sample(paths, min(count, len(paths))):
            chosen.append((member, kind))

    downloader = cfg.source_obj.get_downloader()
    destination = Path(build_dir) / "spotcheck"
    # Start empty: a file left by an earlier run must never stand in for a
    # download that failed in this one.
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    # A tar download streams the whole archive, so members of one tar share a
    # call. Everything else is fetched on its own: one timed-out archive must
    # not mark files from a different call as failed. Each call writes into
    # its own folder, so a member is only matched to a file its call produced.
    download_errors: dict[str, Exception] = {}
    located: dict[str, Path | None] = {}
    tar_keys = _tar_keys(cfg.source_obj)
    single_tar = _is_single_tar_source(cfg.source_obj)
    members = [member for member, _kind in chosen]
    groups = _download_groups(members, tar_keys, single_tar=single_tar)
    for number, group in enumerate(groups):
        call_dir = destination / f"{number:02d}"
        call_dir.mkdir()
        try:
            downloader.download(call_dir, instance_ids=group)
        except Exception as exc:  # noqa: BLE001 — one call must not fail the others
            for member in group:
                download_errors[member] = exc
        located.update(_locate_group(call_dir, group))
    checks = [
        _check_member(located.get(member), member, kind, download_errors.get(member))
        for member, kind in chosen
    ]
    checks.sort(key=lambda item: (0 if item[1] == "scan" else 1, item[0]))
    return SpotCheck(checks=checks)


def _download_groups(
    members: list[str],
    tar_keys: list[str],
    *,
    single_tar: bool,
) -> list[list[str]]:
    """Split members into one call each, except files that share a tar."""
    groups: list[list[str]] = []
    index_by_key: dict[str, int] = {}
    for member in members:
        key = _tar_group_key(member, tar_keys, single_tar=single_tar)
        if key is None:
            groups.append([member])
            continue
        existing = index_by_key.get(key)
        if existing is None:
            index_by_key[key] = len(groups)
            groups.append([member])
        else:
            groups[existing].append(member)
    return groups


def _tar_group_key(
    member: str,
    tar_keys: list[str],
    *,
    single_tar: bool,
) -> str | None:
    """Return the tar this member belongs to, or None when it is fetched alone.

    ``single_tar`` is a source whose only URL is one tarball, so every member
    comes out of that archive even when the id has no archive prefix.
    """
    parts = PurePosixPath(member).parts
    for index, part in enumerate(parts):
        extension = RemoteArchive.archive_extension_from(part)
        if extension in TAR_EXTENSIONS:
            return "/".join(parts[: index + 1])

    matches = [key for key in tar_keys if member == key or member.startswith(key + "/")]
    if matches:
        return max(matches, key=len)
    if single_tar:
        return tar_keys[0] if tar_keys else "tar"
    return None


def _source_leaves(source: object) -> list[object]:
    if getattr(source, "source", None) == "composite":
        return list(getattr(source, "sources", []))
    return [source]


def _tar_keys(source: object) -> list[str]:
    """Archive filename and extensionless stem for each tar URL in the source."""
    keys: list[str] = []
    for leaf in _source_leaves(source):
        url = getattr(leaf, "url", None)
        if not isinstance(url, str):
            continue
        name = PurePosixPath(urlparse(url).path).name
        if RemoteArchive.archive_extension_from(name) not in TAR_EXTENSIONS:
            continue
        keys.append(name)
        keys.append(RemoteArchive.archive_stem(name))
    return keys


def _is_single_tar_source(source: object) -> bool:
    if getattr(source, "source", None) == "composite":
        return False
    keys = _tar_keys(source)
    return bool(keys)


def _title(cfg: CollectionConfig, listing: Listing) -> str:
    return (
        f"# Review: {cfg.name}\n\n"
        f"Listed {listing.listed_at}; "
        f"members_sha256 {listing.sha256[:12]}; "
        f"{len(listing.members)} members.\n\n"
    )


def _error_section(error: str) -> str:
    return "## Build failed\n\n" + _fence(error.strip("\n")) + "\n\n"


def _source_section(cfg: CollectionConfig, listing: Listing) -> str:
    lines = ["## Source and licence", ""]
    if listing.pins:
        for pin in listing.pins:
            fields = ", ".join(f"{key}={_plain(pin[key])}" for key in sorted(pin))
            lines.append(f"- {fields}")
    else:
        lines.append("- no pins")
    lines.append("")
    licence = cfg.licence
    if licence.spdx:
        lines.append(f"- Licence: {licence.spdx}")
    else:
        lines.append(f"- Licence: none ({_plain(licence.note)})")
    lines.append(f"- Evidence URL: {_plain(licence.evidence_url)}")
    lines.append(f"- Checked on: {licence.checked_on.isoformat()}")
    lines.append(f"- Citation: {_plain(cfg.citation)}")
    lines.append(f"- Category: {cfg.category}")
    lines.append(f"- Homepage: {_plain(cfg.homepage)}")
    if cfg.patient_id is None:
        lines.append("- PatientID: not mapped")
    else:
        lines.append(
            f"- PatientID: from {_plain(cfg.patient_id.column)} "
            f"({_plain(cfg.patient_id.evidence)})"
        )
    lines.append("")
    return "\n".join(lines)


def _counts_section(cfg: CollectionConfig, index: pd.DataFrame) -> str:
    lines = ["## Counts", ""]
    counts = _modality_counts(index)
    lines.append("| Modality | Rows |")
    lines.append("| --- | ---: |")
    for modality in sorted(counts):
        lines.append(f"| {_cell(modality)} | {counts[modality]} |")
    lines.append("")
    lines.append(f"Samples: {len(_sample_ids(index))}")
    if "PatientID" in index.columns:
        scans = index[index["file_type"].astype(str) == "scan"]
        lines.append(
            f"Patients: {scans['PatientID'].nunique()} "
            f"({int(scans['PatientID'].isna().sum())} scans without a PatientID)"
        )
    lines.append(f"Scans: {_kind_count(index, 'scan')}")
    lines.append(f"Masks: {_kind_count(index, 'mask')}")
    names = _roi_names(cfg, index)
    lines.append(f"Distinct ROI names: {len(names)}")
    lines.append("")
    lines.append("<details>")
    lines.append("<summary>ROI names</summary>")
    lines.append("")
    if names:
        lines.extend(f"- {name}" for name in names)
    else:
        lines.append("none")
    lines.append("")
    lines.append("</details>")
    lines.append("")
    return "\n".join(lines)


def _matching_section(
    cfg: CollectionConfig, listing: Listing, result: BuildResult
) -> str:
    lines = ["## Matching", ""]
    unmatched = sorted(str(member) for member in result.unmatched)
    lines.extend(
        _labeled_examples("Unmatched NIfTI members", unmatched, limit=_UNMATCHED_LIMIT)
    )
    lines.extend(
        _labeled_examples(
            "Files matched by both scan and mask patterns",
            sorted(result.pattern_overlaps),
            limit=_UNMATCHED_LIMIT,
        )
    )
    lines.append(f"Non-NIfTI members ignored: {result.non_nifti}")
    lines.append("")
    lines.append(f"Excluded: {len(result.excluded)}")
    if cfg.exclude:
        lines.append("")
        for rule in cfg.exclude:
            removed = sum(
                1 for member in listing.members if fnmatch(str(member), rule.glob)
            )
            reason = " ".join(rule.reason.split())
            lines.append(f"- `{rule.glob}` ({reason}): {removed}")
    lines.append("")
    return "\n".join(lines)


def _linkage_section(cfg: CollectionConfig, index: pd.DataFrame) -> str:
    scan_ids, mask_ids, counts = _linkage_facts(index)
    lines = ["## Linkage", ""]
    if cfg.patterns.mask is not None:
        lines.extend(
            _labeled_examples(
                "Scans with no mask",
                _paths_for(index, "scan", scan_ids - mask_ids),
                limit=_EXAMPLE_LIMIT,
            )
        )
    lines.extend(
        _labeled_examples(
            "Masks with no scan",
            _paths_for(index, "mask", mask_ids - scan_ids),
            limit=_EXAMPLE_LIMIT,
        )
    )
    lines.extend(_outlier_lines(counts))
    return "\n".join(lines)


def _metadata_section(cfg: CollectionConfig, result: BuildResult) -> str:
    tables = metadata_tables(cfg.metadata)
    if not tables:
        return ""
    notes = result.metadata_notes
    if len(notes) != len(tables):
        notes = [
            MetadataJoinNote(
                file=table.file,
                unmatched=result.metadata_unmatched if len(tables) == 1 else [],
                dropped_keys=[],
                scans_lost=0,
            )
            for table in tables
        ]
    blocks = [
        _one_metadata_block(
            table,
            result.index,
            note,
            heading=table.file if len(tables) > 1 else None,
        )
        for table, note in zip(tables, notes, strict=True)
    ]
    return "## Metadata join\n\n" + "\n".join(blocks)


def _one_metadata_block(
    meta: Metadata,
    index: pd.DataFrame,
    note: MetadataJoinNote,
    *,
    heading: str | None,
) -> str:
    renamed = [meta.rename.get(column, column) for column in meta.keep]
    matched, unmatched = _joined_key_sets(index, meta.join.index_col, renamed)
    examples = sorted({str(item) for item in note.unmatched})
    lines: list[str] = []
    if heading is not None:
        lines.append(f"### {heading}")
        lines.append("")
    lines.append(f"Index keys matched: {len(matched)}")
    lines.extend(
        _labeled_examples("Index keys unmatched", unmatched, limit=_EXAMPLE_LIMIT)
    )
    lines.extend(
        _labeled_examples(
            "Metadata keys with no index match",
            examples,
            limit=_EXAMPLE_LIMIT,
        )
    )
    if note.dropped_keys:
        lines.extend(
            _labeled_examples(
                "Dropped duplicate metadata keys",
                note.dropped_keys,
                limit=_EXAMPLE_LIMIT,
            )
        )
        lines.append(f"Scans that lost metadata: {note.scans_lost}")
        lines.append("")
    listed = ", ".join(renamed) if renamed else "none"
    lines.append(f"Joined columns: {listed}")
    lines.append("")
    return "\n".join(lines)


def _published_section(
    cfg: CollectionConfig,
    result: BuildResult | None,
    published_dir: Path | None,
) -> str:
    lines = ["## Compared with the published collection", ""]
    parquet_dir = _published_parquet(published_dir, cfg.name)
    if parquet_dir is None:
        lines.append(f"No published collection named {cfg.name}.")
        lines.append("")
        return "\n".join(lines)
    if result is None:
        lines.append(
            "Index was not built, so the published collection was not compared."
        )
        lines.append("")
        return "\n".join(lines)

    before = _read_published(parquet_dir)
    after = result.index
    before_counts = _modality_counts(before)
    after_counts = _modality_counts(after)
    lines.append("| Modality | Before | After |")
    lines.append("| --- | ---: | ---: |")
    for modality in sorted(set(before_counts) | set(after_counts)):
        lines.append(
            f"| {_cell(modality)} | {before_counts.get(modality, 0)} "
            f"| {after_counts.get(modality, 0)} |"
        )
    lines.append("")
    before_ids = _sample_ids(before)
    after_ids = _sample_ids(after)
    lines.append(f"Samples: {len(before_ids)} → {len(after_ids)}")
    lines.append("")
    lines.extend(
        _labeled_examples(
            "SampleIDs added",
            sorted(after_ids - before_ids),
            limit=_EXAMPLE_LIMIT,
        )
    )
    lines.extend(
        _labeled_examples(
            "SampleIDs removed",
            sorted(before_ids - after_ids),
            limit=_EXAMPLE_LIMIT,
        )
    )
    added_columns = sorted(set(map(str, after.columns)) - set(map(str, before.columns)))
    removed_columns = sorted(
        set(map(str, before.columns)) - set(map(str, after.columns))
    )
    lines.append(
        "Columns added: " + (", ".join(added_columns) if added_columns else "none")
    )
    lines.append(
        "Columns removed: "
        + (", ".join(removed_columns) if removed_columns else "none")
    )
    lines.append("")
    return "\n".join(lines)


def _spot_section(spotcheck: SpotCheck) -> str:
    lines = ["## Spot check", ""]
    if not spotcheck.checks:
        lines.append("No files checked.")
        lines.append("")
        return "\n".join(lines)
    lines.append("| Member | Kind | Result |")
    lines.append("| --- | --- | --- |")
    for member, kind, ok, detail in spotcheck.checks:
        result = f"ok {detail}" if ok else detail
        lines.append(f"| {_cell(member)} | {_cell(kind)} | {_cell(result)} |")
    lines.append("")
    return "\n".join(lines)


def _locate_group(call_dir: Path, group: list[str]) -> dict[str, Path | None]:
    """Match each member of one download call to the file that call wrote.

    A file at the member's path, or ending in it, wins. A basename match is
    only for downloaders that drop folders, and only when it is unambiguous:
    one member of the call has that basename and one written file has it.
    """
    files = sorted(path for path in call_dir.rglob("*") if path.is_file())
    relative = {path: path.relative_to(call_dir).as_posix() for path in files}
    owners = Counter(PurePosixPath(member).name for member in group)
    located: dict[str, Path | None] = {}
    for member in group:
        exact = [
            path
            for path, rel in relative.items()
            if rel == member or rel.endswith("/" + member)
        ]
        if exact:
            located[member] = min(exact, key=lambda path: len(relative[path]))
            continue
        name = PurePosixPath(member).name
        same_name = [path for path in files if path.name == name]
        unambiguous = owners[name] == 1 and len(same_name) == 1
        located[member] = same_name[0] if unambiguous else None
    return located


def _check_member(
    found: Path | None,
    member: str,
    kind: str,
    download_error: Exception | None,
) -> tuple[str, str, bool, str]:
    if found is None:
        if download_error is not None:
            return member, kind, False, _error_detail(download_error)
        return member, kind, False, "not downloaded"
    try:
        detail, note = _header_reading(found)
    except Exception as exc:  # noqa: BLE001 — one bad file must not stop the sample
        return member, kind, False, _error_detail(exc)
    if note:
        # SimpleITK refused the file; nibabel still read the header.
        return member, kind, True, f"(nibabel) {detail} ({note})"
    return member, kind, True, detail


def _header_reading(path: Path) -> tuple[str, str | None]:
    """Return geometry, and a note when only nibabel could read the file."""
    sitk_failure: Exception | None = None
    try:
        return _header_detail(path), None
    except Exception as exc:  # noqa: BLE001 — nibabel may still read it
        sitk_failure = exc
        note = f"SimpleITK: {_error_detail(exc)}"
    try:
        return _nibabel_header(path), note
    except Exception:  # noqa: BLE001 — report the SimpleITK error that refused the file
        assert sitk_failure is not None
        raise sitk_failure from None


def _nibabel_header(path: Path) -> str:
    import nibabel as nib

    image = nib.load(str(path))
    shape = tuple(int(dim) for dim in image.shape)
    zooms = image.header.get_zooms()
    spacing = tuple(float(zooms[index]) for index in range(len(shape)))
    return f"{_join_dims(shape)} × {_join_dims(spacing)}"


def _header_detail(path: Path) -> str:
    import SimpleITK as sitk

    reader = sitk.ImageFileReader()
    reader.SetFileName(str(path))
    reader.ReadImageInformation()
    size = _join_dims(reader.GetSize())
    spacing = _join_dims(reader.GetSpacing())
    return f"{size} × {spacing}"


def _error_detail(exc: Exception) -> str:
    message = " ".join(str(exc).split())
    if not message:
        return exc.__class__.__name__
    if message.startswith(exc.__class__.__name__):
        return message
    return f"{exc.__class__.__name__}: {message}"


def _join_dims(values: Iterable[object]) -> str:
    parts: list[str] = []
    for value in values:
        number = float(value)
        if number.is_integer():
            parts.append(str(int(number)))
        else:
            parts.append(format(number, "g"))
    return "×".join(parts)


def _outlier_lines(counts: dict[str, int]) -> list[str]:
    if not counts:
        return _labeled_examples(
            "Samples outside median ± 3·MAD", [], limit=_EXAMPLE_LIMIT
        )
    ordered = sorted(counts)
    values = [counts[sample] for sample in ordered]
    median = float(statistics.median(values))
    # A MAD of 0 means at least half the samples share the median count, so
    # median ± 3·MAD is a single point. List every count that is not that point.
    mad = float(statistics.median([abs(value - median) for value in values]))
    if mad == 0:
        flagged = [sample for sample in ordered if counts[sample] != median]
        title = (
            "Samples whose mask count differs from the median "
            f"(median {_format_stat(median)}, MAD 0)"
        )
    else:
        low = median - 3 * mad
        high = median + 3 * mad
        flagged = [
            sample
            for sample in ordered
            if counts[sample] < low or counts[sample] > high
        ]
        title = (
            "Samples outside median ± 3·MAD "
            f"(median {_format_stat(median)}, MAD {_format_stat(mad)})"
        )
    examples = [f"{sample}: {counts[sample]}" for sample in flagged]
    return _labeled_examples(title, examples, limit=_EXAMPLE_LIMIT)


def _linkage_facts(
    index: pd.DataFrame,
) -> tuple[set[str], set[str], dict[str, int]]:
    scan_ids: set[str] = set()
    mask_ids: set[str] = set()
    counts: dict[str, int] = {}
    if index.empty:
        return scan_ids, mask_ids, counts
    types = index["file_type"].astype(str)
    samples = index["SampleID"].map(_blank_to_none)
    for file_type, sample_id in zip(types, samples, strict=True):
        if sample_id is None:
            continue
        counts.setdefault(sample_id, 0)
        if file_type == "scan":
            scan_ids.add(sample_id)
        elif file_type == "mask":
            mask_ids.add(sample_id)
            counts[sample_id] += 1
    return scan_ids, mask_ids, counts


def _paths_for(index: pd.DataFrame, kind: str, sample_ids: set[str]) -> list[str]:
    if not sample_ids or index.empty:
        return []
    paths: list[str] = []
    types = index["file_type"].astype(str)
    samples = index["SampleID"].map(_blank_to_none)
    for filepath, file_type, sample_id in zip(
        index["filepath"], types, samples, strict=True
    ):
        if file_type == kind and sample_id in sample_ids:
            paths.append(str(filepath))
    return sorted(paths)


def _filepaths(index: pd.DataFrame, kind: str) -> list[str]:
    if index.empty or "file_type" not in index.columns:
        return []
    subset = index.loc[index["file_type"].astype(str) == kind, "filepath"]
    return [str(path) for path in subset.tolist()]


def _joined_key_sets(
    index: pd.DataFrame, index_col: str, columns: list[str]
) -> tuple[list[str], list[str]]:
    if index.empty or index_col not in index.columns:
        return [], []
    matched: set[str] = set()
    seen: set[str] = set()
    records = index.to_dict(orient="records")
    for key, row in zip(index[index_col].map(_blank_to_none), records, strict=True):
        if key is None:
            continue
        seen.add(key)
        if not columns or any(not _is_missing(row.get(column)) for column in columns):
            matched.add(key)
    return sorted(matched), sorted(seen - matched)


def _roi_names(cfg: CollectionConfig, index: pd.DataFrame) -> list[str]:
    if "ROINames" not in index.columns:
        return []
    split = isinstance(cfg.roi_names, RoiLabelsFile)
    names: set[str] = set()
    for value in index["ROINames"].map(_blank_to_none):
        if value is None:
            continue
        if split:
            names.update(part.strip() for part in value.split(", ") if part.strip())
        else:
            names.add(value)
    return sorted(names)


def _modality_counts(index: pd.DataFrame) -> dict[str, int]:
    if index.empty or "Modality" not in index.columns:
        return {}
    counts: dict[str, int] = {}
    for value in index["Modality"].map(_blank_to_none):
        if value is None:
            continue
        counts[value] = counts.get(value, 0) + 1
    return counts


def _sample_ids(index: pd.DataFrame) -> set[str]:
    if index.empty or "SampleID" not in index.columns:
        return set()
    return {
        value for value in index["SampleID"].map(_blank_to_none) if value is not None
    }


def _kind_count(index: pd.DataFrame, kind: str) -> int:
    if index.empty or "file_type" not in index.columns:
        return 0
    return int((index["file_type"].astype(str) == kind).sum())


def _published_parquet(published_dir: Path | None, name: str) -> Path | None:
    if published_dir is None:
        return None
    parquet_dir = Path(published_dir) / name / "parquet"
    if not parquet_dir.exists():
        return None
    return parquet_dir


def _read_published(parquet_dir: Path) -> pd.DataFrame:
    frame = pq.read_table(parquet_dir).to_pandas()
    if "Modality" in frame.columns:
        frame = frame.copy()
        frame["Modality"] = frame["Modality"].astype(str)
    return frame


def _labeled_examples(title: str, examples: list[str], *, limit: int) -> list[str]:
    lines = [f"{title}: {len(examples)}", ""]
    shown = examples[:limit]
    if shown:
        lines.append(_fence("\n".join(shown)))
        lines.append("")
        if len(examples) > limit:
            lines.append(f"showing {limit} of {len(examples)}")
            lines.append("")
    return lines


def _fence(text: str) -> str:
    marker = "```"
    while marker in text:
        marker += "`"
    return f"{marker}\n{text}\n{marker}"


def _cell(value: object) -> str:
    return str(value).replace("\n", " ").replace("|", "\\|")


def _plain(value: object) -> str:
    if value is None:
        return "none"
    return str(value)


def _blank_to_none(value: object) -> str | None:
    if value is None:
        return None
    try:
        if bool(pd.isna(value)):
            return None
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return text or None


def _is_missing(value: object) -> bool:
    return _blank_to_none(value) is None


def _format_stat(value: float) -> str:
    return format(value, "g")
