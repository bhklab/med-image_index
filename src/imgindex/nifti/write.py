"""Write a built NIfTI collection index and its provenance."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

from imgindex.nifti.build import BuildResult
from imgindex.nifti.config import CollectionConfig
from imgindex.nifti.listing import Listing
from imgindex.parquet import csv_to_parquet

_VERSION_DISTRIBUTIONS = (
    "med-imagenet",
    "med-imagetools",
    "med-image-index",
)


def write_collection(
    cfg: CollectionConfig,
    listing: Listing,
    result: BuildResult,
    out_root: str | Path = Path("indexed_datasets"),
) -> Path:
    """Write ``source.json``, modality-partitioned parquet and provenance.

    Returns the collection directory ``out_root/<name>``.
    """
    destination = Path(out_root) / cfg.name
    destination.mkdir(parents=True, exist_ok=True)

    source_payload = cfg.source_obj.model_dump(mode="json")
    if not source_payload.get("description"):
        source_payload["description"] = cfg.description
    _write_json(destination / "source.json", source_payload)

    parquet_dir = destination / "parquet"
    if parquet_dir.exists():
        shutil.rmtree(parquet_dir)
    csv_to_parquet(result.index, parquet_dir)

    provenance = {
        "collection": cfg.name,
        "listed_at": listing.listed_at,
        "members_sha256": listing.sha256,
        "n_members": len(listing.members),
        "pins": listing.pins,
        "licence": cfg.licence.model_dump(mode="json"),
        "citation": cfg.citation,
        "category": cfg.category,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "versions": {
            distribution: _distribution_version(distribution)
            for distribution in _VERSION_DISTRIBUTIONS
        },
        "git": _git_state(),
    }
    _write_json(destination / "provenance.json", provenance)
    return destination


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _distribution_version(distribution: str) -> str | None:
    try:
        return version(distribution)
    except PackageNotFoundError:
        return None


def _git_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (Path.cwd(), *here.parents):
        if (candidate / ".git").exists():
            return candidate
    return Path.cwd()


def _git_output(args: list[str]) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=_git_root(),
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def _git_state() -> dict[str, Any]:
    commit = _git_output(["rev-parse", "HEAD"])
    status = _git_output(["status", "--porcelain"])
    return {
        "commit": commit,
        "dirty": None if status is None else bool(status),
    }
