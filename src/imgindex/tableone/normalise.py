"""Turn source columns into the variables a table one summarises.

An inline map is raw value to canonical label. A shared map file is the
other way round (canonical label to the raw spellings) because one label
usually has several spellings. Matching ignores case and surrounding
whitespace. Tokens in ``NA_TOKENS`` are missing, so they are never unmapped
and never become a category.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd
import yaml
from pydantic import BaseModel, ConfigDict

from imgindex.tableone.config import Variable
from imgindex.tableone.parse import NA_TOKENS, PARSERS, to_str

# Past this many categories the table is a list, not a summary. The most
# common 29 stay, and the rest share one row so the count is still visible.
_LEVEL_LIMIT = 30
_LEVELS_KEPT = 29
_MAP_STEM = re.compile(r"^[A-Za-z0-9_-]+$")


@dataclass(frozen=True)
class Unmapped:
    """One raw value a strict map did not cover, and how often it appeared."""

    variable: str
    raw_value: str
    count: int


@dataclass(frozen=True)
class Folded:
    """How many categories of one variable were collapsed into Other."""

    variable: str
    n_levels: int


class _SharedMap(BaseModel):
    """A file in ``tableone/maps``."""

    model_config = ConfigDict(extra="forbid")

    description: str = ""
    values: dict[str, list[str]]
    unmapped: Literal["error", "keep", "other"]


def apply_variables(
    frame: pd.DataFrame,
    variables: list[Variable],
    repo_root: str | Path,
) -> tuple[pd.DataFrame, list[Unmapped]]:
    """Build the summarised columns. The frame's index is preserved."""
    repo_root = Path(repo_root)
    columns: dict[str, pd.Series] = {}
    unmapped: list[Unmapped] = []
    seen: set[str] = set()

    for variable in variables:
        if variable.as_ in seen:
            raise ValueError(f"duplicate table column {variable.as_!r}")
        seen.add(variable.as_)

        if variable.source not in frame.columns:
            if variable.optional:
                continue
            raise ValueError(
                f"{variable.as_}: source column {variable.source!r} is not in the table"
            )

        series, found = _prepare(frame, variable, repo_root)
        columns[variable.as_] = series
        unmapped.extend(found)

    unmapped.sort(key=lambda item: (-item.count, item.variable, item.raw_value))
    if not columns:
        return pd.DataFrame(index=frame.index), unmapped

    return pd.DataFrame(columns), unmapped


def fold_levels(
    frame: pd.DataFrame,
    categorical: list[str],
) -> tuple[pd.DataFrame, list[Folded]]:
    """Keep the 29 most common levels of each categorical column.

    Columns with 30 levels or fewer are left alone. The folded levels become
    ``Other (n levels)``, where ``n`` is how many levels were collapsed.
    """
    folded: list[Folded] = []
    if not categorical:
        return frame, folded

    frame = frame.copy()
    for name in categorical:
        if name not in frame.columns:
            continue

        series = frame[name]
        present = [to_str(value) for value in series.tolist()]
        labels = [value for value in present if value is not None]
        if len(set(labels)) <= _LEVEL_LIMIT:
            continue

        counts: dict[str, int] = {}
        for label in labels:
            counts[label] = counts.get(label, 0) + 1

        ranked = sorted(counts, key=lambda label: (-counts[label], label))
        keep = set(ranked[:_LEVELS_KEPT])
        n_folded = len(ranked) - _LEVELS_KEPT
        bucket = f"Other ({n_folded} levels)"
        frame[name] = [_fold_cell(value, keep, bucket) for value in series.tolist()]
        folded.append(Folded(name, n_folded))

    return frame, folded


def _prepare(
    frame: pd.DataFrame,
    variable: Variable,
    repo_root: Path,
) -> tuple[pd.Series, list[Unmapped]]:
    series = frame[variable.source]
    if variable.parse is not None:
        series = series.map(PARSERS[variable.parse])

    if variable.modalities:
        series = _filter_modalities(frame, series, variable.modalities)

    found: list[Unmapped] = []
    if variable.map is not None:
        series, found = _map_values(series, variable, repo_root)

    if variable.type == "continuous":
        # tableone aggregates continuous columns as numbers. A DICOM numeric
        # stored as text would otherwise be treated as categories.
        series = pd.to_numeric(series, errors="coerce")
    else:
        series = pd.Series(
            [_category_cell(value) for value in series.tolist()],
            index=series.index,
            dtype="object",
        )

    series.name = variable.as_
    return series, found


