"""Compare a locally built collection index with the published one."""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

from imgindex.nifti.cli import published_root
from imgindex.validate import read_index

DEFAULT_LOCAL_ROOT = Path("indexed_datasets")
_EXAMPLE_LIMIT = 10
_ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".zip", ".tar")


def normalize_filepath(path: str) -> str:
    """Collapse path forms that differ without changing the file.

    A leading ``<archive>.zip/`` (or ``.tar``, ``.tar.gz``, ``.tgz``) segment
    becomes the archive's stem, which is how imgnet prefixes archive
    members. Then a doubled leading folder (``batch_3/batch_3/x``) becomes
    ``batch_3/x``. The archive name is kept, so ``A.tar/x`` and ``B.tar/x``
    stay different.
    """
    parts = path.replace("\\", "/").strip("/").split("/")
    parts = [part for part in parts if part and part != "."]
    if parts:
        for suffix in _ARCHIVE_SUFFIXES:
            if parts[0].endswith(suffix) and len(parts[0]) > len(suffix):
                parts[0] = parts[0][: -len(suffix)]
                break
    if len(parts) >= 2 and parts[0] == parts[1]:
        parts = parts[1:]
    return "/".join(parts)


def normalized_paths(paths: Iterable[str]) -> dict[str, str]:
    """Map each distinct path of one index to the form it is compared under.

    A path whose normalised form is shared with another path of the same
    index keeps its raw form: normalising must never merge two files.
    """
    forms = {path: normalize_filepath(path) for path in set(paths)}
    while True:
        counts = Counter(forms.values())
        merged = [path for path, form in forms.items() if counts[form] > 1]
        if not any(forms[path] != path for path in merged):
            return forms
        for path in merged:
            forms[path] = path


def render_comparison(
    local: pd.DataFrame,
    published: pd.DataFrame,
    *,
    name: str,
    published_name: str,
    local_parquet: Path,
    published_parquet: Path,
) -> str:
    """Render a markdown comparison of two collection indexes."""
    sections = [
        _heading(name, published_name, local_parquet, published_parquet),
        _modality_section(local, published),
        _samples_section(local, published),
        _paths_section("File paths", local, published, normalized=False),
        _paths_section(
            "File paths after normalisation",
            local,
            published,
            normalized=True,
        ),
        _modality_disagreements(local, published),
        _values_section("ROI names", local, published, "ROINames"),
        _values_section("Body part", local, published, "BodyPartExamined"),
        _columns_section(local, published),
    ]
    body = "\n\n".join(section.strip("\n") for section in sections if section.strip())
    return body + "\n"


def main(argv: list[str] | None = None) -> int:
    """Compare one local collection with its published index.

    Exit 0 after a comparison. Exit 1 when either index cannot be read.
    """
    parser = argparse.ArgumentParser(
        prog="python -m imgindex.compare",
        description=("Compare a local collection index with the published collection."),
    )
    parser.add_argument("name", metavar="Name", help="Local collection name")
    parser.add_argument(
        "--published-name",
        help="Published folder name when it differs from Name",
    )
    parser.add_argument(
        "--published-dir",
        type=Path,
        help=(
            "Root of published collections. Default: $IMGNET_INDEX_DIR, "
            "or ~/.local/share/med-imagenet/indexed_datasets when that exists."
        ),
    )
    parser.add_argument(
        "--local-dir",
        type=Path,
        help="Local collection directory (default: indexed_datasets/<Name>).",
    )
    args = parser.parse_args(argv)

    published_name = args.published_name or args.name
    local_dir = args.local_dir or (DEFAULT_LOCAL_ROOT / args.name)
    published_dir = published_root(args.published_dir)
    if published_dir is None:
        print(
            "no published index directory "
            "(set IMGNET_INDEX_DIR or pass --published-dir)",
            file=sys.stderr,
        )
        return 1

    local_parquet = local_dir / "parquet"
    published_parquet = published_dir / published_name / "parquet"
    try:
        local = _read_labeled(local_parquet, "local")
        published = _read_labeled(published_parquet, "published")
    except OSError as exc:
        print(exc, file=sys.stderr)
        return 1

    print(
        render_comparison(
            local,
            published,
            name=args.name,
            published_name=published_name,
            local_parquet=local_parquet,
            published_parquet=published_parquet,
        ),
        end="",
    )
    return 0


