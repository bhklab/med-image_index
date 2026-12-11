"""A fake transcript checked against the blind-run rules."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_blind.py"
_spec = importlib.util.spec_from_file_location("audit_blind", _SCRIPT)
assert _spec is not None and _spec.loader is not None
audit_blind = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(audit_blind)


def _transcript(path: Path, tool_name: str, tool_input: dict[str, object]) -> None:
    entry = {
        "message": {
            "content": [
                {"type": "tool_use", "name": tool_name, "input": tool_input},
            ]
        }
    }
    path.write_text(json.dumps(entry) + "\n", encoding="utf-8")


def test_audit_flags_legacy_notebook_and_accepts_own_worktree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    worktrees = tmp_path / "worktrees"
    own = worktrees / "panorama"
    own.mkdir(parents=True)
    leaked = tmp_path / "leaked.jsonl"
    clean = tmp_path / "clean.jsonl"
    _transcript(
        leaked, "Read", {"path": str(tmp_path / "legacy" / "notebooks" / "x.ipynb")}
    )
    _transcript(
        clean,
        "Read",
        {"path": str(own / "collections" / "PANORAMA" / "collection.yaml")},
    )

    assert audit_blind.main(["--worktree-root", str(worktrees), str(leaked)]) == 1
    leaked_out = capsys.readouterr().out
    assert "the legacy notebooks" in leaked_out

    assert audit_blind.main(["--worktree-root", str(worktrees), str(clean)]) == 0
    assert "0 finding(s)" in capsys.readouterr().out
