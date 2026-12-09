"""Match, map, join and validate a NIfTI index from a member listing."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import pandas as pd
from imgtools.nifti.crawl.parse_niftis import parse_nifti_dir

from imgindex.model import validate_index
from imgindex.nifti.config import (
    BodyPartValues,
    CollectionConfig,
    Metadata,
    ModalityConstant,
    ModalityRanges,
    ModalityValues,
    RoiConstant,
    RoiLabelsFile,
    RoiPlaceholder,
    metadata_tables,
)
from imgindex.nifti.listing import Listing, fetch_member

_HELPER_COLUMNS = {"filepath", "file_type", "reference_id", "reference_scan"}
_PATIENT_ID_COLUMN = "PatientID"
_FRONT_COLUMNS = [
    "SampleID",
    "Modality",
    "file_type",
    "filepath",
    "BodyPartExamined",
    "ROINames",
    "Category",
    "Licence",
]
_STRING_COLUMNS = [
    "SampleID",
    "Modality",
    "filepath",
    "BodyPartExamined",
    "ROINames",
    "Category",
    "Licence",
]
_DUP_HINT = "The pattern must anchor on one form of the path (archive stem vs. not)."


class BuildError(Exception):
    """The listing could not be turned into a valid index."""

    def __init__(
        self,
        message: str,
        *,
        duplicates: pd.DataFrame | None = None,
        failure_cases: pd.DataFrame | None = None,
    ) -> None:
        super().__init__(message)
        self.duplicates = duplicates
        self.failure_cases = failure_cases


@dataclass(frozen=True)
class MetadataJoinNote:
    """One metadata table after the join.

    ``dropped_keys`` is empty unless ``duplicates`` is ``drop``.
    ``scans_lost`` counts scan rows whose join key was one of those keys.
    """

    file: str
    unmatched: list[str]
    dropped_keys: list[str]
    scans_lost: int


@dataclass
class BuildResult:
    index: pd.DataFrame
    unmatched: list[str]
    non_nifti: int
    excluded: list[str]
    duplicates: pd.DataFrame
    metadata_unmatched: list[str]
    metadata_notes: list[MetadataJoinNote] = field(default_factory=list)
    pattern_overlaps: list[str] = field(default_factory=list)


def build_index(
    cfg: CollectionConfig,
    listing: Listing,
    build_dir: str | Path,
) -> BuildResult:
    """Build a validated NIfTI index for one collection."""
    root = Path(build_dir)
    excluded, kept = _partition_excluded(listing.members, cfg)
    nifti_members = [member for member in kept if _is_nifti(member)]
    non_nifti = len(kept) - len(nifti_members)

    parsed = _parse(cfg, nifti_members, root)
    overlaps = _pattern_overlaps(cfg, nifti_members)
    index = parsed.index.copy()
    wildcard_columns = [
        column for column in index.columns if _is_wildcard_column(column)
    ]
    if wildcard_columns:
        index = index.drop(columns=wildcard_columns)
    unmatched = list(parsed.unmatched_files)
    placeholder_cols = [
        column for column in index.columns if column not in _HELPER_COLUMNS
    ]
    duplicates, duplicate_message = _find_duplicates(
        index, placeholder_cols, nifti_members
    )
    if duplicate_message is not None:
        raise BuildError(duplicate_message, duplicates=duplicates)

    index, placeholder_cols = _map_columns(index, cfg, root, placeholder_cols)
    index, metadata_unmatched, metadata_cols, metadata_notes = _join_metadata(
        index, cfg, root
    )
    index = _assign_body_part(index, cfg)
    index = _map_patient_id(index, cfg)
    index = _add_collection_columns(index, cfg)

    index = _order_columns(index, placeholder_cols, metadata_cols)
    index = _validate(index)
    index = _order_columns(index, placeholder_cols, metadata_cols)
    return BuildResult(
        index=index,
        unmatched=unmatched,
        non_nifti=non_nifti,
        excluded=excluded,
        duplicates=duplicates,
        metadata_unmatched=metadata_unmatched,
        metadata_notes=metadata_notes,
        pattern_overlaps=overlaps,
    )


def _partition_excluded(
    members: list[str], cfg: CollectionConfig
) -> tuple[list[str], list[str]]:
    excluded: list[str] = []
    kept: list[str] = []
    globs = [rule.glob for rule in cfg.exclude]
    for member in members:
        if any(fnmatch(member, pattern) for pattern in globs):
            excluded.append(member)
        else:
            kept.append(member)
    return excluded, kept


def _is_nifti(member: str) -> bool:
    lowered = member.lower()
    return lowered.endswith((".nii.gz", ".nii"))


def _parse(cfg: CollectionConfig, nifti_members: list[str], build_dir: Path) -> Any:
    if not nifti_members:
        raise BuildError("patterns: no NIfTI members left to match")
    scan_pattern, _scan_wild = _expand_wildcards(cfg.patterns.scan, "_wscan")
    mask_pattern = None
    if cfg.patterns.mask is not None:
        mask_pattern, _mask_wild = _expand_wildcards(cfg.patterns.mask, "_wmask")
    try:
        return parse_nifti_dir(
            nifti_dir=Path(cfg.name),
            scan_name_pattern=scan_pattern,
            mask_name_pattern=mask_pattern,
            output_dir=build_dir,
            dataset_name="crawl",
            force=True,
            deep=False,
            n_jobs=1,
            files=nifti_members,
        )
    except (FileNotFoundError, ValueError) as exc:
        raise BuildError(str(exc)) from exc


# `{_}` is a placeholder the parser would otherwise turn into a column.
# Scan and mask get different prefixes so a wildcard is never a shared key,
# and therefore never part of SampleID.
_WILDCARD_TOKEN = re.compile(r"\{_\}")
_WILDCARD_COLUMN = re.compile(r"_w(?:scan|mask)\d+")


def _expand_wildcards(pattern: str, prefix: str) -> tuple[str, list[str]]:
    names: list[str] = []

    def replace(match: re.Match[str]) -> str:
        name = f"{prefix}{len(names)}"
        names.append(name)
        return "{" + name + "}"

    return _WILDCARD_TOKEN.sub(replace, pattern), names


def _is_wildcard_column(column: str) -> bool:
    return _WILDCARD_COLUMN.fullmatch(column) is not None


def _pattern_overlaps(cfg: CollectionConfig, nifti_members: list[str]) -> list[str]:
    """Files the parser keeps as masks because both patterns matched."""
    if cfg.patterns.mask is None:
        return []
    scan_regex = _template_regex(cfg.patterns.scan)
    mask_regex = _template_regex(cfg.patterns.mask)
    return sorted(
        member
        for member in nifti_members
        if scan_regex.fullmatch(member) and mask_regex.fullmatch(member)
    )


def _template_regex(pattern: str) -> re.Pattern[str]:
    """Same `{Name}` / `{Name:d}` rules as the NIfTI parser, with `{_}` too."""
    expanded, _names = _expand_wildcards(pattern, "_w")
    parts = re.compile(r"\{(\w+)(?::(\w+))?\}").split(expanded)
    regex_parts: list[str] = []
    keys: list[str] = []
    for index, part in enumerate(parts):
        if index % 3 == 0:
            regex_parts.append(re.escape(part))
        elif index % 3 == 1:
            keys.append(part)
        else:
            capture = r"\d+" if part == "d" else "[^/]+"
            regex_parts.append(f"(?P<{keys[-1]}>{capture})")
    return re.compile("^" + "".join(regex_parts) + "$")


def _find_duplicates(
    index: pd.DataFrame,
    placeholder_cols: list[str],
    nifti_members: list[str],
) -> tuple[pd.DataFrame, str | None]:
    """Rows that share file_type and every placeholder value.

    HTTP and Dropbox archives list each file twice, with and without the
    archive stem. A pattern that matches only one form is fine; one that
    matches both yields rows with identical placeholder values.
    """
    keys = ["file_type", *placeholder_cols]
    if not placeholder_cols:
        keys.append("filepath")
    duplicated = index.duplicated(subset=keys, keep=False)
    duplicate_rows = index.loc[duplicated].copy()

    if duplicate_rows.empty:
        return index.iloc[0:0].copy(), None

    examples: list[str] = []
    for _, row in duplicate_rows.iterrows():
        rendered = ", ".join(
            f"{column}={row[column]!r}" for column in keys if column != "filepath"
        )
        examples.append(f"{row['filepath']} ({rendered})")
        if len(examples) >= 10:
            break
    lead = "Duplicate rows share file_type and placeholder values."
    body = "\n".join(f"- {example}" for example in examples)
    message = f"{lead} {_DUP_HINT}\nExamples:\n{body}"
    return duplicate_rows, message


def _map_columns(
    index: pd.DataFrame,
    cfg: CollectionConfig,
    build_dir: Path,
    placeholder_cols: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    frame = index.copy()
    frame["Modality"] = [_modality_for_row(row, cfg) for _, row in frame.iterrows()]
    frame, placeholder_cols = _assign_roi(frame, cfg, build_dir, placeholder_cols)
    frame["SampleID"] = _sample_ids(frame, cfg, placeholder_cols)
    drop = [
        column
        for column in ("reference_id", "reference_scan")
        if column in frame.columns
    ]
    if drop:
        frame = frame.drop(columns=drop)
    return frame, placeholder_cols


def _assign_body_part(frame: pd.DataFrame, cfg: CollectionConfig) -> pd.DataFrame:
    """Write BodyPartExamined after metadata rename, so a column rule can see it."""
    rule = cfg.body_part
    if not isinstance(rule, BodyPartValues):
        values: list[str | None] = [rule] * len(frame)
    else:
        source = rule.placeholder if rule.placeholder is not None else rule.column
        assert source is not None
        if source not in frame.columns:
            where = "placeholder" if rule.placeholder is not None else "column"
            raise BuildError(
                f"body_part.{where}: {source!r} is not a column in the index"
            )
        values = [_body_part_for_row(row, rule, source) for _, row in frame.iterrows()]
    frame = frame.copy()
    frame["BodyPartExamined"] = pd.Series(values, index=frame.index, dtype="object")
    return frame


def _body_part_for_row(row: pd.Series, rule: BodyPartValues, source: str) -> str:
    raw = row[source]
    text = "" if pd.isna(raw) else str(raw)
    filepath = str(row["filepath"])
    for pattern, body_part in rule.values.items():
        if re.fullmatch(pattern, text):
            return body_part
    listed = ", ".join(
        f"{pattern!r}: {body_part}" for pattern, body_part in rule.values.items()
    )
    raise BuildError(
        f"body_part: no rule matched file {filepath} ({source}={text!r}); "
        f"values: {listed}"
    )


def _modality_for_row(row: pd.Series, cfg: CollectionConfig) -> str:
    if row["file_type"] == "mask":
        return "SEG"
    if row["file_type"] != "scan":
        raise BuildError(
            f"file_type: unexpected value {row['file_type']!r} "
            f"for file {row['filepath']}"
        )
    rule = cfg.modality
    if isinstance(rule, ModalityConstant):
        return rule.constant
    raw = row[rule.placeholder]
    text = "" if pd.isna(raw) else str(raw)
    filepath = str(row["filepath"])
    if isinstance(rule, ModalityValues):
        for pattern, modality in rule.values.items():
            if re.fullmatch(pattern, text):
                return modality
        raise BuildError(
            f"modality: no rule matched file {filepath} ({rule.placeholder}={text!r})"
        )
    if isinstance(rule, ModalityRanges):
        try:
            number = float(text)
        except ValueError as exc:
            raise BuildError(
                f"modality: placeholder {rule.placeholder} value {text!r} "
                f"is not numeric for file {filepath}"
            ) from exc
        for interval in rule.ranges:
            upper_ok = interval.max is None or number <= interval.max
            if number >= interval.min and upper_ok:
                return interval.value
        raise BuildError(
            f"modality: no range matched file {filepath} ({rule.placeholder}={text!r})"
        )
    raise BuildError(f"modality: unsupported rule for file {filepath}")


def _assign_roi(
    frame: pd.DataFrame,
    cfg: CollectionConfig,
    build_dir: Path,
    placeholder_cols: list[str],
) -> tuple[pd.DataFrame, list[str]]:
    roi = pd.Series([None] * len(frame), index=frame.index, dtype="object")
    is_mask = frame["file_type"] == "mask"
    rule = cfg.roi_names
    if isinstance(rule, RoiPlaceholder):
        if rule.placeholder not in frame.columns:
            raise BuildError(
                f"roi_names.placeholder: {rule.placeholder!r} is not a "
                "column produced by patterns"
            )
        roi.loc[is_mask] = frame.loc[is_mask, rule.placeholder].map(
            lambda value: None if pd.isna(value) or value == "" else str(value)
        )
        frame = frame.copy()
        frame["ROINames"] = roi
        if rule.placeholder in {"ROIName", "ROINames"}:
            frame = frame.drop(columns=[rule.placeholder])
            placeholder_cols = [
                column for column in placeholder_cols if column != rule.placeholder
            ]
        return frame, placeholder_cols

    if isinstance(rule, RoiConstant):
        names = rule.constant
        roi.loc[is_mask] = names
    elif isinstance(rule, RoiLabelsFile):
        roi = _labels_for_rows(frame, roi, cfg, rule, build_dir)
    else:
        raise BuildError("roi_names: unsupported rule")
    frame = frame.copy()
    frame["ROINames"] = roi
    return frame, placeholder_cols


_PLACEHOLDER_TOKEN = re.compile(r"\{(\w+)(?::\w+)?\}")


def _labels_for_rows(
    frame: pd.DataFrame,
    roi: pd.Series,
    cfg: CollectionConfig,
    rule: RoiLabelsFile,
    build_dir: Path,
) -> pd.Series:
    """Resolve each mask's legend and join its names.

    Distinct resolved paths are fetched once. A labels file with no
    placeholders is one path for every mask, which is the previous behaviour.
    """
    texts: dict[str, str] = {}
    for idx in frame.index[frame["file_type"] == "mask"]:
        member_id = _resolve_template(
            rule.labels_file, frame.loc[idx], field="roi_names.labels_file"
        )
        if member_id not in texts:
            texts[member_id] = _labels_text(cfg, rule, build_dir, member_id)
        roi.loc[idx] = texts[member_id]
    return roi


def _resolve_template(template: str, row: pd.Series, *, field: str) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in row.index:
            raise BuildError(
                f"{field}: placeholder {name!r} is not a column for {row['filepath']}"
            )
        value = row[name]
        if pd.isna(value) or str(value) == "":
            raise BuildError(
                f"{field}: placeholder {name!r} is empty for {row['filepath']}"
            )
        return str(value)

    return _PLACEHOLDER_TOKEN.sub(replace, template)


def _labels_text(
    cfg: CollectionConfig,
    rule: RoiLabelsFile,
    build_dir: Path,
    member_id: str,
) -> str:
    path = fetch_member(cfg, member_id, build_dir / "fetched")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildError(
            f"roi_names.labels_file: {member_id} is not valid JSON"
        ) from exc
    if not isinstance(payload, dict) or rule.key not in payload:
        raise BuildError(
            f"roi_names.labels_file: key {rule.key!r} was not found in {member_id}"
        )
    labels = payload[rule.key]
    if not isinstance(labels, dict) or not labels:
        raise BuildError(
            f"roi_names.key: {rule.key!r} in {member_id} must be a non-empty object"
        )
    names = _ordered_label_names(labels, member_id, rule.key)
    excluded = set(rule.exclude)
    kept = [name for name in names if name not in excluded]
    return rule.sep.join(kept)


def _ordered_label_names(
    labels: dict[object, object], member_id: str, key: str
) -> list[str]:
    """Accept id->name and name->id maps. Order follows the numeric id."""
    values = list(labels.values())
    names_by_id: list[tuple[int, str]] = []
    if all(isinstance(value, str) for value in values):
        for label_id, name in labels.items():
            names_by_id.append((_label_id(label_id, member_id, key), str(name)))
    elif all(_is_label_id(value) for value in values):
        for name, label_id in labels.items():
            names_by_id.append((_label_id(label_id, member_id, key), str(name)))
    else:
        raise BuildError(
            f"roi_names.key: {key!r} in {member_id} must be id->name "
            "(values are names) or name->id (values are ids)"
        )
    names_by_id.sort(key=lambda item: item[0])
    return [name for _label, name in names_by_id]


def _is_label_id(value: object) -> bool:
    if isinstance(value, (bool, str)):
        return False
    return isinstance(value, (int, float))


def _label_id(value: object, member_id: str, key: str) -> int:
    if isinstance(value, bool) or (
        isinstance(value, float) and not float(value).is_integer()
    ):
        raise BuildError(
            f"roi_names.key: {key!r} in {member_id} has a non-integer id {value!r}"
        )
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise BuildError(
            f"roi_names.key: {key!r} in {member_id} has a non-integer id {value!r}"
        ) from exc


def _sample_ids(
    frame: pd.DataFrame,
    cfg: CollectionConfig,
    placeholder_cols: list[str],
) -> pd.Series:
    if cfg.patterns.mask is None:
        if not placeholder_cols:
            raise BuildError("patterns: no placeholder is available to build SampleID")
        pieces = frame[placeholder_cols].astype("string").fillna("")
        return pieces.agg("_".join, axis=1)
    if "reference_id" not in frame.columns:
        raise BuildError(
            "patterns: scan and mask share no placeholder, so SampleID "
            "cannot be taken from reference_id"
        )
    return frame["reference_id"].map(
        lambda value: pd.NA if pd.isna(value) else str(value)
    )


def _join_metadata(
    frame: pd.DataFrame,
    cfg: CollectionConfig,
    build_dir: Path,
) -> tuple[pd.DataFrame, list[str], list[str], list[MetadataJoinNote]]:
    tables = metadata_tables(cfg.metadata)
    if not tables:
        return frame, [], [], []

    unmatched: list[str] = []
    metadata_cols: list[str] = []
    notes: list[MetadataJoinNote] = []
    for meta_cfg in tables:
        frame, note, renamed_keep = _join_one_table(frame, cfg, build_dir, meta_cfg)
        unmatched.extend(key for key in note.unmatched if key not in unmatched)
        metadata_cols.extend(
            column for column in renamed_keep if column not in metadata_cols
        )
        notes.append(note)
    return frame, unmatched, metadata_cols, notes


def _join_one_table(
    frame: pd.DataFrame,
    cfg: CollectionConfig,
    build_dir: Path,
    meta_cfg: Metadata,
) -> tuple[pd.DataFrame, MetadataJoinNote, list[str]]:
    if meta_cfg.join.index_col not in frame.columns:
        raise BuildError(
            "metadata.join.index_col: "
            f"{meta_cfg.join.index_col!r} is not a column in the index"
        )
    path = fetch_member(cfg, meta_cfg.file, build_dir / "fetched")
    table = _read_table(path, meta_cfg)
    if meta_cfg.join.metadata_col not in table.columns:
        raise BuildError(
            "metadata.join.metadata_col: "
            f"{meta_cfg.join.metadata_col!r} is not a column in {meta_cfg.file}"
        )
    missing = [column for column in meta_cfg.keep if column not in table.columns]
    if missing:
        raise BuildError(f"metadata.keep: columns {missing} are not in {meta_cfg.file}")

    table = table.copy()
    original_keys = table[meta_cfg.join.metadata_col].map(_key_text)
    if meta_cfg.join.extract:
        table[meta_cfg.join.metadata_col] = original_keys.map(
            lambda value: _extract_group(value, meta_cfg.join.extract)
        )
    else:
        table[meta_cfg.join.metadata_col] = original_keys

    left_key = "__imgindex_left_key"
    right_key = "__imgindex_right_key"
    working = frame.copy()
    working[left_key] = working[meta_cfg.join.index_col].map(_key_text)
    table[right_key] = table[meta_cfg.join.metadata_col].map(_key_text)

    duplicated = table[right_key].duplicated(keep=False) & table[right_key].notna()
    dropped_keys = sorted({key for key in table.loc[duplicated, right_key]})
    if dropped_keys and meta_cfg.duplicates == "error":
        raise BuildError(
            f"metadata.join.metadata_col: duplicate keys in {meta_cfg.file}"
        )

    # Ambiguous keys are dropped rather than reported as simply unmatched.
    kept = table.loc[~duplicated].copy()
    kept_original = original_keys.loc[~duplicated]
    left_keys = {key for key in working[left_key] if key is not None}
    unmatched: list[str] = []
    seen_unmatched: set[str] = set()
    for original, extracted in zip(kept_original, kept[right_key], strict=True):
        if extracted is not None and extracted in left_keys:
            continue
        label = extracted if extracted is not None else original
        if label is None or label in seen_unmatched:
            continue
        seen_unmatched.add(label)
        unmatched.append(label)

    scans_lost = 0
    if dropped_keys:
        is_scan = working["file_type"].astype(str) == "scan"
        scans_lost = int(working.loc[is_scan, left_key].isin(dropped_keys).sum())

    carry = [right_key]
    for column in meta_cfg.keep:
        if column not in carry:
            carry.append(column)
    subset = kept[carry].rename(columns=meta_cfg.rename)
    renamed_keep = [meta_cfg.rename.get(column, column) for column in meta_cfg.keep]
    duplicate_names = [name for name in renamed_keep if renamed_keep.count(name) > 1]
    if duplicate_names:
        raise BuildError(
            f"metadata.rename: duplicate output names {sorted(set(duplicate_names))}"
        )

    merged = working.merge(subset, how="left", left_on=left_key, right_on=right_key)
    merged = merged.drop(columns=[left_key, right_key])
    overlap = [column for column in merged.columns if column.endswith(("_x", "_y"))]
    if overlap:
        raise BuildError(
            "metadata: join produced overlapping columns "
            f"{overlap}. Set metadata.rename so no column ends with _x or _y."
        )
    note = MetadataJoinNote(
        file=meta_cfg.file,
        unmatched=unmatched,
        dropped_keys=dropped_keys,
        scans_lost=scans_lost,
    )
    return merged, note, renamed_keep


def _map_patient_id(frame: pd.DataFrame, cfg: CollectionConfig) -> pd.DataFrame:
    """Rename the configured source column to ``PatientID``.

    ``PatientID`` is reserved for a column the config vouches for, so a
    placeholder or metadata column already named that is an error.
    """
    mapping = cfg.patient_id
    if mapping is None:
        if _PATIENT_ID_COLUMN in frame.columns:
            raise BuildError(
                "PatientID: a placeholder or metadata column is named PatientID. "
                "Set patient_id in the config, with evidence, to use it."
            )
        return frame

    if mapping.column not in frame.columns:
        raise BuildError(
            f"patient_id.column: {mapping.column!r} is not a placeholder or "
            "metadata column in the index"
        )
    if mapping.column != _PATIENT_ID_COLUMN and _PATIENT_ID_COLUMN in frame.columns:
        raise BuildError(
            "patient_id.column: the index already has a PatientID column, "
            f"so {mapping.column!r} cannot be renamed to it"
        )

    frame = frame.rename(columns={mapping.column: _PATIENT_ID_COLUMN})
    frame[_PATIENT_ID_COLUMN] = frame[_PATIENT_ID_COLUMN].map(_patient_id_text)
    return frame


def _patient_id_text(value: object) -> str | None:
    # Integer IDs in a CSV with blanks are read as floats; keep "123", not "123.0".
    if isinstance(value, float) and not pd.isna(value) and value.is_integer():
        return str(int(value))
    return _key_text(value)


def _add_collection_columns(frame: pd.DataFrame, cfg: CollectionConfig) -> pd.DataFrame:
    """Repeat the collection's category and licence on every row.

    They are columns, not just ``provenance.json`` fields, so a client can
    filter on them after collections are combined.
    """
    collection_values = {"Category": cfg.category, "Licence": cfg.licence.spdx}
    clashing = [column for column in collection_values if column in frame.columns]
    if clashing:
        raise BuildError(
            f"metadata: columns {clashing} are reserved for the collection. "
            "Set metadata.rename to give them another name."
        )

    frame = frame.copy()
    for column, value in collection_values.items():
        frame[column] = pd.Series(
            [value] * len(frame), index=frame.index, dtype="object"
        )
    return frame


def _extract_group(value: str | None, pattern: str | None) -> str | None:
    if value is None or pattern is None:
        return None
    match = re.search(pattern, value)
    if match is None:
        return None
    return match.group(1).strip()


def _key_text(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip()
    return text or None


def _read_table(path: Path, meta_cfg: Any) -> pd.DataFrame:
    if meta_cfg.format == "csv":
        return pd.read_csv(path, sep=meta_cfg.sep or ",", encoding="utf-8-sig")
    if meta_cfg.format == "tsv":
        return pd.read_csv(path, sep=meta_cfg.sep or "\t", encoding="utf-8-sig")
    if meta_cfg.format == "xlsx":
        return pd.read_excel(path)
    if meta_cfg.format == "json":
        return _read_json_table(path, meta_cfg)
    raise BuildError(f"metadata.format: unsupported format {meta_cfg.format!r}")


def _read_json_table(path: Path, meta_cfg: Metadata) -> pd.DataFrame:
    member_id = meta_cfg.file
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise BuildError(f"metadata.file: {member_id} is not valid JSON") from exc
    if meta_cfg.records:
        payload = _lookup_records(payload, meta_cfg.records, member_id)
        if not isinstance(payload, list):
            raise BuildError(
                f"metadata.records: {meta_cfg.records!r} in {member_id} is not a list"
            )
        return pd.json_normalize(payload)
    if isinstance(payload, list):
        return pd.json_normalize(payload)
    if isinstance(payload, dict):
        if payload and all(isinstance(item, dict) for item in payload.values()):
            table = pd.json_normalize(list(payload.values()))
            table.insert(0, "key", list(payload.keys()))
            return table
        return pd.DataFrame(payload)
    raise BuildError(f"metadata.file: {member_id} JSON must be a list or object")


def _lookup_records(payload: object, dotted: str, member_id: str) -> object:
    current = payload
    walked: list[str] = []
    for part in dotted.split("."):
        walked.append(part)
        if not isinstance(current, dict) or part not in current:
            raise BuildError(
                f"metadata.records: {'.'.join(walked)!r} was not found in {member_id}"
            )
        current = current[part]
    return current


def _order_columns(
    frame: pd.DataFrame,
    placeholder_cols: list[str],
    metadata_cols: list[str],
) -> pd.DataFrame:
    missing = [column for column in _FRONT_COLUMNS if column not in frame.columns]
    if missing:
        raise BuildError(f"index is missing columns {missing}")

    front = list(_FRONT_COLUMNS)
    if _PATIENT_ID_COLUMN in frame.columns:
        front.insert(front.index("SampleID") + 1, _PATIENT_ID_COLUMN)

    placeholders = [
        column
        for column in placeholder_cols
        if column in frame.columns and column not in front
    ]
    metadata = [
        column
        for column in metadata_cols
        if column in frame.columns
        and column not in front
        and column not in placeholders
    ]
    ordered = front + placeholders + metadata
    extra = [column for column in frame.columns if column not in ordered]
    return frame.loc[:, ordered + extra]


def _validate(frame: pd.DataFrame) -> pd.DataFrame:
    prepared = frame.copy()
    string_columns = list(_STRING_COLUMNS)
    if _PATIENT_ID_COLUMN in prepared.columns:
        string_columns.append(_PATIENT_ID_COLUMN)
    for column in string_columns:
        prepared[column] = prepared[column].astype("string")
    validated = validate_index(prepared, "nifti", lazy=True)
    if validated is not None:
        return validated

    import pandera.pandas as pa

    from imgindex.model import NiftiIndex

    try:
        NiftiIndex.validate(prepared, lazy=True)
    except pa.errors.SchemaErrors as exc:
        cases = exc.failure_cases
        raise BuildError(
            f"validate_index failed for the nifti index:\n{cases}",
            failure_cases=cases,
        ) from exc
    raise BuildError("validate_index failed for the nifti index")
