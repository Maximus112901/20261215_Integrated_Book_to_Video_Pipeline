"""What `approve` needs from the file system. The infrastructure layer implements these."""

from typing import Protocol

from factory.domain.approval import Batch, Proposal, Receipt


class ProposalStore(Protocol):
    def save(self, proposal: Proposal) -> None: ...

    def list_open(self) -> list[Proposal]:
        """Proposals that no record has been written for."""
        ...

    def mark_applied(self, approval_id: str) -> None: ...


class ReceiptStore(Protocol):
    def find(self, approval_id: str) -> Receipt | None: ...

    def save(self, receipt: Receipt) -> None: ...


class FileHasher(Protocol):
    def sha256_of(self, file: str) -> str | None:
        """The SHA-256 of a repository file, or None when it is missing."""
        ...


class RecordWriter(Protocol):
    def check(self, proposal: Proposal) -> None:
        """Raise ValueError when `write` could not apply this proposal."""
        ...

    def write(self, proposal: Proposal, answered_on: str) -> None:
        """Append the owner's record for an approved proposal. Never write the same record twice."""
        ...


class BatchStore(Protocol):
    def save(self, batch: Batch, sheet: str) -> None:
        """Store the batch and its review sheet."""
        ...

    def find(self, batch_id: str) -> Batch | None: ...
