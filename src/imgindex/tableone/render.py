"""Write the table-one report for one collection under ``build/``."""

from __future__ import annotations

import html
import json
from pathlib import Path

import pandas as pd
from tabulate import tabulate

from imgindex.tableone.build import BuildResult
from imgindex.tableone.normalise import Folded
from tableone import TableOne

_COUNT_ORDER = ("patients", "studies", "series", "images", "masks")


def render(
    result: BuildResult, out_dir: str | Path, collection_dir: str | Path
) -> None:
    """Write the csv, markdown and html reports. Sidecars are read, not written."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(out_dir / "tableone_patients.csv", result.patients)
    _write_csv(out_dir / "tableone_units.csv", result.units)

    header = _header(result, Path(collection_dir))
    markdown = _markdown_doc(result, header)
    document = _html_doc(result, header)
    (out_dir / "tableone.md").write_text(markdown, encoding="utf-8")
    (out_dir / "tableone.html").write_text(document, encoding="utf-8")


def _write_csv(path: Path, table: TableOne | None) -> None:
    if table is None:
        if path.exists():
            path.unlink()
        return

    table.to_csv(path)


def _header(result: BuildResult, collection_dir: Path) -> list[str]:
    lines = [f"collection: {result.name}", f"kind: {result.kind}"]
    extra = sorted(key for key in result.counts if key not in _COUNT_ORDER)
    for key in (*_COUNT_ORDER, *extra):
        if key in result.counts:
            lines.append(f"{key}: {result.counts[key]}")

    if result.patients is not None:
        lines.append(
            f"{result.patients_title}: per {result.patients_unit} (n={result.patients_n})"
        )
    if result.units is not None:
        grouped = ""
        if result.units_groupby:
            grouped = f", grouped by {result.units_groupby}"
        lines.append(
            f"{result.units_title}: per {result.units_unit} "
            f"(n={result.units_n}){grouped}"
        )

    lines.extend(_sidecars(collection_dir))
    return lines


def _sidecars(collection_dir: Path) -> list[str]:
    lines: list[str] = []
    provenance = _read_json(collection_dir / "provenance.json")
    if provenance is not None:
        licence = provenance.get("licence")
        spdx = licence.get("spdx") if isinstance(licence, dict) else licence
        if spdx:
            lines.append(f"licence: {spdx}")
        citation = provenance.get("citation")
        if citation:
            lines.append(f"citation: {_one_line(citation)}")
        built_at = provenance.get("built_at")
        if built_at:
            lines.append(f"built_at: {built_at}")

    source = _read_json(collection_dir / "source.json")
    if source is not None:
        host = source.get("host")
        if host:
            lines.append(f"host: {_one_line(host)}")
        description = source.get("description")
        if description:
            lines.append(f"description: {_one_line(description)[:300]}")

    return lines


def _markdown_doc(result: BuildResult, header: list[str]) -> str:
    parts = [f"# {result.name}", ""]
    for line in header:
        parts.append(f"- {line}")
    parts.append("")
    _append_markdown_section(parts, result.patients_title, result.patients)
    _append_markdown_section(parts, result.units_title, result.units)
    if result.warnings:
        parts.extend(["## Warnings", ""])
        parts.extend(f"- {warning}" for warning in result.warnings)
        parts.append("")
    if result.folded:
        parts.extend(["## Folded", ""])
        parts.extend(f"- {_folded_line(item)}" for item in result.folded)
        parts.append("")

    return "\n".join(parts).rstrip() + "\n"


def _append_markdown_section(
    parts: list[str],
    title: str | None,
    table: TableOne | None,
) -> None:
    if table is None or title is None:
        return

    parts.extend([f"## {title}", "", _markdown_table(table), ""])


def _markdown_table(table: TableOne) -> str:
    frame = table.tableone.reset_index()
    # Flatten first: on grouped tables the columns are a MultiIndex, and a
    # rename keyed on the first level would not touch them.
    names = [_flat_column(column) for column in frame.columns]
    if isinstance(table.tableone.index, pd.MultiIndex) and len(names) >= 2:
        names[0] = "variable"
        names[1] = "value"
    frame.columns = names
    rendered = tabulate(frame, headers="keys", tablefmt="github", showindex=False)
    return str(rendered)


def _html_doc(result: BuildResult, header: list[str]) -> str:
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{html.escape(result.name)}</title>",
        "</head>",
        "<body>",
        f"<h1>{html.escape(result.name)}</h1>",
        "<ul>",
    ]
    parts.extend(f"<li>{html.escape(line)}</li>" for line in header)
    parts.append("</ul>")
    _append_html_section(parts, result.patients_title, result.patients)
    _append_html_section(parts, result.units_title, result.units)
    if result.warnings or result.folded:
        parts.extend(["<h2>Notes</h2>", "<ul>"])
        parts.extend(f"<li>{html.escape(warning)}</li>" for warning in result.warnings)
        parts.extend(
            f"<li>{html.escape(_folded_line(item))}</li>" for item in result.folded
        )
        parts.append("</ul>")

    parts.extend(["</body>", "</html>"])
    return "\n".join(parts) + "\n"


def _append_html_section(
    parts: list[str],
    title: str | None,
    table: TableOne | None,
) -> None:
    if table is None or title is None:
        return

    parts.append(f"<h2>{html.escape(title)}</h2>")
    # ``to_html`` already escapes cell text. The heading above is escaped
    # separately because it is not part of that table.
    parts.append(table.to_html())


def _folded_line(item: Folded) -> str:
    return (
        f"{item.variable}: {item.n_levels} levels folded into "
        f'"Other ({item.n_levels} levels)"'
    )


def _flat_column(column: object) -> str:
    if isinstance(column, tuple):
        parts = [str(part) for part in column if str(part) not in {"", "nan"}]
        # The section header already says what the table is grouped by.
        if parts and parts[0].startswith("Grouped by "):
            parts = parts[1:]
        return " ".join(parts)

    return str(column)


def _one_line(value: object) -> str:
    return " ".join(str(value).split())


def _read_json(path: Path) -> dict[str, object] | None:
    if not path.is_file():
        return None

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return None

    return data
