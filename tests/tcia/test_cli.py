"""TCIA command line. The indexer is replaced so nothing calls NBIA."""

from __future__ import annotations

import sys
import types

import pytest

from imgindex.tcia.cli import main


@pytest.fixture
def fake_index(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    created: list[object] = []

    class FakeIndexTCIA:
        def __init__(self, output_path: str) -> None:
            self.output_path = output_path
            self.since: str | None = None
            self.apply: bool | None = None
            created.append(self)

        def run(self, since: str, *, apply: bool = True) -> None:
            self.since = since
            self.apply = apply

    module = types.ModuleType("imgindex.tcia.index")
    module.IndexTCIA = FakeIndexTCIA
    monkeypatch.setitem(sys.modules, "imgindex.tcia.index", module)
    return created


def test_since_calls_run_with_apply(fake_index: list[object]) -> None:
    assert main(["--since", "01/11/2026"]) == 0
    indexer = fake_index[0]
    assert indexer.output_path == "data/tcia/index"
    assert indexer.since == "01/11/2026"
    assert indexer.apply is True


def test_dry_run_sets_apply_false(fake_index: list[object]) -> None:
    assert main(["--since", "01/11/2026", "--dry-run"]) == 0
    assert fake_index[0].apply is False


def test_output_is_passed_through(fake_index: list[object]) -> None:
    assert main(["--since", "01/11/2026", "--output", "custom/index"]) == 0
    assert fake_index[0].output_path == "custom/index"


def test_bad_date_exits(fake_index: list[object]) -> None:
    with pytest.raises(SystemExit) as caught:
        main(["--since", "2026-11-01"])
    assert caught.value.code != 0
    assert fake_index == []
