"""Composition root: the one place that knows every layer and wires concrete classes together."""

import argparse
import re
import sys
from pathlib import Path

from factory.adapters.console_report import describe
from factory.application.sync_book import sync_book
from factory.domain.sync import FAILED_STATUS
from factory.infrastructure.child_processes import ChildPackImporter, ChildPackWriter

ROOT = Path(__file__).resolve().parents[2]
# The slug becomes part of a path and a command, so only the form that the book allows passes.
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="factory", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    sync = commands.add_parser(
        "sync", help="write the video packs of a book and import them, changing only what differs"
    )
    sync.add_argument("--book", required=True, help="slug of the book")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if SLUG.fullmatch(args.book) is None:
        print(f"error: {args.book!r} is not a book slug", file=sys.stderr)
        return FAILED_STATUS
    report = sync_book(args.book, ChildPackWriter(ROOT), ChildPackImporter(ROOT))
    print("\n".join(describe(report)))
    return report.exit_status


if __name__ == "__main__":
    sys.exit(main())
