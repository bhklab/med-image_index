"""Per-collection YAML config for the NIfTI indexer."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from imgnet.collections.source import source_adapter
from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PrivateAttr,
    ValidationError,
    field_validator,
    model_validator,
)

from imgindex.keywords import near_miss_message
from imgindex.model import DICOM_BODY_PARTS, SUPPORTED_MODALITIES

_COMMIT_SHA = re.compile(r"^[0-9a-fA-F]{40}$")
_SUPPORTED = set(SUPPORTED_MODALITIES)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Licence(StrictModel):
    """Licence recorded from the source, never inferred."""

    spdx: str | None
    evidence_url: str | None
    checked_on: date
    note: str | None = None

    @model_validator(mode="after")
    def _note_required_when_spdx_missing(self) -> Licence:
        if self.spdx is None and not (self.note or "").strip():
            raise ValueError("licence.note is required when licence.spdx is null")
        return self


class Patterns(StrictModel):
    scan: str
    mask: str | None = None


class ModalityConstant(StrictModel):
    constant: str

    @field_validator("constant")
    @classmethod
    def _supported_constant(cls, value: str) -> str:
        if value not in _SUPPORTED:
            raise ValueError(
                f"modality.constant: {value!r} is not a supported modality"
            )
        return value


class ModalityValues(StrictModel):
    """Map a placeholder to a modality by regex. First fullmatch wins."""

    placeholder: str
    values: dict[str, str]

    @field_validator("values")
    @classmethod
    def _supported_values(cls, mapping: dict[str, str]) -> dict[str, str]:
        for pattern, modality in mapping.items():
            if modality not in _SUPPORTED:
                raise ValueError(
                    f"modality.values: {modality!r} is not a supported modality"
                )
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(
                    f"modality.values: invalid regex {pattern!r}: {exc}"
                ) from exc
        return mapping


class ModalityRange(StrictModel):
    """Inclusive numeric interval. ``max`` omitted means no upper bound."""

    min: float
    max: float | None = None
    value: str

    @field_validator("value")
    @classmethod
    def _supported_value(cls, value: str) -> str:
        if value not in _SUPPORTED:
            raise ValueError(f"modality.ranges: {value!r} is not a supported modality")
        return value

    @model_validator(mode="after")
    def _max_not_below_min(self) -> ModalityRange:
        if self.max is not None and self.max < self.min:
            raise ValueError(
                "modality.ranges: max must be greater than or equal to min"
            )
        return self


class ModalityRanges(StrictModel):
    placeholder: str
    ranges: list[ModalityRange] = Field(min_length=1)


class BodyPartValues(StrictModel):
    """Map a placeholder or a metadata column to a body part by regex.

    First full match wins. Exactly one of ``placeholder`` or ``column`` is set.
    ``column`` is a metadata column name after ``rename``.
    """

    placeholder: str | None = None
    column: str | None = None
    values: dict[str, str]

    @field_validator("values")
    @classmethod
    def _defined_terms(cls, mapping: dict[str, str]) -> dict[str, str]:
        for pattern, body_part in mapping.items():
            _require_body_part(body_part, "body_part.values")
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(
                    f"body_part.values: invalid regex {pattern!r}: {exc}"
                ) from exc
        return mapping

    @model_validator(mode="after")
    def _one_source(self) -> BodyPartValues:
        if (self.placeholder is None) == (self.column is None):
            raise ValueError("body_part: set exactly one of placeholder or column")
        return self


class RoiPlaceholder(StrictModel):
    placeholder: str


class RoiConstant(StrictModel):
    constant: str


class RoiLabelsFile(StrictModel):
    """JSON object of names, joined for every mask.

    ``labels_file`` may contain ``{Placeholder}`` tokens. Each mask resolves
    them from its own placeholder values, so one collection can use a
    different legend per group (for example ``{Task}/dataset.json``).
    """

    labels_file: str
    key: str
    exclude: list[str] = Field(default_factory=list)
    sep: str = ", "


class MetadataJoin(StrictModel):
    index_col: str
    metadata_col: str
    extract: str | None = None

    @field_validator("extract")
    @classmethod
    def _one_capturing_group(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            compiled = re.compile(value)
        except re.error as exc:
            raise ValueError(f"metadata.join.extract: invalid regex: {exc}") from exc
        if compiled.groups != 1:
            raise ValueError(
                "metadata.join.extract must be a regex with exactly one capturing group"
            )
        return value


class Metadata(StrictModel):
    file: str
    format: Literal["csv", "tsv", "xlsx", "json"]
    sep: str | None = None
    join: MetadataJoin
    keep: list[str]
    rename: dict[str, str] = Field(default_factory=dict)
    duplicates: Literal["error", "drop"] = "error"
    records: str | None = None

    @field_validator("rename")
    @classmethod
    def _no_misspelt_keywords(cls, mapping: dict[str, str]) -> dict[str, str]:
        problems = [
            message
            for target in mapping.values()
            if (message := near_miss_message(target, "metadata.rename")) is not None
        ]
        if problems:
            raise ValueError("; ".join(problems))
        return mapping

    @model_validator(mode="after")
    def _records_belong_to_json(self) -> Metadata:
        if self.records is None:
            return self
        if self.format != "json":
            raise ValueError("metadata.records is only valid when format is json")
        if not self.records.strip():
            raise ValueError("metadata.records must be a dotted path")
        return self


def metadata_tables(metadata: Metadata | list[Metadata] | None) -> list[Metadata]:
    """One table, or several tables joined in list order."""
    if metadata is None:
        return []
    if isinstance(metadata, list):
        return metadata
    return [metadata]


class PatientIdMapping(StrictModel):
    """Source column copied into ``PatientID``.

    Many sources ship a per-scan or per-study ID, so the mapping needs a
    stated reason why the column identifies a patient.
    """

    column: str
    evidence: str

    @field_validator("evidence")
    @classmethod
    def _evidence_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError(
                "patient_id.evidence: say why this column identifies a patient"
            )
        return value


class ExcludeRule(StrictModel):
    glob: str
    reason: str


def _require_body_part(value: str, field: str) -> str:
    if value not in DICOM_BODY_PARTS:
        raise ValueError(
            f"{field}: {value!r} is not a DICOM Body Part Examined defined term "
            "(PS3.16 Annex L)"
        )
    return value


def _coerce_body_part(value: Any) -> Any:
    if isinstance(value, BodyPartValues) or value is None:
        return value
    if isinstance(value, str):
        return _require_body_part(value, "body_part")
    if not isinstance(value, dict):
        raise TypeError(
            "body_part: expected a DICOM term, null, or a placeholder/column mapping"
        )
    try:
        return BodyPartValues.model_validate(value)
    except ValidationError as exc:
        raise ValueError(f"body_part: {exc}") from exc


def _coerce_metadata(value: Any) -> Any:
    if (
        value is None
        or isinstance(value, Metadata)
        or (
            isinstance(value, list)
            and all(isinstance(item, Metadata) for item in value)
        )
    ):
        return value
    if isinstance(value, list):
        if not value:
            raise ValueError("metadata: expected at least one table")
        try:
            return [Metadata.model_validate(item) for item in value]
        except ValidationError as exc:
            raise ValueError(f"metadata: {exc}") from exc
    if isinstance(value, dict):
        try:
            return Metadata.model_validate(value)
        except ValidationError as exc:
            raise ValueError(f"metadata: {exc}") from exc
    raise TypeError("metadata: expected a table or a list of tables")


def _coerce_modality(value: Any) -> Any:
    if isinstance(value, (ModalityConstant, ModalityValues, ModalityRanges)):
        return value
    if not isinstance(value, dict):
        raise TypeError("modality: expected a mapping with constant, values, or ranges")
    try:
        if "constant" in value:
            return ModalityConstant.model_validate(value)
        if "values" in value:
            return ModalityValues.model_validate(value)
        if "ranges" in value:
            return ModalityRanges.model_validate(value)
    except ValidationError as exc:
        raise ValueError(f"modality: {exc}") from exc
    raise ValueError("modality: set one of constant, values, or ranges")


def _coerce_roi(value: Any) -> Any:
    if isinstance(value, (RoiPlaceholder, RoiConstant, RoiLabelsFile)):
        return value
    if not isinstance(value, dict):
        raise TypeError("roi_names: expected placeholder, constant, or labels_file")
    try:
        if "labels_file" in value:
            return RoiLabelsFile.model_validate(value)
        if "constant" in value:
            return RoiConstant.model_validate(value)
        if "placeholder" in value:
            return RoiPlaceholder.model_validate(value)
    except ValidationError as exc:
        raise ValueError(f"roi_names: {exc}") from exc
    raise ValueError("roi_names: set one of placeholder, constant, or labels_file")


BodyPartRule = Annotated[
    str | None | BodyPartValues,
    BeforeValidator(_coerce_body_part),
]
MetadataRule = Annotated[
    Metadata | list[Metadata] | None,
    BeforeValidator(_coerce_metadata),
]
ModalityRule = Annotated[
    ModalityConstant | ModalityValues | ModalityRanges,
    BeforeValidator(_coerce_modality),
]
RoiRule = Annotated[
    RoiPlaceholder | RoiConstant | RoiLabelsFile,
    BeforeValidator(_coerce_roi),
]


def _huggingface_leaves(source: Any) -> list[Any]:
    kind = getattr(source, "source", None)
    if kind == "composite":
        leaves: list[Any] = []
        for leaf in source.sources:
            leaves.extend(_huggingface_leaves(leaf))
        return leaves
    if kind == "huggingface":
        return [source]
    return []


def _require_pinned_huggingface(source: Any) -> None:
    """Every Hugging Face leaf must be pinned to a commit SHA."""
    for leaf in _huggingface_leaves(source):
        revision = leaf.revision or ""
        if _COMMIT_SHA.fullmatch(revision):
            continue
        raise ValueError(
            "source.revision: pin every huggingface source to a "
            "40-character hex commit SHA "
            f"(repo {leaf.repo_id!r} has revision {leaf.revision!r})"
        )


class CollectionConfig(StrictModel):
    """One NIfTI collection, loaded from ``collection.yaml``."""

    name: str
    category: Literal["human", "phantom", "animal", "synthetic"]
    citation: str | None = None
    homepage: str | None = None
    description: str = ""
    source: dict[str, Any]
    licence: Licence
    patterns: Patterns
    modality: ModalityRule
    body_part: BodyPartRule = None
    roi_names: RoiRule
    metadata: MetadataRule = None
    patient_id: PatientIdMapping | None = None
    exclude: list[ExcludeRule] = Field(default_factory=list)

    _source_obj: Any = PrivateAttr()

    @property
    def source_obj(self) -> Any:
        """Parsed ``imgnet`` source (leaf or composite)."""
        return self._source_obj

    @model_validator(mode="after")
    def _validate_source(self) -> CollectionConfig:
        try:
            parsed = source_adapter.validate_python(self.source)
        except ValidationError as exc:
            raise ValueError(f"source: {exc}") from exc
        _require_pinned_huggingface(parsed)
        self._source_obj = parsed
        return self


def load_config(path: str | Path) -> CollectionConfig:
    """Load ``collections/<Collection>/collection.yaml``."""
    config_path = Path(path)
    loaded = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise TypeError(f"collection config {config_path} must be a mapping")
    return CollectionConfig.model_validate(loaded)