def _read_labeled(parquet_dir: Path, label: str) -> pd.DataFrame:
    if not parquet_dir.is_dir():
        raise OSError(f"no {label} parquet index at {parquet_dir}")
    try:
        return read_index(parquet_dir)
    except Exception as exc:
        raise OSError(f"could not read {label} index at {parquet_dir}: {exc}") from exc


def _heading(
    name: str,
    published_name: str,
    local_parquet: Path,
    published_parquet: Path,
) -> str:
    published_label = published_name if published_name != name else name
    return (
        f"# Compare {name}\n\n"
        f"Local `{local_parquet}` with published `{published_parquet}` "
        f"({published_label}).\n"
    )


def _modality_section(local: pd.DataFrame, published: pd.DataFrame) -> str:
    local_counts = _modality_counts(local)
    published_counts = _modality_counts(published)
    lines = [
        "## Rows by modality",
        "",
        "| Modality | Local | Published |",
        "| --- | ---: | ---: |",
    ]
    for modality in sorted(set(local_counts) | set(published_counts)):
        lines.append(
            f"| {_cell(modality)} | {local_counts.get(modality, 0)} "
            f"| {published_counts.get(modality, 0)} |"
        )
    lines.append("")
    lines.append(f"Rows: {len(local)} local, {len(published)} published")
    lines.append("")
    return "\n".join(lines)


def _samples_section(local: pd.DataFrame, published: pd.DataFrame) -> str:
    local_ids = _sample_ids(local)
    published_ids = _sample_ids(published)
    lines = [
        "## Samples",
        "",
        f"Samples: {len(local_ids)} local, {len(published_ids)} published",
        "",
    ]
    lines.extend(
        _labeled_examples("SampleIDs only local", sorted(local_ids - published_ids))
    )
    lines.extend(
        _labeled_examples("SampleIDs only published", sorted(published_ids - local_ids))
    )
    return "\n".join(lines)


def _paths_section(
    title: str,
    local: pd.DataFrame,
    published: pd.DataFrame,
    *,
    normalized: bool,
) -> str:
    local_paths = _filepaths(local, normalized=normalized)
    published_paths = _filepaths(published, normalized=normalized)
    lines = [f"## {title}", ""]
    if normalized:
        lines.append(
            "Normalisation collapses a doubled leading folder "
            "(`batch_3/batch_3/x` → `batch_3/x`) and turns a leading "
            "`<archive>.zip/` or `<archive>.tar/` segment into `<archive>/`. "
            "A path that would then match another path of the same index "
            "is compared as it is."
        )
        lines.append("")
        for side, frame in (("local", local), ("published", published)):
            kept = _kept_raw(frame)
            if kept:
                lines.extend(_labeled_examples(f"Not normalised in {side}", kept))
    lines.extend(_labeled_examples("Only local", sorted(local_paths - published_paths)))
    lines.extend(
        _labeled_examples("Only published", sorted(published_paths - local_paths))
    )
    return "\n".join(lines)


def _modality_disagreements(local: pd.DataFrame, published: pd.DataFrame) -> str:
    local_map = _modality_by_path(local)
    published_map = _modality_by_path(published)
    shared = sorted(set(local_map) & set(published_map))
    disagreements = [path for path in shared if local_map[path] != published_map[path]]
    lines = ["## Modality disagreements", ""]
    lines.append(
        "Compared on normalised paths. "
        f"Paths whose modality differs: {len(disagreements)}"
    )
    lines.append("")
    shown = disagreements[:_EXAMPLE_LIMIT]
    if shown:
        rendered = [
            f"{path}: local {_join_values(local_map[path])}, "
            f"published {_join_values(published_map[path])}"
            for path in shown
        ]
        lines.append(_fence("\n".join(rendered)))
        lines.append("")
        if len(disagreements) > _EXAMPLE_LIMIT:
            lines.append(f"showing {_EXAMPLE_LIMIT} of {len(disagreements)}")
            lines.append("")
    return "\n".join(lines)


