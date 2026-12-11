"""YAML config describing one collection's table one."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

from imgindex.keywords import near_miss_message
from imgindex.tableone.load import Collection
from imgindex.tableone.parse import PARSERS


class Variable(BaseModel):
    """One column to include, under the name ``as``.

    ``map`` is either a raw value pointing at its canonical label, or the
    stem of a file in ``tableone/maps``. A string map is resolved when the
    table is built, not when the config is loaded. ``optional`` columns are
    skipped when the source is absent; every other missing source is an error.
    """

    model_config = ConfigDict(populate_by_name=True)

    source: str
    as_: str = Field(alias="as")
    type: Literal["categorical", "continuous"]
    parse: str | None = None
    map: str | dict[str, str] | None = None
    level: Literal["patient", "unit"] = "unit"
    nonnormal: bool = False
    modalities: list[str] | None = None
    optional: bool = False

    @field_validator("parse")
    @classmethod
    def _known_parser(cls, value: str | None) -> str | None:
        if value is not None and value not in PARSERS:
            known = ", ".join(sorted(PARSERS))
            raise ValueError(f"parse {value!r} is not a known parser ({known})")
        return value


class _CanonicalVariable(BaseModel):
    """One name in ``tableone/variables.yaml``."""

    model_config = ConfigDict(extra="forbid")

    name: str
    type: Literal["categorical", "continuous"]
    level: Literal["patient", "unit"]
    description: str


class TableOneConfig(BaseModel):
    """Variables and exclusions for one collection.

    ``collection`` is optional so the shared DICOM config can omit it.
    ``resolve_config`` fills the name of the collection being built.
    """

    collection: str | None = None
    unit: Literal["patient", "image", "series"]
    groupby: str | None = None
    variables: list[Variable]
    exclude: dict[str, str] = Field(default_factory=dict)


def load_config(path: str | Path) -> TableOneConfig:
    """Read a table-one config from YAML."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if data is None:
        data = {}

    return TableOneConfig.model_validate(data)


def dump_config(cfg: TableOneConfig, path: str | Path) -> Path:
    """Write a config as YAML, using the ``as`` alias and keeping key order.

    Null ``parse``, ``map`` and ``modalities`` are left out, as are the
    default ``nonnormal`` and ``optional`` flags. A draft does not invent a
    value map, and a variable with no parser should not carry an empty one.
    """
    payload = cfg.model_dump(by_alias=True)
    if payload.get("collection") is None:
        del payload["collection"]

    for variable in payload["variables"]:
        if variable.get("parse") is None:
            del variable["parse"]
        if variable.get("map") is None:
            del variable["map"]
        if variable.get("modalities") is None:
            del variable["modalities"]
        if variable.get("nonnormal") is False:
            del variable["nonnormal"]
        if variable.get("optional") is False:
            del variable["optional"]

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)
    path.write_text(text, encoding="utf-8")
    return path


def load_canonical_names(repo_root: str | Path) -> set[str] | None:
    """Names listed in ``tableone/variables.yaml``, or None when it is absent."""
    path = Path(repo_root) / "tableone" / "variables.yaml"
    if not path.is_file():
        return None

    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise TypeError(f"{path}: expected a list of canonical variables")

    names: list[str] = []
    for item in data:
        entry = _CanonicalVariable.model_validate(item)
        if not entry.description.strip():
            raise ValueError(f"{path}: {entry.name} needs a description")
        names.append(entry.name)

    if len(names) != len(set(names)):
        raise ValueError(f"{path}: duplicate canonical names")

    return set(names)


def resolve_config(collection: Collection, repo_root: str | Path) -> TableOneConfig:
    """Find the config for one collection.

    A NIfTI collection reads ``collections/<Name>/tableone.yaml``. A DICOM
    collection reads the shared ``tableone/dicom.yaml``, then merges
    ``collections/tcia/<Name>/tableone.yaml`` when that file exists. The
    per-collection file replaces variables with the same ``as``, appends the
    rest, drops names listed under ``drop``, and overrides ``groupby`` when
    it is set.
    """
    repo_root = Path(repo_root)
    if collection.kind == "nifti":
        cfg = _load_nifti_config(collection.name, repo_root)
    else:
        cfg = _load_dicom_config(collection.name, repo_root)

    return cfg.model_copy(update={"collection": collection.name})


def _load_nifti_config(name: str, repo_root: Path) -> TableOneConfig:
    path = repo_root / "collections" / name / "tableone.yaml"
    if path.is_file():
        return load_config(path)

    draft = f"build/{name}/tableone/draft.yaml"
    raise FileNotFoundError(
        f"no table-one config for {name} at {path}. "
        f"Run profile and copy {draft} to {path}."
    )


def _load_dicom_config(name: str, repo_root: Path) -> TableOneConfig:
    path = repo_root / "tableone" / "dicom.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"shared DICOM table-one config is missing: {path}")

    cfg = load_config(path)
    override = repo_root / "collections" / "tcia" / name / "tableone.yaml"
    if override.is_file():
        cfg = _merge_override(cfg, override)

    sources = f"{path} + {override}" if override.is_file() else str(path)
    _require_dicom_keywords(cfg, sources)
    return cfg


def _require_dicom_keywords(cfg: TableOneConfig, sources: str) -> None:
    """DICOM index columns are DICOM keywords: reject a misspelt ``source``.

    A misspelt optional source would otherwise vanish from the table
    without an error.
    """
    problems = [
        message
        for variable in cfg.variables
        if (message := near_miss_message(variable.source, f"{variable.as_} source"))
        is not None
    ]
    if problems:
        raise ValueError(f"{sources}: " + "; ".join(problems))


def _merge_override(base: TableOneConfig, path: Path) -> TableOneConfig:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise TypeError(f"{path}: expected a mapping")

    dropped = set(_string_list(data.get("drop") or [], path, "drop"))
    raw_variables = data.get("variables") or []
    if not isinstance(raw_variables, list):
        raise TypeError(f"{path}: variables must be a list")

    overrides = [Variable.model_validate(item) for item in raw_variables]
    remaining = [variable for variable in base.variables if variable.as_ not in dropped]
    positions = {variable.as_: index for index, variable in enumerate(remaining)}
    for variable in overrides:
        if variable.as_ in positions:
            remaining[positions[variable.as_]] = variable
        else:
            positions[variable.as_] = len(remaining)
            remaining.append(variable)

    groupby = base.groupby
    if "groupby" in data and data["groupby"] is not None:
        if not isinstance(data["groupby"], str):
            raise ValueError(f"{path}: groupby must be a column name")
        groupby = data["groupby"]

    return base.model_copy(update={"variables": remaining, "groupby": groupby})


def _string_list(value: object, path: Path, key: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{path}: {key} must be a list of variable names")

    return list(value)
