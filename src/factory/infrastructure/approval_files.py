"""Files for approvals: proposals and receipts as JSON, records as appended TOML (ADR 0003).

`.claude/hooks/record_receipt.py` writes receipts in the format of `JsonReceiptStore`. Both
sides are plain JSON on purpose, because the hook runs without this package.
"""

import hashlib
import json
from datetime import date
from pathlib import Path, PurePosixPath

from factory.domain.approval import (
    ART_APPROVAL,
    CONCEPT,
    LIKENESS,
    SHA256,
    VIDEO_APPROVAL,
    Answer,
    Batch,
    Proposal,
    Receipt,
)
from factory.infrastructure.likeness_records import add_likeness

PROPOSALS = Path("approvals/proposals")
BATCHES = Path("approvals/batches")
RECEIPTS = Path("approvals/receipts")
ART_APPROVALS_FILE = Path("video/config/art-approvals.toml")


def _load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return data


class JsonProposalStore:
    def __init__(self, root: Path) -> None:
        self._folder = root / PROPOSALS

    def save(self, proposal: Proposal) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        data = {
            "approval_id": proposal.approval_id,
            "kind": proposal.kind,
            "file": proposal.file,
            "sha256": proposal.sha256,
            "fields": proposal.fields,
            "applied": False,
        }
        path = self._folder / f"{proposal.approval_id}.json"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def list_open(self) -> list[Proposal]:
        if not self._folder.exists():
            return []
        found = []
        for path in sorted(self._folder.glob("*.json")):
            data = _load(path)
            if data.get("applied"):
                continue
            found.append(
                Proposal(
                    data["approval_id"],
                    data["kind"],
                    data["file"],
                    data["sha256"],
                    dict(data.get("fields", {})),
                )
            )
        return found

    def mark_applied(self, approval_id: str) -> None:
        path = self._folder / f"{approval_id}.json"
        data = _load(path)
        data["applied"] = True
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class JsonBatchStore:
    """A batch is a JSON list of member ids. The sheet is Markdown for the owner to open.

    `.claude/hooks/record_receipt.py` reads the same JSON, because the hook runs without this
    package.
    """

    def __init__(self, root: Path) -> None:
        self._folder = root / BATCHES
        self._sheets = root / PROPOSALS

    def save(self, batch: Batch, sheet: str) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        self._sheets.mkdir(parents=True, exist_ok=True)
        data = {"batch_id": batch.batch_id, "member_ids": list(batch.member_ids)}
        (self._folder / f"{batch.batch_id}.json").write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
        (self._sheets / f"{batch.batch_id}.md").write_text(sheet, encoding="utf-8")

    def find(self, batch_id: str) -> Batch | None:
        path = self._folder / f"{batch_id}.json"
        if not path.exists():
            return None
        data = _load(path)
        return Batch(batch_id, tuple(str(member) for member in data["member_ids"]))


class JsonReceiptStore:
    def __init__(self, root: Path) -> None:
        self._folder = root / RECEIPTS

    def find(self, approval_id: str) -> Receipt | None:
        path = self._folder / f"{approval_id}.json"
        if not path.exists():
            return None
        data = _load(path)
        sha256 = data.get("sha256", "")
        if not isinstance(sha256, str) or SHA256.fullmatch(sha256) is None:
            raise ValueError(f"receipt {approval_id} holds no valid SHA-256")
        return Receipt(approval_id, sha256, Answer(data["answer"]), str(data["answered_on"]))

    def save(self, receipt: Receipt) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        data = {
            "approval_id": receipt.approval_id,
            "sha256": receipt.sha256,
            "answer": receipt.answer.value,
            "answered_on": receipt.answered_on,
        }
        path = self._folder / f"{receipt.approval_id}.json"
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class RepositoryHasher:
    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def sha256_of(self, file: str) -> str | None:
        path = (self._root / file).resolve()
        # A proposal must not point outside the repository.
        if self._root not in path.parents or not path.is_file():
            return None
        return hashlib.sha256(path.read_bytes()).hexdigest()


def _quote(text: str) -> str:
    # A JSON string is a valid TOML basic string for the text that the fields hold.
    return json.dumps(text, ensure_ascii=False)


