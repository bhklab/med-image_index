#!/usr/bin/env python3
"""Audit blind re-index transcripts for access outside the job.

The preToolUse hook only sees what the editor sends it. This checks subagent
transcripts after the fact: denied topics, other worktrees, and local tools
that never name the job's worktree.

Usage:
    python scripts/audit_blind.py --worktree-root ROOT TRANSCRIPT.jsonl ...

``--worktree-root`` is the directory that contains the per-job worktrees.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LOCAL_TOOLS = {
    "Shell",
    "Read",
    "Grep",
    "Glob",
    "Write",
    "StrReplace",
    "Delete",
    "EditNotebook",
}
SCRATCH_PREFIXES = ("/tmp/", "/.cursor/projects/")
SHARED_WORKTREE_DIRS = {".hf-noauth", ".gh-noauth", ".no-published-index"}
SIBLING_REPOS = ("med-imagenet", "med-imagetools", "med-imagenet-dashboard")

# Matched against the whole tool input. Machine paths are added from
# --worktree-root so this file stays portable.
BLIND_DENIED_PATTERNS = [
    (r"legacy[/\\]|\.ipynb", "the legacy notebooks"),
    (r"\.local/share/med-imagenet", "the published index"),
    # Slash-anchored: an editor project folder can also end in "-med-image-index".
    (r"/med-image-index\b|bhklab2026", "the published index"),
    (r"IMGNET_INDEX_DIR|--published", "the published index"),
    (
        r"\bgit\s+(log|show|grep|checkout|switch|restore|stash|reflog|cat-file|"
        r"archive|worktree|branch|blame|rev-list|ls-tree|fetch|pull)\b",
        "git history and other branches",
    ),
]


def checkout_patterns(worktree_root: Path) -> list[tuple[str, str]]:
    """Deny patterns that mention the main checkout or a sibling repo."""
    projects_root = worktree_root.parent
    main_checkout = re.escape(str(projects_root / "med-image_index"))
    siblings = "|".join(re.escape(name) for name in SIBLING_REPOS)
    root = re.escape(str(projects_root))
    return [
        (rf"{main_checkout}(/|\"|'|\s|$)", "the main checkout"),
        (rf"{root}/(?:{siblings})(?:/|\"|'|\s|$)", "other repositories"),
    ]


def worktree_slugs(text: str, worktree_root: Path) -> set[str]:
    """Slugs under ``worktree_root`` named in ``text``, ignoring shared dirs."""
    found = set(
        re.findall(
            rf"{re.escape(str(worktree_root))}/([^/\s\"'\\]+)",
            text,
        )
    )
    return found - SHARED_WORKTREE_DIRS


def audit(transcript: Path, worktree_root: Path) -> list[str]:
    """Return findings for one JSONL transcript."""
    findings: list[str] = []
    patterns = [*BLIND_DENIED_PATTERNS, *checkout_patterns(worktree_root)]
    own_slug: str | None = None
    for line in transcript.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        content = entry.get("message", {}).get("content") or []
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            tool_name = str(block.get("name", ""))
            tool_text = json.dumps(block.get("input"))
            findings.extend(
                _findings_for_call(
                    tool_name,
                    tool_text,
                    patterns,
                    worktree_root,
                    own_slug,
                )
            )
            mentioned = worktree_slugs(tool_text, worktree_root)
            if own_slug is None and len(mentioned) == 1:
                own_slug = next(iter(mentioned))
    return findings


def _findings_for_call(
    tool_name: str,
    tool_text: str,
    patterns: list[tuple[str, str]],
    worktree_root: Path,
    own_slug: str | None,
) -> list[str]:
    findings: list[str] = []
    for pattern, what in patterns:
        if re.search(pattern, tool_text, flags=re.IGNORECASE):
            findings.append(f"{tool_name}: {what}: {tool_text[:160]}")

    mentioned = worktree_slugs(tool_text, worktree_root)
    if own_slug is None and len(mentioned) == 1:
        own_slug = next(iter(mentioned))
    if mentioned - {own_slug}:
        findings.append(f"{tool_name}: another worktree: {tool_text[:160]}")

    uses_scratch = any(prefix in tool_text for prefix in SCRATCH_PREFIXES)
    if tool_name in LOCAL_TOOLS and not mentioned and not uses_scratch:
        findings.append(f"{tool_name}: no worktree path: {tool_text[:160]}")
    return findings


def main(argv: list[str] | None = None) -> int:
    """Audit transcripts. Exit 1 when any finding is reported or a file is missing."""
    parser = argparse.ArgumentParser(
        prog="python scripts/audit_blind.py",
        description="Audit blind re-index transcripts against the blind rules.",
    )
    parser.add_argument(
        "--worktree-root",
        type=Path,
        required=True,
        help="Directory that contains the per-job worktrees",
    )
    parser.add_argument(
        "transcripts",
        nargs="+",
        type=Path,
        help="Subagent transcript JSONL files",
    )
    args = parser.parse_args(argv)

    exit_code = 0
    for transcript in args.transcripts:
        if not transcript.is_file():
            print(f"no transcript at {transcript}", file=sys.stderr)
            exit_code = 1
            continue
        findings = audit(transcript, args.worktree_root)
        print(f"{transcript.name}: {len(findings)} finding(s)")
        for finding in findings:
            print(f"  - {finding}")
        if findings:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
