"""The three steps of approval: propose, answer in the terminal, apply (ADR 0003)."""

from dataclasses import dataclass

from factory.application.approval_ports import (
    FileHasher,
    ProposalStore,
    ReceiptStore,
    RecordWriter,
)
from factory.domain.approval import (
    APPROVAL_ID,
    KINDS,
    LIKENESS,
    Answer,
    ApplyResult,
    Proposal,
    Receipt,
    judge,
)


class ProposalError(ValueError):
    """The proposal cannot be made. The message says why, for the owner."""


@dataclass(frozen=True)
class AppliedItem:
    approval_id: str
    result: ApplyResult


def propose(
    approval_id: str,
    kind: str,
    file: str,
    fields: dict[str, str],
    store: ProposalStore,
    hasher: FileHasher,
    writer: RecordWriter | None = None,
) -> Proposal:
    if APPROVAL_ID.fullmatch(approval_id) is None:
        raise ProposalError(f"{approval_id!r} is not an approval id")
    if kind not in KINDS:
        raise ProposalError(f"unknown kind {kind!r}, expected one of {', '.join(KINDS)}")
    sha256 = hasher.sha256_of(file)
    if sha256 is None:
        raise ProposalError(f"{file} does not exist")
    proposal = Proposal(approval_id, kind, file, sha256, dict(fields))
    if kind == LIKENESS and not fields.get("compared_with", "").strip():
        raise ProposalError("a likeness proposal needs compared_with: what Claude compared")
    if writer is not None:
        writer.check(proposal)  # Do not ask the owner about a record that cannot be written.
    store.save(proposal)
    return proposal


def answer_in_terminal(
    approval_id: str,
    answer: Answer,
    answered_on: str,
    proposals: ProposalStore,
    receipts: ReceiptStore,
) -> Receipt:
    """Fallback when the question hook is not available: the owner types the answer."""
    matches = [item for item in proposals.list_open() if item.approval_id == approval_id]
    if not matches:
        raise ProposalError(f"no open proposal {approval_id!r}")
    receipt = Receipt(approval_id, matches[0].sha256, answer, answered_on)
    receipts.save(receipt)
    return receipt


def apply_approvals(
    proposals: ProposalStore,
    receipts: ReceiptStore,
    hasher: FileHasher,
    writer: RecordWriter,
) -> list[AppliedItem]:
    """Write a record for each open proposal that has a matching approval. Leave the others."""
    outcome: list[AppliedItem] = []
    for proposal in proposals.list_open():
        receipt = receipts.find(proposal.approval_id)
        current = hasher.sha256_of(proposal.file) or ""
        result = judge(proposal, receipt, current)
        if result is ApplyResult.APPLIED and receipt is not None:
            writer.write(proposal, receipt.answered_on)
            proposals.mark_applied(proposal.approval_id)
        outcome.append(AppliedItem(proposal.approval_id, result))
    return outcome
