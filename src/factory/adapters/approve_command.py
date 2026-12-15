"""The `factory approve` command: argument checks and plain text output (ADR 0003)."""

import sys
from datetime import date

from factory.application.approval_ports import (
    BatchStore,
    FileHasher,
    ProposalStore,
    ReceiptStore,
    RecordWriter,
)
from factory.application.approve import ProposalError, answer_in_terminal, apply_approvals, propose
from factory.application.approve_batch import BatchItem, answer_batch_in_terminal, propose_batch
from factory.domain.approval import LIKENESS, Answer
from factory.domain.sync import FAILED_STATUS, OK_STATUS

CHOICES = {"a": Answer.APPROVE, "r": Answer.REJECT, "n": Answer.NEEDS_CHANGE}


def run_approve(
    args,
    proposals: ProposalStore,
    receipts: ReceiptStore,
    hasher: FileHasher,
    writer: RecordWriter,
    batches: BatchStore,
) -> int:
    try:
        if args.step == "propose":
            fields = {"basis": args.basis} if args.basis else {}
            if args.compared_with:
                fields["compared_with"] = args.compared_with
            item = propose(args.id, args.kind, args.file, fields, proposals, hasher, writer)
            print(f"proposed {item.approval_id}: {item.file} sha256 {item.sha256[:12]}")
            print(f"ask with the question text starting [approve:{item.approval_id}]")
        elif args.step == "propose-batch":
            items = [_parse_item(text, args.compared_with) for text in args.item]
            batch = propose_batch(args.id, items, proposals, batches, hasher, writer)
            print(f"proposed batch {batch.batch_id}: {len(batch.member_ids)} items")
            print(f"open approvals/proposals/{batch.batch_id}.md, then ask with the question")
            print(f"text starting [approve:{batch.batch_id}]")
        elif args.step == "list":
            for item in proposals.list_open():
                print(f"{item.approval_id}  {item.kind}  {item.file}")
        elif args.step == "answer":
            return _answer(args.id, proposals, receipts, batches)
        else:
            for applied in apply_approvals(proposals, receipts, hasher, writer):
                print(f"{applied.approval_id}: {applied.result.value}")
            return OK_STATUS
    except (ProposalError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return FAILED_STATUS
    return OK_STATUS


def _parse_item(text: str, compared_with: str = "") -> BatchItem:
    kind, separator, rest = text.partition("=")
    file, _, basis = rest.partition("=")
    if not separator or not file:
        raise ValueError(f"{text!r} is not kind=file or kind=file=basis")
    return BatchItem(kind, file, basis, compared_with if kind == LIKENESS else "")


def _answer(
    approval_id: str, proposals: ProposalStore, receipts: ReceiptStore, batches: BatchStore
) -> int:
    # A terminal with a person at the keyboard is the proof. A pipe or an agent shell has none.
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("error: `approve answer` needs an interactive terminal", file=sys.stderr)
        return FAILED_STATUS
    choice = input(f"{approval_id}: (a)pprove, (r)eject or (n)eeds change? ").strip().lower()
    if choice not in CHOICES:
        print("error: no answer recorded", file=sys.stderr)
        return FAILED_STATUS
    today = date.today().isoformat()
    if batches.find(approval_id) is not None:
        saved = answer_batch_in_terminal(
            approval_id, CHOICES[choice], today, batches, proposals, receipts
        )
        print(f"recorded {CHOICES[choice].value} for {len(saved)} items of {approval_id}")
        return OK_STATUS
    receipt = answer_in_terminal(approval_id, CHOICES[choice], today, proposals, receipts)
    print(f"recorded {receipt.answer.value} for {approval_id}")
    return OK_STATUS
