"""Write a built NIfTI collection index and its provenance."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from urllib.request import url2pathname

from imgindex.nifti.build import BuildResult
from imgindex.nifti.config import CollectionConfig
from imgindex.nifti.listing import Listing
from imgindex.parquet import csv_to_parquet

# Written by write_collection, in the order they are swapped into place.
_COLLECTION_FILES = ("source.json", "parquet", "provenance.json")
_VERSION_DISTRIBUTIONS = (
    "med-imagenet",
    "med-imagetools",
    "med-image-index",
)

# Uncommitted changes here can change an index. ":/" is the repo root.
_BUILD_INPUTS = (
    ":/src",
    ":/collections",
    ":/pixi.toml",
    ":/pixi.lock",
    ":/pyproject.toml",
)


def write_collection(
    cfg: CollectionConfig,
    listing: Listing,
    result: BuildResult,
    out_root: str | Path = Path("indexed_datasets"),
) -> Path:
    """Write ``source.json``, modality-partitioned parquet and provenance.

    Everything is written beside the old files first and swapped in only
    once all three are complete, so a failure leaves the previous index as
    it was. Returns the collection directory ``out_root/<name>``.
    """
    destination = Path(out_root) / cfg.name
    destination.mkdir(parents=True, exist_ok=True)
    staged = {name: destination / f".{name}.partial" for name in _COLLECTION_FILES}
    try:
        for path in staged.values():
            _remove(path)

        source_payload = cfg.source_obj.model_dump(mode="json")
        if not source_payload.get("description"):
            source_payload["description"] = cfg.description
        _write_json(staged["source.json"], source_payload)

        csv_to_parquet(result.index, staged["parquet"])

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
                name: _distribution_record(name) for name in _VERSION_DISTRIBUTIONS
            },
            "git": _git_state(),
        }
        _write_json(staged["provenance.json"], provenance)
    except BaseException:
        for path in staged.values():
            _remove(path)
        raise

    # Swap in: the parquet folder by rename, the JSON files by os.replace.
    previous = destination / ".parquet.previous"
    _remove(previous)
    if (destination / "parquet").exists():
        (destination / "parquet").rename(previous)
    for name, path in staged.items():
        os.replace(path, destination / name)
    _remove(previous)
    return destination


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _distribution_record(name: str) -> dict[str, str | None]:
    """Version plus the exact VCS commit, when the install recorded one."""
    try:
        dist = distribution(name)
    except PackageNotFoundError:
        return {"version": None, "source": None, "commit": None}
    source, commit = _direct_url_source(dist)
    version_text = dist.version
    return {
        "version": version_text
        if isinstance(version_text, str) and version_text
        else None,
        "source": source,
        "commit": commit,
    }


def _direct_url_source(dist: Any) -> tuple[str | None, str | None]:
    """Return ``(vcs url, commit)`` from PEP 610 ``direct_url.json``.

    A VCS install supplies ``url`` and ``vcs_info.commit_id``. An editable or
    local install (``dir_info``) has no VCS url; its commit is the git ``HEAD``
    of that directory when the directory is a git checkout.
    """
    raw = dist.read_text("direct_url.json")
    if not raw:
        return None, None
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None, None
    if not isinstance(payload, dict):
        return None, None

    vcs_info = payload.get("vcs_info")
    if isinstance(vcs_info, dict):
        return _text(payload.get("url")), _text(vcs_info.get("commit_id"))

    if isinstance(payload.get("dir_info"), dict):
        directory = _file_url_path(payload.get("url"))
        if directory is None:
            return None, None
        return None, _text(_git_output(["rev-parse", "HEAD"], cwd=directory))

    return None, None


def _text(value: object) -> str | None:
    if isinstance(value, str) and value:
        return value
    return None


def _file_url_path(url: object) -> Path | None:
    if not isinstance(url, str):
        return None
    parsed = urlparse(url)
    if parsed.scheme != "file" or not parsed.path:
        return None
    return Path(url2pathname(parsed.path))


def _git_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (Path.cwd(), *here.parents):
        if (candidate / ".git").exists():
            return candidate
    return Path.cwd()


def _git_output(args: list[str], cwd: str | Path | None = None) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=_git_root() if cwd is None else cwd,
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
    """The commit, and whether anything that shapes an index differs from it.

    Reports are left out: each build rewrites its own, so the next build
    would always count as dirty.
    """
    commit = _git_output(["rev-parse", "HEAD"])
    status = _git_output(["status", "--porcelain", "--", *_BUILD_INPUTS])
    return {
        "commit": commit,
        "dirty": None if status is None else bool(status),
    }