def _values_section(
    title: str,
    local: pd.DataFrame,
    published: pd.DataFrame,
    column: str,
) -> str:
    lines = [f"## {title}", ""]
    lines.extend(_value_lines("Local", local, column))
    lines.extend(_value_lines("Published", published, column))
    return "\n".join(lines)


def _value_lines(side: str, frame: pd.DataFrame, column: str) -> list[str]:
    if column not in frame.columns:
        return [f"{side}: column `{column}` absent", ""]
    values = _unique_text(frame[column])
    lines = [f"{side}: {len(values)}", ""]
    if values:
        lines.extend(f"- {_cell(value)}" for value in values)
        lines.append("")
    return lines


def _columns_section(local: pd.DataFrame, published: pd.DataFrame) -> str:
    local_columns = set(map(str, local.columns))
    published_columns = set(map(str, published.columns))
    only_local = sorted(local_columns - published_columns)
    only_published = sorted(published_columns - local_columns)
    return "\n".join(
        [
            "## Columns only on one side",
            "",
            "Only local: " + (", ".join(only_local) if only_local else "none"),
            "Only published: "
            + (", ".join(only_published) if only_published else "none"),
            "",
        ]
    )


def _modality_counts(frame: pd.DataFrame) -> dict[str, int]:
    if frame.empty or "Modality" not in frame.columns:
        return {}
    counts: dict[str, int] = {}
    for value in frame["Modality"].map(_blank_to_none):
        if value is None:
            continue
        counts[value] = counts.get(value, 0) + 1
    return counts


def _sample_ids(frame: pd.DataFrame) -> set[str]:
    if frame.empty or "SampleID" not in frame.columns:
        return set()
    return {
        value for value in frame["SampleID"].map(_blank_to_none) if value is not None
    }


def _filepaths(frame: pd.DataFrame, *, normalized: bool) -> set[str]:
    if frame.empty or "filepath" not in frame.columns:
        return set()
    raw = {value for value in frame["filepath"].map(_blank_to_none) if value}
    if not normalized:
        return raw
    return set(normalized_paths(raw).values())


def _kept_raw(frame: pd.DataFrame) -> list[str]:
    """Paths left unnormalised because they would merge with another path."""
    if frame.empty or "filepath" not in frame.columns:
        return []
    raw = {value for value in frame["filepath"].map(_blank_to_none) if value}
    forms = normalized_paths(raw)
    return sorted(
        path for path, form in forms.items() if form == path != normalize_filepath(path)
    )


def _modality_by_path(frame: pd.DataFrame) -> dict[str, set[str]]:
    grouped: dict[str, set[str]] = {}
    if frame.empty or "filepath" not in frame.columns:
        return grouped
    modalities = (
        frame["Modality"].map(_blank_to_none)
        if "Modality" in frame.columns
        else pd.Series([None] * len(frame), index=frame.index)
    )
    raw_paths = frame["filepath"].map(_blank_to_none)
    forms = normalized_paths(path for path in raw_paths if path)
    for raw_path, modality in zip(raw_paths, modalities, strict=True):
        if raw_path is None:
            continue
        path = forms[raw_path]
        grouped.setdefault(path, set())
        if modality is not None:
            grouped[path].add(modality)
    return grouped


def _unique_text(series: pd.Series) -> list[str]:
    values = {text for text in series.map(_blank_to_none) if text is not None}
    return sorted(values)


def _labeled_examples(title: str, examples: list[str]) -> list[str]:
    lines = [f"{title}: {len(examples)}", ""]
    shown = examples[:_EXAMPLE_LIMIT]
    if shown:
        lines.append(_fence("\n".join(shown)))
        lines.append("")
        if len(examples) > _EXAMPLE_LIMIT:
            lines.append(f"showing {_EXAMPLE_LIMIT} of {len(examples)}")
            lines.append("")
    return lines


def _fence(text: str) -> str:
    marker = "```"
    while marker in text:
        marker += "`"
    return f"{marker}\n{text}\n{marker}"


def _cell(value: object) -> str:
    return str(value).replace("\n", " ").replace("|", "\\|")


def _join_values(values: set[str]) -> str:
    if not values:
        return "(none)"
    return ", ".join(sorted(values))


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


if __name__ == "__main__":
    sys.exit(main())