class TomlRecordWriter:
    """Appends one `[[approval]]` entry, or adds one likeness record to a licence entry. It never
    edits or removes an existing entry."""

    def __init__(self, root: Path) -> None:
        self._root = root

    def check(self, proposal: Proposal) -> None:
        """Refuse a proposal that `write` could not apply, so the owner is not asked for nothing."""
        if proposal.kind == LIKENESS:
            self._likeness_text(proposal, date.today().isoformat())
        elif proposal.kind == CONCEPT:
            self._concept_text(proposal)

    def write(self, proposal: Proposal, answered_on: str) -> None:
        if proposal.kind == CONCEPT:
            target, updated = self._concept_text(proposal)
            if updated is not None:
                target.write_bytes(updated.encode("utf-8"))
            return
        if proposal.kind == LIKENESS:
            target, updated = self._likeness_text(proposal, answered_on)
            # Bytes, so the file keeps its line endings.
            target.write_bytes(updated.encode("utf-8"))
            return
        if proposal.kind == ART_APPROVAL:
            target, entry = self._art_entry(proposal, answered_on)
        elif proposal.kind == VIDEO_APPROVAL:
            target, entry = self._video_entry(proposal, answered_on)
        else:
            raise ValueError(f"unknown kind {proposal.kind!r}")
        path = self._root / target
        existing = path.read_text(encoding="utf-8") if path.exists() else ""
        if f'sha256 = "{proposal.sha256}"' in existing:
            return
        separator = "" if not existing or existing.endswith("\n\n") else "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(existing + separator + entry, encoding="utf-8")

    def _art_entry(self, proposal: Proposal, answered_on: str) -> tuple[Path, str]:
        parts = PurePosixPath(proposal.file).parts
        if parts[0] != "assets":
            raise ValueError("an art approval covers a file under assets/ (ADR 0008)")
        entry = (
            "[[approval]]\n"
            f"path = {_quote('/'.join(parts))}\n"
            f'sha256 = "{proposal.sha256}"\n'
            f"approved_on = {answered_on}\n"
        )
        return ART_APPROVALS_FILE, entry

    def _video_entry(self, proposal: Proposal, answered_on: str) -> tuple[Path, str]:
        parts = PurePosixPath(proposal.file).parts
        if len(parts) < 4 or parts[:2] != ("assets", "books"):
            raise ValueError("a video approval covers a file under assets/books/<slug>/")
        basis = proposal.fields.get("basis", "")
        if not basis:
            raise ValueError("a video approval needs a `basis` field")
        target = Path(*parts[:3]) / "video" / "LICENCES.toml"
        entry = (
            "[[approval]]\n"
            f"picture = {_quote(parts[-1])}\n"
            f'sha256 = "{proposal.sha256}"\n'
            "video_use = true\n"
            f"video_use_basis = {_quote(basis)}\n"
            'approved_by = "owner"\n'
            f"approved_on = {answered_on}\n"
        )
        return target, entry

    def _likeness_text(self, proposal: Proposal, answered_on: str) -> tuple[Path, str]:
        parts = PurePosixPath(proposal.file).parts
        if len(parts) < 3 or parts[0] != "assets":
            raise ValueError("a likeness record covers a picture under assets/ (ADR 0008)")
        # Each picture has its record in the LICENCES.toml of its own folder.
        target = self._root.joinpath(*parts[:-1]) / "LICENCES.toml"
        if not target.is_file():
            raise ValueError(f"{'/'.join(parts[:-1])}/LICENCES.toml does not exist")
        updated = add_likeness(
            target.read_bytes().decode("utf-8"),
            parts[-1],
            proposal.fields.get("compared_with", ""),
            answered_on,
        )
        return target, updated

    def _concept_text(self, proposal: Proposal) -> tuple[Path, str | None]:
        """The concept file with its status set to approved, or None when it already is.

        The book's own rule is that only a proposed concept becomes approved (`research/concepts.py`
        `_NEXT`). This writer repeats that rule, because the factory never imports the book. It
        writes the text the book writes: indent 1, keys in file order, a final newline.
        """
        parts = PurePosixPath(proposal.file).parts
        if len(parts) != 4 or parts[:3] != ("book", "research", "concepts"):
            raise ValueError("a concept approval covers book/research/concepts/<id>.json")
        if not parts[-1].endswith(".json"):
            raise ValueError("a concept approval covers book/research/concepts/<id>.json")
        target = self._root.joinpath(*parts)
        data = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{proposal.file} is not a JSON object")
        status = data.get("status")
        if status == "approved":
            return target, None
        if status != "proposed":
            raise ValueError(f"a concept that is {status!r} cannot be approved here")
        data["status"] = "approved"
        return target, json.dumps(data, indent=1, ensure_ascii=False) + "\n"
