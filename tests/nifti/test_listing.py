"""Member listing and single-member fetch, with the network patched out."""

from __future__ import annotations

from pathlib import Path

import pytest
import requests
from imgnet.collections.source import (
    CompositeSource,
    GitHubSource,
    HttpSource,
    ZenodoSource,
)

from imgindex.nifti.config import load_config
from imgindex.nifti.listing import fetch_member, list_members
from imgindex.nifti.report import render_report

SHA = "b" * 40


class FakeDownloader:
    def __init__(self, members: list[str]) -> None:
        self._members = members
        self.member_reads = 0
        self.downloads = 0

    @property
    def members(self) -> list[str]:
        self.member_reads += 1
        return list(self._members)

    def download(
        self,
        output_path: Path,
        instance_ids: list[str] | None = None,
    ) -> None:
        self.downloads += 1
        output_path = Path(output_path)
        for member_id in instance_ids or []:
            target = output_path / "nested" / Path(member_id).name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(member_id, encoding="utf-8")


class FakeResponse:
    def __init__(self, headers: dict[str, str]) -> None:
        self.headers = headers
        self.closed = False

    def raise_for_status(self) -> None:
        return None

    def close(self) -> None:
        self.closed = True


def _zenodo_config(tmp_path: Path):
    path = tmp_path / "collection.yaml"
    path.write_text(
        """
name: Totalsegmentator
category: human
source:
  source: zenodo
  file_type: nifti
  record_id: "22688904"
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
patterns:
  scan: "{ImageID}/ct.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
        encoding="utf-8",
    )
    return load_config(path)


def test_members_are_sorted_unique_and_cached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeDownloader(["b.nii.gz", "a.nii.gz", "a.nii.gz", "c/d.nii.gz"])
    monkeypatch.setattr(ZenodoSource, "get_downloader", lambda self: fake)
    cfg = _zenodo_config(tmp_path)
    build_dir = tmp_path / "build"

    first = list_members(cfg, build_dir)
    second = list_members(cfg, build_dir)
    assert fake.member_reads == 1
    assert first.members == ["a.nii.gz", "b.nii.gz", "c/d.nii.gz"]
    assert second == first
    assert (build_dir / "members.txt").read_text(encoding="utf-8") == (
        "a.nii.gz\nb.nii.gz\nc/d.nii.gz\n"
    )
    assert first.sha256
    assert first.pins == [{"source": "zenodo", "record_id": "22688904"}]
    assert "T" in first.listed_at

    list_members(cfg, build_dir, relist=True)
    assert fake.member_reads == 2


def test_http_pin_from_range_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: dict[str, object] = {}

    def fake_get(url: str, headers: dict[str, str] | None = None, **kwargs: object):
        seen["url"] = url
        seen["headers"] = headers
        seen["allow_redirects"] = kwargs.get("allow_redirects")
        return FakeResponse(
            {
                "Content-Range": "bytes 0-0/99",
                "Content-Length": "1",
                "ETag": '"abc"',
                "Last-Modified": "Wed, 21 Oct 2015 07:28:00 GMT",
            }
        )

    monkeypatch.setattr(
        "imgindex.nifti.listing.requests.get",
        fake_get,
    )
    monkeypatch.setattr(
        HttpSource,
        "get_downloader",
        lambda self: FakeDownloader(["labels.tar/a.nii.gz", "a.nii.gz"]),
    )
    path = tmp_path / "collection.yaml"
    path.write_text(
        """
name: Remote
category: human
source:
  source: http
  file_type: nifti
  url: https://example.com/labels.tar.gz
licence:
  spdx: null
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
  note: no SPDX id on the landing page
patterns:
  scan: "{ImageID}.nii.gz"
modality:
  constant: MR
roi_names:
  constant: liver
""",
        encoding="utf-8",
    )
    listing = list_members(load_config(path), tmp_path / "build")
    assert seen["url"] == "https://example.com/labels.tar.gz"
    assert seen["headers"] == {"Range": "bytes=0-0"}
    assert seen["allow_redirects"] is True
    assert listing.pins == [
        {
            "source": "http",
            "url": "https://example.com/labels.tar.gz",
            "size": 99,
            "etag": '"abc"',
            "last_modified": "Wed, 21 Oct 2015 07:28:00 GMT",
        }
    ]
    assert listing.members == ["a.nii.gz", "labels.tar/a.nii.gz"]


def test_composite_pins_one_per_leaf(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_get(url: str, headers: dict[str, str] | None = None, **kwargs: object):
        return FakeResponse({})

    monkeypatch.setattr("imgindex.nifti.listing.requests.get", fake_get)
    monkeypatch.setattr(
        CompositeSource,
        "get_downloader",
        lambda self: FakeDownloader(["scan.nii.gz"]),
    )
    path = tmp_path / "collection.yaml"
    path.write_text(
        f"""
name: CancerVerse
category: synthetic
source:
  source: composite
  file_type: nifti
  sources:
    - source: huggingface
      file_type: nifti
      repo_id: org/cancerverse
      revision: {SHA}
    - source: http
      file_type: nifti
      url: https://example.com/labels.tar.gz
licence:
  spdx: CC-BY-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
patterns:
  scan: "{{ImageID}}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: liver
""",
        encoding="utf-8",
    )
    listing = list_members(load_config(path), tmp_path / "build")
    assert listing.pins[0] == {
        "source": "huggingface",
        "repo_id": "org/cancerverse",
        "revision": SHA,
    }
    assert listing.pins[1]["source"] == "http"
    assert listing.pins[1]["size"] is None
    assert listing.pins[1]["etag"] is None
    assert listing.pins[1]["last_modified"] is None


class FullPathDownloader(FakeDownloader):
    """Writes each member at its own relative path, as imgnet does for tars."""

    def download(
        self,
        output_path: Path,
        instance_ids: list[str] | None = None,
    ) -> None:
        self.downloads += 1
        output_path = Path(output_path)
        for member_id in instance_ids or []:
            target = output_path / member_id
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(member_id, encoding="utf-8")


def test_fetch_member_does_not_reuse_another_member_with_the_same_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FullPathDownloader([])
    monkeypatch.setattr(ZenodoSource, "get_downloader", lambda self: fake)
    cfg = _zenodo_config(tmp_path)
    dest = tmp_path / "fetched"

    brain = fetch_member(cfg, "Task01_BrainTumour/dataset.json", dest)
    liver = fetch_member(cfg, "Task03_Liver/dataset.json", dest)

    assert fake.downloads == 2
    assert brain.read_text(encoding="utf-8") == "Task01_BrainTumour/dataset.json"
    assert liver.read_text(encoding="utf-8") == "Task03_Liver/dataset.json"


def test_fetch_member_caches_and_finds_basename(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeDownloader(["meta.csv"])
    monkeypatch.setattr(ZenodoSource, "get_downloader", lambda self: fake)
    cfg = _zenodo_config(tmp_path)
    dest = tmp_path / "fetched"

    first = fetch_member(cfg, "tables/meta.csv", dest)
    second = fetch_member(cfg, "tables/meta.csv", dest)
    assert fake.downloads == 1
    assert first == second
    assert first.name == "meta.csv"
    assert first.read_text(encoding="utf-8") == "tables/meta.csv"


class _GitHubResponse:
    def __init__(
        self,
        *,
        text: str = "",
        payload: dict[str, object] | None = None,
        status: int = 200,
    ) -> None:
        self.text = text
        self._payload = payload
        self.status = status
        self.closed = False

    def raise_for_status(self) -> None:
        if self.status >= 400:
            raise requests.HTTPError(f"{self.status} Server Error")

    def json(self) -> dict[str, object] | None:
        return self._payload

    def close(self) -> None:
        self.closed = True


def _github_config(tmp_path: Path):
    path = tmp_path / "collection.yaml"
    path.write_text(
        """
name: PANORAMA
category: human
source:
  source: github
  file_type: nifti
  repo_id: DIAGNijmegen/panorama_labels
licence:
  spdx: CC-BY-NC-4.0
  evidence_url: https://example.com/licence
  checked_on: 2026-12-07
patterns:
  scan: "{ImageID}.nii.gz"
modality:
  constant: CT
roi_names:
  constant: pancreas
""",
        encoding="utf-8",
    )
    return load_config(path)


def test_github_pin_records_default_branch_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[str, str | None]] = []

    def fake_get(url: str, headers: dict[str, str] | None = None, **kwargs: object):
        accept = None if headers is None else headers.get("Accept")
        seen.append((url, accept))
        if url.endswith("/commits/HEAD"):
            return _GitHubResponse(text=SHA + "\n")
        return _GitHubResponse(payload={"default_branch": "main"})

    monkeypatch.setattr("imgindex.nifti.listing.requests.get", fake_get)
    monkeypatch.setattr(
        GitHubSource,
        "get_downloader",
        lambda self: FakeDownloader(["labels/a.nii.gz"]),
    )
    cfg = _github_config(tmp_path)
    listing = list_members(cfg, tmp_path / "build")
    assert listing.pins == [
        {
            "source": "github",
            "repo_id": "DIAGNijmegen/panorama_labels",
            "commit": SHA,
            "branch": "main",
        }
    ]
    assert seen == [
        (
            "https://api.github.com/repos/DIAGNijmegen/panorama_labels/commits/HEAD",
            "application/vnd.github.sha",
        ),
        (
            "https://api.github.com/repos/DIAGNijmegen/panorama_labels",
            "application/vnd.github+json",
        ),
    ]
    text = render_report(
        cfg,
        listing,
        None,
        published_dir=None,
        spotcheck=None,
    )
    assert f"commit={SHA}" in text
    assert "branch=main" in text


def test_github_pin_reads_sha_from_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_get(url: str, headers: dict[str, str] | None = None, **kwargs: object):
        if url.endswith("/commits/HEAD"):
            return _GitHubResponse(
                text='{"sha": "' + SHA + '"}',
                payload={"sha": SHA},
            )
        return _GitHubResponse(payload={"default_branch": "master"})

    monkeypatch.setattr("imgindex.nifti.listing.requests.get", fake_get)
    monkeypatch.setattr(
        GitHubSource,
        "get_downloader",
        lambda self: FakeDownloader(["a.nii.gz"]),
    )
    listing = list_members(_github_config(tmp_path), tmp_path / "build")
    assert listing.pins[0]["commit"] == SHA
    assert listing.pins[0]["branch"] == "master"
    assert "note" not in listing.pins[0]


def test_github_pin_survives_an_api_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_get(url: str, headers: dict[str, str] | None = None, **kwargs: object):
        raise requests.ConnectionError("timed out")

    monkeypatch.setattr("imgindex.nifti.listing.requests.get", fake_get)
    monkeypatch.setattr(
        GitHubSource,
        "get_downloader",
        lambda self: FakeDownloader(["a.nii.gz"]),
    )
    cfg = _github_config(tmp_path)
    listing = list_members(cfg, tmp_path / "build")
    assert listing.pins == [
        {
            "source": "github",
            "repo_id": "DIAGNijmegen/panorama_labels",
            "commit": None,
            "branch": None,
            "note": (
                "GitHub API request failed: "
                "ConnectionError: timed out; ConnectionError: timed out"
            ),
        }
    ]
    text = render_report(cfg, listing, None, published_dir=None, spotcheck=None)
    assert "commit=none" in text
    assert "branch=none" in text
    assert "GitHub API request failed" in text
