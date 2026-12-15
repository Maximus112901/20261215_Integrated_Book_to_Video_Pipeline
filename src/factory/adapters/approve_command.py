"""The `factory approve` command: argument checks and plain text output (ADR 0003)."""

import sys
from datetime import date

from factory.application.approval_ports import (
    FileHasher,
    ProposalStore,
    ReceiptStore,
    RecordWriter,
)
from factory.application.approve import ProposalError, answer_in_terminal, apply_approvals, propose
from factory.domain.approval import Answer
from factory.domain.sync import FAILED_STATUS, OK_STATUS

CHOICES = {"a": Answer.APPROVE, "r": Answer.REJECT, "n": Answer.NEEDS_CHANGE}


def run_approve(
    args,
    proposals: ProposalStore,
    receipts: ReceiptStore,
    hasher: FileHasher,
    writer: RecordWriter,
) -> int:
    try:
        if args.step == "propose":
            fields = {"basis": args.basis} if args.basis else {}
            item = propose(args.id, args.kind, args.file, fields, proposals, hasher)
            print(f"proposed {item.approval_id}: {item.file} sha256 {item.sha256[:12]}")
            print(f"ask with the question text starting [approve:{item.approval_id}]")
        elif args.step == "list":
            for item in proposals.list_open():
                print(f"{item.approval_id}  {item.kind}  {item.file}")
        elif args.step == "answer":
            return _answer(args.id, proposals, receipts)
        else:
            for applied in apply_approvals(proposals, receipts, hasher, writer):
                print(f"{applied.approval_id}: {applied.result.value}")
            return OK_STATUS
    except (ProposalError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return FAILED_STATUS
    return OK_STATUS


def _answer(approval_id: str, proposals: ProposalStore, receipts: ReceiptStore) -> int:
    # A terminal with a person at the keyboard is the proof. A pipe or an agent shell has none.
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("error: `approve answer` needs an interactive terminal", file=sys.stderr)
        return FAILED_STATUS
    choice = input(f"{approval_id}: (a)pprove, (r)eject or (n)eeds change? ").strip().lower()
    if choice not in CHOICES:
        print("error: no answer recorded", file=sys.stderr)
        return FAILED_STATUS
    receipt = answer_in_terminal(
        approval_id, CHOICES[choice], date.today().isoformat(), proposals, receipts
    )
    print(f"recorded {receipt.answer.value} for {approval_id}")
    return OK_STATUS
