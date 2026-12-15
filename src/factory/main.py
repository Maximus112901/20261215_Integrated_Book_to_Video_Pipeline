"""Composition root: the one place that knows every layer and wires concrete classes together."""

import argparse
import re
import sys
from pathlib import Path

from factory.adapters.approve_command import run_approve
from factory.adapters.console_report import describe, describe_stages
from factory.application.stage_status import stage_status
from factory.application.sync_book import sync_book
from factory.domain.sync import FAILED_STATUS
from factory.infrastructure.approval_files import (
    JsonBatchStore,
    JsonProposalStore,
    JsonReceiptStore,
    RepositoryHasher,
    TomlRecordWriter,
)
from factory.infrastructure.child_processes import ChildPackImporter, ChildPackWriter
from factory.infrastructure.stage_files import RepositoryStageFiles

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
    status = commands.add_parser(
        "status", help="show which stages of a book are done, stale or missing"
    )
    status.add_argument("--book", required=True, help="slug of the book")
    status.add_argument("--flow", choices=("book", "video"), help="show one flow only")
    approve = commands.add_parser(
        "approve", help="record the owner's approvals from answered questions (ADR 0003)"
    )
    steps = approve.add_subparsers(dest="step", required=True)
    propose = steps.add_parser("propose", help="prepare one item for a question")
    propose.add_argument("--id", required=True)
    propose.add_argument("--kind", required=True)
    propose.add_argument("--file", required=True, help="path from the repository root")
    propose.add_argument("--basis", default="", help="why the use is allowed (video-approval)")
    propose.add_argument(
        "--compared-with", default="", help="what Claude compared and searched (likeness)"
    )
    batch = steps.add_parser("propose-batch", help="prepare many items for one question")
    batch.add_argument("--id", required=True)
    batch.add_argument(
        "--item", action="append", required=True, help="kind=file or kind=file=basis, repeatable"
    )
    batch.add_argument(
        "--compared-with",
        default="",
        help="what Claude compared and searched, for every likeness item (likeness)",
    )
    answer = steps.add_parser("answer", help="the owner answers in a terminal (fallback)")
    answer.add_argument("--id", required=True)
    steps.add_parser("apply", help="write a record for each approved proposal")
    steps.add_parser("list", help="show the open proposals")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "approve":
        return run_approve(
            args,
            JsonProposalStore(ROOT),
            JsonReceiptStore(ROOT),
            RepositoryHasher(ROOT),
            TomlRecordWriter(ROOT),
            JsonBatchStore(ROOT),
        )
    if SLUG.fullmatch(args.book) is None:
        print(f"error: {args.book!r} is not a book slug", file=sys.stderr)
        return FAILED_STATUS
    if args.command == "status":
        results = stage_status(args.book, RepositoryStageFiles(ROOT), args.flow)
        print("\n".join(describe_stages(args.book, results)))
        return 0
    report = sync_book(args.book, ChildPackWriter(ROOT), ChildPackImporter(ROOT))
    print("\n".join(describe(report)))
    return report.exit_status


if __name__ == "__main__":
    sys.exit(main())
