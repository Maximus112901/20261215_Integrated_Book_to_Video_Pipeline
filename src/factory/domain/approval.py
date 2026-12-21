"""What the owner can approve, and when an answer still counts (ADR 0003).

A proposal approves nothing. A receipt records one answer for one file with one SHA-256.
Only a matching receipt lets `apply` write a record.
"""

import re
from dataclasses import dataclass, field
from enum import Enum

# The id becomes a file name and part of a question, so only this form passes.
APPROVAL_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
SHA256 = re.compile(r"[0-9a-f]{64}")

ART_APPROVAL = "art-approval"
VIDEO_APPROVAL = "video-approval"
LIKENESS = "likeness"
CONCEPT = "concept"
KINDS = (ART_APPROVAL, VIDEO_APPROVAL, LIKENESS, CONCEPT)


class Answer(Enum):
    APPROVE = "approve"
    REJECT = "reject"
    NEEDS_CHANGE = "needs-change"


class ApplyResult(Enum):
    APPLIED = "applied"
    NO_RECEIPT = "no-receipt"
    REJECTED = "rejected"
    NEEDS_CHANGE = "needs-change"
    VOID = "void"  # The file changed after the owner answered.


@dataclass(frozen=True)
class Proposal:
    approval_id: str
    kind: str
    file: str  # From the repository root, with forward slashes.
    sha256: str
    fields: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Batch:
    """Several proposals that the owner answers with one question. Each member keeps its own
    file and SHA-256, so a changed file voids only its own item."""

    batch_id: str
    member_ids: tuple[str, ...]


@dataclass(frozen=True)
class Receipt:
    approval_id: str
    sha256: str
    answer: Answer
    answered_on: str


def judge(proposal: Proposal, receipt: Receipt | None, current_sha256: str) -> ApplyResult:
    """Decide what a proposal may become. A changed file voids any receipt, even an approval."""
    if receipt is None:
        return ApplyResult.NO_RECEIPT
    if receipt.sha256 != proposal.sha256 or current_sha256 != proposal.sha256:
        return ApplyResult.VOID
    if receipt.answer is Answer.REJECT:
        return ApplyResult.REJECTED
    if receipt.answer is Answer.NEEDS_CHANGE:
        return ApplyResult.NEEDS_CHANGE
    return ApplyResult.APPLIED