def _filter_modalities(
    frame: pd.DataFrame,
    series: pd.Series,
    modalities: list[str],
) -> pd.Series:
    """Values outside these modalities are missing, not zero and not a level."""
    allowed = {item.strip().upper() for item in modalities if item.strip()}
    if "Modality" not in frame.columns:
        return pd.Series(pd.NA, index=series.index, dtype="object")

    labels = frame["Modality"].map(_modality_label)
    return series.where(labels.isin(allowed))


def _modality_label(value: object) -> str:
    text = to_str(value)
    if text is None:
        return ""

    return text.upper()


def _map_values(
    series: pd.Series,
    variable: Variable,
    repo_root: Path,
) -> tuple[pd.Series, list[Unmapped]]:
    lookup, policy = _map_spec(variable, repo_root)
    output: list[object] = []
    missed: list[str] = []

    for value in series.tolist():
        text = to_str(value)
        if text is None:
            output.append(pd.NA)
            continue

        canonical = lookup.get(text.casefold())
        if canonical is not None:
            output.append(canonical)
            continue

        if policy == "keep":
            output.append(text)
        elif policy == "other":
            output.append("Other")
        else:
            # Leave the raw spelling in the table. The build still fails
            # unless the caller allows unmapped values, and the file lists it.
            output.append(text)
            missed.append(text)

    mapped = pd.Series(output, index=series.index, dtype="object")
    found = _count_unmapped(variable.as_, missed)
    return mapped, found


def _count_unmapped(variable: str, missed: list[str]) -> list[Unmapped]:
    if not missed:
        return []

    counts: dict[str, int] = {}
    for value in missed:
        counts[value] = counts.get(value, 0) + 1

    return [Unmapped(variable, value, count) for value, count in counts.items()]


def _map_spec(variable: Variable, repo_root: Path) -> tuple[dict[str, str], str]:
    if isinstance(variable.map, dict):
        return _inline_lookup(variable), "error"
    if isinstance(variable.map, str):
        return _shared_lookup(variable, repo_root)

    raise ValueError(f"{variable.as_}: map is empty")


def _inline_lookup(variable: Variable) -> dict[str, str]:
    """Raw spelling to canonical label. Unmapped values are an error."""
    assert isinstance(variable.map, dict)
    lookup: dict[str, str] = {}
    for raw, canonical in variable.map.items():
        _put(lookup, raw, canonical, variable.as_)

    return lookup


def shared_lookup(map_name: str, repo_root: str | Path) -> dict[str, str]:
    """Casefolded spelling to canonical label for a file in ``tableone/maps``.

    The same lookup the build uses. The canonical label is one of its own
    spellings, so ``Male`` maps to Male even when the file only lists ``M``.
    A spelling with no entry is absent; the file's ``unmapped`` policy is
    not applied.
    """
    variable = Variable(
        source=map_name,
        as_=map_name,
        type="categorical",
        map=map_name,
    )
    lookup, _policy = _shared_lookup(variable, Path(repo_root))
    return lookup


def _shared_lookup(variable: Variable, repo_root: Path) -> tuple[dict[str, str], str]:
    assert isinstance(variable.map, str)
    stem = variable.map.removesuffix(".yaml")
    if not _MAP_STEM.fullmatch(stem):
        raise ValueError(
            f"{variable.as_}: map {variable.map!r} is not a name under tableone/maps"
        )

    path = repo_root / "tableone" / "maps" / f"{stem}.yaml"
    if not path.is_file():
        raise FileNotFoundError(
            f"{variable.as_}: value map {stem!r} was not found at {path}"
        )

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    parsed = _SharedMap.model_validate(data)
    lookup: dict[str, str] = {}
    for canonical, raws in parsed.values.items():
        # The label itself is a spelling of that label, so "Male" stays Male
        # even when the file only lists the short forms.
        _put(lookup, canonical, canonical, variable.as_)
        for raw in raws:
            _put(lookup, raw, canonical, variable.as_)

    return lookup, parsed.unmapped


def _put(lookup: dict[str, str], raw: str, canonical: str, variable: str) -> None:
    key = raw.strip().casefold()
    if not key or key in NA_TOKENS:
        return

    current = lookup.get(key)
    if current is not None and current != canonical:
        raise ValueError(
            f"{variable}: map value {raw!r} is listed under {current!r} and {canonical!r}"
        )

    lookup[key] = canonical


def _category_cell(value: object) -> object:
    text = to_str(value)
    if text is None:
        return pd.NA

    return text


def _fold_cell(value: object, keep: set[str], bucket: str) -> object:
    text = to_str(value)
    if text is None:
        return pd.NA
    if text in keep:
        return text

    return bucket
