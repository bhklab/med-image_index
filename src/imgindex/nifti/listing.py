"""List a collection's remote members and fetch small metadata files."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shutil
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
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
# Written by fetch_member before each member had its own folder.
_LEGACY_MANIFEST_NAME = ".member-paths.json"
# How imgnet's list_archives starts the warning for an archive it skips.
_SKIPPED_ARCHIVE = "Failed to list members of "


class SkippedArchiveError(Exception):
    """The source has archives whose files are missing from the listing."""

    def __init__(self, skipped: list[str]) -> None:
        self.skipped = skipped
        count = len(skipped)
        noun = "archive" if count == 1 else "archives"
        super().__init__(
            f"{count} {noun} could not be listed, so the index would be "
            f"missing files: {' | '.join(skipped)}"
        )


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

    Raises ``SkippedArchiveError``, and caches nothing, when an archive in
    the source could not be listed.
    """
    root = Path(build_dir)
    members_path = root / _MEMBERS_NAME
    listing_path = root / _LISTING_NAME
    if not relist and members_path.is_file() and listing_path.is_file():
        cached = _read_cache(members_path, listing_path)
        if cached is not None:
            return cached

    downloader = cfg.source_obj.get_downloader()
    with _skipped_archives() as skipped:
        members = sorted(set(downloader.members))
    if skipped:
        raise SkippedArchiveError(skipped)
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


@contextmanager
def _skipped_archives() -> Iterator[list[str]]:
    """Collect the archives imgnet skips while the block runs.

    imgnet warns about an archive it cannot list and carries on without it.
    The warning is the only sign, so it is read from imgnet's logger, which
    is kept at WARNING or lower meanwhile.
    """
    skipped: list[str] = []

    class Collector(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            # structlog passes the message as a dict.
            event = record.msg
            text = event.get("event") if isinstance(event, dict) else event
            if str(text).startswith(_SKIPPED_ARCHIVE):
                skipped.append(str(text).removesuffix("; skipping it"))

    logger = logging.getLogger("imgnet")
    level = logger.level
    collector = Collector(level=logging.WARNING)
    logger.addHandler(collector)
    logger.setLevel(min(level, logging.WARNING))
    try:
        yield skipped
    finally:
        logger.setLevel(level)
        logger.removeHandler(collector)


def fetch_member(
    cfg: CollectionConfig,
    member_id: str,
    dest_dir: str | Path,
) -> Path:
    """Download one member id under ``dest_dir`` and return its local path.

    Each member is downloaded into a folder of its own, named from the member
    id, and a file is only ever returned from that folder. So
    ``Task01/dataset.json`` is never returned for ``Task03/dataset.json``,
    even when the downloader drops folders and both land as
    ``dataset.json``. A later call for the same id reuses the file. The
    download goes to a ``.partial`` folder first, so a failed download is
    not reused.
    """
    member_dir = Path(dest_dir) / _member_folder(member_id)
    if member_dir.is_dir():
        cached = _locate_downloads(member_dir, [member_id])[member_id]
        if cached is not None:
            return cached
        shutil.rmtree(member_dir)
    else:
        adopted = _adopt_recorded_file(Path(dest_dir), member_id, member_dir)
        if adopted is not None:
            return adopted

    partial = member_dir.with_name(member_dir.name + ".partial")
    if partial.exists():
        shutil.rmtree(partial)
    partial.mkdir(parents=True)
    downloader = cfg.source_obj.get_downloader()
    downloader.download(partial, instance_ids=[member_id])
    if _locate_downloads(partial, [member_id])[member_id] is None:
        raise FileNotFoundError(
            f"source download did not produce {member_id} under {partial}"
        )
    partial.rename(member_dir)
    found = _locate_downloads(member_dir, [member_id])[member_id]
    assert found is not None
    return found


def _adopt_recorded_file(
    dest_dir: Path,
    member_id: str,
    member_dir: Path,
) -> Path | None:
    """Copy a file from the old flat layout into ``member_dir``, if trusted.

    Before each member had its own folder, ``dest_dir/.member-paths.json``
    recorded which file belonged to which member. Only a file recorded for
    this exact member id is adopted. Unrecorded files could belong to any
    member with the same basename and are downloaded again instead. The old
    file is copied, not moved, so the old layout is left as it was.
    """
    manifest_path = dest_dir / _LEGACY_MANIFEST_NAME
    if not manifest_path.is_file():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    relative = manifest.get(member_id) if isinstance(manifest, dict) else None
    if not isinstance(relative, str):
        return None
    source = dest_dir / relative
    rel_path = PurePosixPath(relative)
    if rel_path.is_absolute() or ".." in rel_path.parts or not source.is_file():
        return None
    target = member_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return _locate_downloads(member_dir, [member_id])[member_id]


def _member_folder(member_id: str) -> str:
    """A folder name unique to ``member_id`` that is still readable."""
    readable = re.sub(r"[^A-Za-z0-9._-]+", "_", member_id).strip("._")[:80]
    digest = hashlib.sha256(member_id.encode("utf-8")).hexdigest()[:12]
    return f"{readable}-{digest}"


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
def _locate_downloads(
    download_dir: Path,
    member_ids: list[str],
) -> dict[str, Path | None]:
    """Match each member of one download call to the file that call wrote.

    ``download_dir`` must hold only that call's output. A file at the
    member's path, or ending in it, wins. A basename match is only for
    downloaders that drop folders, and only when it is unambiguous: one
    member of the call has that basename and one written file has it.
    """
    files = sorted(path for path in download_dir.rglob("*") if path.is_file())
    relative = {path: path.relative_to(download_dir).as_posix() for path in files}
    owners = Counter(PurePosixPath(member).name for member in member_ids)
    located: dict[str, Path | None] = {}
    for member in member_ids:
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
