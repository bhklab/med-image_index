"""Command line for the TCIA indexer."""

from __future__ import annotations

import argparse
import datetime


def _since_date(value: str) -> str:
    """Accept a date in ``dd/mm/yyyy`` and return it unchanged."""
    try:
        datetime.datetime.strptime(value, "%d/%m/%Y")
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"expected a date dd/mm/yyyy, got {value!r}"
        ) from exc
    return value


def main(argv: list[str] | None = None) -> int:
    """Index TCIA series updated since a date.

    ``--dry-run`` summarizes the update and does not download or write.
    """
    parser = argparse.ArgumentParser(
        prog="python -m imgindex.tcia",
        description="Index new TCIA collections.",
    )
    parser.add_argument(
        "--since",
        type=_since_date,
        required=True,
        help="Date in format dd/mm/yyyy.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Summarize new data without downloading series or writing the index.",
    )
    parser.add_argument(
        "--output",
        default="data/tcia/index",
        help="Directory for the TCIA index (default: data/tcia/index).",
    )
    args = parser.parse_args(argv)

    from imgindex.tcia.index import IndexTCIA

    IndexTCIA(output_path=args.output).run(
        since=args.since,
        apply=not args.dry_run,
    )
    return 0
