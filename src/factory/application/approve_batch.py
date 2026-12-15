"""One question for many approvals: propose a batch, answer it, apply it (ADR 0003, amendment)."""

from dataclasses import dataclass

from factory.application.approval_ports import (
    BatchStore,
    FileHasher,
    ProposalStore,
    ReceiptStore,
    RecordWriter,
)
from factory.application.approve import ProposalError, propose
from factory.domain.approval import APPROVAL_ID, LIKENESS, Answer, Batch, Proposal, Receipt


@dataclass(frozen=True)
class BatchItem:
    kind: str
    file: str
    basis: str = ""
    compared_with: str = ""  # Only a likeness item uses it.


def propose_batch(
    batch_id: str,
    items: list[BatchItem],
    proposals: ProposalStore,
    batches: BatchStore,
    hasher: FileHasher,
    writer: RecordWriter | None = None,
) -> Batch:
    if not items:
        raise ProposalError("a batch needs at least one item")
    member_ids = tuple(f"{batch_id}-{number}" for number in range(1, len(items) + 1))
    if APPROVAL_ID.fullmatch(batch_id) is None or APPROVAL_ID.fullmatch(member_ids[-1]) is None:
        raise ProposalError(f"{batch_id!r} is not a batch id")
    made = [
        propose(
            member_id,
            item.kind,
            item.file,
            _fields(item),
            proposals,
            hasher,
            writer,
        )
        for member_id, item in zip(member_ids, items, strict=True)
    ]
    batch = Batch(batch_id, member_ids)
    batches.save(batch, render_sheet(batch_id, made))
    return batch


def _fields(item: BatchItem) -> dict[str, str]:
    fields = {"basis": item.basis} if item.basis else {}
    if item.compared_with:
        fields["compared_with"] = item.compared_with
    return fields


def render_sheet(batch_id: str, proposals: list[Proposal]) -> str:
    """The review sheet: one link for each file, so the owner looks at all of them in one pass."""
    lines = [
        f"# Review sheet {batch_id}",
        "",
        "| Item | Kind | File | SHA-256 |",
        "|---|---|---|---|",
    ]
    for proposal in proposals:
        link = f"[{proposal.file}](../../{proposal.file})"
        lines.append(
            f"| {proposal.approval_id} | {proposal.kind} | {link} | {proposal.sha256[:12]} |"
        )
    for proposal in proposals:
        if proposal.kind == LIKENESS:
            lines += _likeness_section(proposal)
    lines += ["", f"Ask one question that starts [approve:{batch_id}]."]
    return "\n".join(lines) + "\n"


def _likeness_section(proposal: Proposal) -> list[str]:
    """The picture and the check text, so the owner sees what the record will say."""
    return [
        "",
        f"## {proposal.approval_id}: likeness of {proposal.file}",
        "",
        f"![{proposal.file}](../../{proposal.file})",
        "",
        f"Compared with: {proposal.fields.get('compared_with', '')}",
        "",
        "Approving signs the record as the owner. Claude ran the check and could not run a",
        "reverse image search.",
    ]


def answer_batch_in_terminal(
    batch_id: str,
    answer: Answer,
    answered_on: str,
    batches: BatchStore,
    proposals: ProposalStore,
    receipts: ReceiptStore,
) -> list[Receipt]:
    """Fallback when the question hook is not available: one typed answer covers every member."""
    batch = batches.find(batch_id)
    if batch is None:
        raise ProposalError(f"no batch {batch_id!r}")
    open_by_id = {item.approval_id: item for item in proposals.list_open()}
    saved = []
    for member_id in batch.member_ids:
        if member_id in open_by_id:
            receipt = Receipt(member_id, open_by_id[member_id].sha256, answer, answered_on)
            receipts.save(receipt)
            saved.append(receipt)
    return saved
