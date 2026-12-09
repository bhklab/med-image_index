"""List a collection's remote members and fetch small metadata files."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

import requests

from imgindex.nifti.config import CollectionConfig

_MEMBERS_NAME = "members.txt"
_LISTING_NAME = "listing.json"
_CONTENT_RANGE_TOTAL = re.compile(r"/(\d+)\s*$")
_GITHUB_API = "https://api.github.com/repos"
_COMMIT_SHA = re.compile(r"^[0-9a-fA-F]{40}$")


@dataclass(frozen=True)
class Listing:
    """Sorted member ids and the pins captured when they were listed."""

    members: list[str]
    sha256: str
    listed_at: str
    pins: list[dict[str, Any]]


def list_members(
    cfg: CollectionConfig,
    build_dir: str | Path,
    relist: bool = False,
) -> Listing:
    """List member ids, caching ``members.txt`` and ``listing.json``.

    The cache is reused unless ``relist`` is true. ``sha256`` is the hex
    digest of ``"\\n".join(members)``.
    """
    root = Path(build_dir)
    members_path = root / _MEMBERS_NAME
    listing_path = root / _LISTING_NAME
    if not relist and members_path.is_file() and listing_path.is_file():
        cached = _read_cache(members_path, listing_path)
        if cached is not None:
            return cached

    downloader = cfg.source_obj.get_downloader()
    members = sorted(set(downloader.members))
    listing = Listing(
        members=members,
        sha256=_members_sha256(members),
        listed_at=datetime.now(timezone.utc).isoformat(),
        pins=[_pin_leaf(leaf) for leaf in _leaf_sources(cfg.source_obj)],
    )
    root.mkdir(parents=True, exist_ok=True)
    text = "\n".join(members)
    if members:
        text += "\n"
    members_path.write_text(text, encoding="utf-8")
    listing_path.write_text(
        json.dumps(
            {
                "sha256": listing.sha256,
                "listed_at": listing.listed_at,
                "pins": listing.pins,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return listing


def fetch_member(
    cfg: CollectionConfig,
    member_id: str,
    dest_dir: str | Path,
) -> Path:
    """Download one member id into ``dest_dir`` and return its local path.

    A file already present under ``dest_dir`` (same relative path, a path
    ending in the member id, or the same basename) is returned as-is.
    The basename match is only for downloaders that drop the member's
    directories. A file already bound to a different member is not reused,
    so ``Task01/dataset.json`` is not returned for ``Task03/dataset.json``.
    """
    destination = Path(dest_dir)
    destination.mkdir(parents=True, exist_ok=True)
    manifest = _read_manifest(destination)
    recorded = manifest.get(member_id)
    if recorded is not None:
        recorded_path = destination / recorded
        if recorded_path.is_file():
            return recorded_path

    claimed = {relative for owner, relative in manifest.items() if owner != member_id}
    existing = _find_member(destination, member_id, claimed)
    if existing is not None:
        _remember_member(destination, manifest, member_id, existing)
        return existing

    downloader = cfg.source_obj.get_downloader()
    downloader.download(destination, instance_ids=[member_id])
    found = _find_member(destination, member_id, claimed)
    if found is None:
        raise FileNotFoundError(
            f"source download did not produce {member_id} under {destination}"
        )
    _remember_member(destination, manifest, member_id, found)
    return found


def _read_cache(members_path: Path, listing_path: Path) -> Listing | None:
    members = members_path.read_text(encoding="utf-8").splitlines()
    try:
        payload = json.loads(listing_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    sha256 = payload.get("sha256")
    listed_at = payload.get("listed_at")
    pins = payload.get("pins")
    if not isinstance(sha256, str) or not isinstance(listed_at, str):
        return None
    if not isinstance(pins, list) or sha256 != _members_sha256(members):
        return None
    return Listing(
        members=members,
        sha256=sha256,
        listed_at=listed_at,
        pins=pins,
    )


def _members_sha256(members: list[str]) -> str:
    payload = "\n".join(members).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _leaf_sources(source: Any) -> list[Any]:
    if getattr(source, "source", None) == "composite":
        return list(source.sources)
    return [source]


def _pin_leaf(leaf: Any) -> dict[str, Any]:
    kind = leaf.source
    if kind == "zenodo":
        return {"source": "zenodo", "record_id": leaf.record_id}
    if kind == "huggingface":
        return {
            "source": "huggingface",
            "repo_id": leaf.repo_id,
            "revision": leaf.revision,
        }
    if kind in {"http", "dropbox"}:
        size, etag, last_modified = _remote_pin(leaf.url)
        return {
            "source": kind,
            "url": leaf.url,
            "size": size,
            "etag": etag,
            "last_modified": last_modified,
        }
    if kind == "github":
        return _github_pin(leaf.repo_id)
    payload = leaf.model_dump(mode="json")
    payload.pop("source", None)
    return {"source": kind, **payload}


def _github_pin(repo_id: str) -> dict[str, Any]:
    """Pin a GitHub repo to the default branch's current commit.

    The public API is unauthenticated. A failed request is stored as null
    fields plus a note, so listing still finishes.
    """
    commit, commit_error = _github_commit(repo_id)
    branch, branch_error = _github_default_branch(repo_id)
    pin: dict[str, Any] = {
        "source": "github",
        "repo_id": repo_id,
        "commit": commit,
        "branch": branch,
    }
    errors = [message for message in (commit_error, branch_error) if message]
    if errors:
        pin["note"] = "GitHub API request failed: " + "; ".join(errors)
    return pin


def _github_commit(repo_id: str) -> tuple[str | None, str | None]:
    url = f"{_GITHUB_API}/{repo_id}/commits/HEAD"
    try:
        response = requests.get(
            url,
            headers={
                "Accept": "application/vnd.github.sha",
                "User-Agent": "med-image-index",
            },
            timeout=(10, 30),
        )
    except requests.RequestException as exc:
        return None, _request_error(exc)
    try:
        response.raise_for_status()
        return _commit_sha(response), None
    except (requests.RequestException, ValueError) as exc:
        return None, _request_error(exc)
    finally:
        response.close()


def _commit_sha(response: requests.Response) -> str:
    text = response.text.strip()
    # The sha media type returns the hash itself. A JSON body still has .sha.
    if text.startswith("{"):
        payload = response.json()
        sha = payload.get("sha") if isinstance(payload, dict) else None
    else:
        sha = text
    if not isinstance(sha, str) or _COMMIT_SHA.fullmatch(sha) is None:
        raise ValueError(f"commit SHA was {text[:80]!r}")
    return sha


def _github_default_branch(repo_id: str) -> tuple[str | None, str | None]:
    url = f"{_GITHUB_API}/{repo_id}"
    try:
        response = requests.get(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "med-image-index",
            },
            timeout=(10, 30),
        )
    except requests.RequestException as exc:
        return None, _request_error(exc)
    try:
        response.raise_for_status()
        payload = response.json()
        branch = payload.get("default_branch") if isinstance(payload, dict) else None
        if not isinstance(branch, str) or not branch.strip():
            raise ValueError("response had no default branch")
        return branch.strip(), None
    except (requests.RequestException, ValueError) as exc:
        return None, _request_error(exc)
    finally:
        response.close()


def _request_error(exc: Exception) -> str:
    message = " ".join(str(exc).split())
    if not message:
        return exc.__class__.__name__
    if message.startswith(exc.__class__.__name__):
        return message
    return f"{exc.__class__.__name__}: {message}"


def _remote_pin(url: str) -> tuple[int | None, str | None, str | None]:
    """Read size, ETag and Last-Modified from a one-byte ranged GET.

    Size is the total in ``Content-Range`` (``bytes 0-0/<total>``). A missing
    header is stored as None. Redirects are followed.
    """
    response = requests.get(
        url,
        headers={"Range": "bytes=0-0"},
        allow_redirects=True,
        timeout=(10, 30),
    )
    try:
        response.raise_for_status()
        headers = response.headers
        return (
            _content_range_total(headers.get("Content-Range")),
            _header_or_none(headers.get("ETag")),
            _header_or_none(headers.get("Last-Modified")),
        )
    finally:
        response.close()


def _content_range_total(header: str | None) -> int | None:
    if not header:
        return None
    match = _CONTENT_RANGE_TOTAL.search(header.strip())
    if match is None:
        return None
    return int(match.group(1))


def _header_or_none(value: str | None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


# Which fetched path belongs to which member id. Two legends can share a
# filename (dataset.json in every Medical Decathlon task); without this,
# the basename match returns the first one for every task.
_MANIFEST_NAME = ".member-paths.json"


def _read_manifest(dest_dir: Path) -> dict[str, str]:
    path = dest_dir / _MANIFEST_NAME
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(payload, dict):
        return {}
    return {
        str(member_id): str(relative)
        for member_id, relative in payload.items()
        if isinstance(member_id, str) and isinstance(relative, str)
    }


def _remember_member(
    dest_dir: Path,
    manifest: dict[str, str],
    member_id: str,
    found: Path,
) -> None:
    relative = found.relative_to(dest_dir).as_posix()
    if manifest.get(member_id) == relative:
        return
    manifest[member_id] = relative
    (dest_dir / _MANIFEST_NAME).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _find_member(
    dest_dir: Path,
    member_id: str,
    claimed: set[str] | None = None,
) -> Path | None:
    direct = dest_dir / member_id
    if direct.is_file():
        return direct

    taken = claimed or set()
    basename = PurePosixPath(member_id).name
    suffix_matches: list[Path] = []
    basename_matches: list[Path] = []
    if not dest_dir.exists():
        return None
    for path in dest_dir.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(dest_dir).as_posix()
        if relative == _MANIFEST_NAME or relative in taken:
            continue
        if relative == member_id or relative.endswith("/" + member_id):
            suffix_matches.append(path)
        elif path.name == basename:
            basename_matches.append(path)

    def _shortest(paths: list[Path]) -> Path:
        return min(paths, key=lambda item: len(item.as_posix()))

    if suffix_matches:
        return _shortest(suffix_matches)
    if basename_matches:
        return _shortest(basename_matches)
    return None
