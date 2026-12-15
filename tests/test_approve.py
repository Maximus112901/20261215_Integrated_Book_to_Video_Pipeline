"""Approval by question and answer (ADR 0003): a record needs a matching receipt."""

import json
from pathlib import Path

import pytest

from factory.application.approve import (
    ProposalError,
    answer_in_terminal,
    apply_approvals,
    propose,
)
from factory.application.approve_batch import (
    BatchItem,
    answer_batch_in_terminal,
    propose_batch,
)
from factory.domain.approval import Answer, ApplyResult
from factory.infrastructure.approval_files import (
    JsonBatchStore,
    JsonProposalStore,
    JsonReceiptStore,
    RepositoryHasher,
    TomlRecordWriter,
)

PICTURE = "assets/books/demo/interior/scene-1.svg"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    picture = tmp_path / PICTURE
    picture.parent.mkdir(parents=True)
    picture.write_text("<svg/>", encoding="utf-8")
    return tmp_path


def _stores(root: Path):
    return JsonProposalStore(root), JsonReceiptStore(root), RepositoryHasher(root)


def _apply(root: Path):
    proposals, receipts, hasher = _stores(root)
    return apply_approvals(proposals, receipts, hasher, TomlRecordWriter(root))


def _propose_art(root: Path) -> None:
    proposals, _, hasher = _stores(root)
    propose("scene-1", "art-approval", PICTURE, {}, proposals, hasher)


def test_no_receipt_writes_no_record(root: Path):
    _propose_art(root)
    assert [item.result for item in _apply(root)] == [ApplyResult.NO_RECEIPT]
    assert not (root / "video/config/art-approvals.toml").exists()


def test_approved_proposal_writes_one_record_and_closes(root: Path):
    _propose_art(root)
    proposals, receipts, _ = _stores(root)
    answer_in_terminal("scene-1", Answer.APPROVE, "2026-12-15", proposals, receipts)
    assert [item.result for item in _apply(root)] == [ApplyResult.APPLIED]
    text = (root / "video/config/art-approvals.toml").read_text(encoding="utf-8")
    assert 'path = "assets/books/demo/interior/scene-1.svg"' in text
    assert "approved_on = 2026-12-15" in text
    assert _apply(root) == []  # a second run changes nothing


def test_changed_file_voids_the_receipt(root: Path):
    _propose_art(root)
    proposals, receipts, _ = _stores(root)
    answer_in_terminal("scene-1", Answer.APPROVE, "2026-12-15", proposals, receipts)
    (root / PICTURE).write_text("<svg>changed</svg>", encoding="utf-8")
    assert [item.result for item in _apply(root)] == [ApplyResult.VOID]
    assert not (root / "video/config/art-approvals.toml").exists()


@pytest.mark.parametrize(
    ("answer", "expected"),
    [(Answer.REJECT, ApplyResult.REJECTED), (Answer.NEEDS_CHANGE, ApplyResult.NEEDS_CHANGE)],
)
def test_rejected_item_stays_unapproved(root: Path, answer: Answer, expected: ApplyResult):
    _propose_art(root)
    proposals, receipts, _ = _stores(root)
    answer_in_terminal("scene-1", answer, "2026-12-15", proposals, receipts)
    assert [item.result for item in _apply(root)] == [expected]
    assert not (root / "video/config/art-approvals.toml").exists()


def test_video_approval_appends_to_the_design_video_licences(root: Path):
    proposals, receipts, hasher = _stores(root)
    propose("scene-1", "video-approval", PICTURE, {"basis": "owner said so"}, proposals, hasher)
    answer_in_terminal("scene-1", Answer.APPROVE, "2026-12-15", proposals, receipts)
    _apply(root)
    text = (root / "assets/books/demo/video/LICENCES.toml").read_text(encoding="utf-8")
    assert 'picture = "scene-1.svg"' in text
    assert 'approved_by = "owner"' in text


def test_video_approval_without_basis_is_refused(root: Path):
    proposals, receipts, hasher = _stores(root)
    propose("scene-1", "video-approval", PICTURE, {}, proposals, hasher)
    answer_in_terminal("scene-1", Answer.APPROVE, "2026-12-15", proposals, receipts)
    with pytest.raises(ValueError, match="basis"):
        _apply(root)


@pytest.mark.parametrize(
    ("approval_id", "kind", "file"),
    [
        ("Bad Id", "art-approval", PICTURE),
        ("ok", "nonsense", PICTURE),
        ("ok", "art-approval", "book/missing.svg"),
        ("ok", "art-approval", "../outside.svg"),
    ],
)
def test_bad_proposals_are_refused(root: Path, approval_id: str, kind: str, file: str):
    proposals, _, hasher = _stores(root)
    with pytest.raises(ProposalError):
        propose(approval_id, kind, file, {}, proposals, hasher)


def test_receipt_with_a_bad_hash_is_refused(root: Path):
    _propose_art(root)
    folder = root / "approvals/receipts"
    folder.mkdir(parents=True)
    (folder / "scene-1.json").write_text(
        json.dumps({"sha256": "zz", "answer": "approve", "answered_on": "2026-12-15"}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="SHA-256"):
        _apply(root)


SECOND = "assets/books/demo/interior/scene-2.svg"


def _batch_root(root: Path) -> Path:
    (root / SECOND).write_text("<svg id='2'/>", encoding="utf-8")
    return root


def _propose_batch(root: Path, items: list[BatchItem] | None = None):
    proposals, _, hasher = _stores(root)
    items = items or [BatchItem("art-approval", PICTURE), BatchItem("art-approval", SECOND)]
    return propose_batch("sheet-1", items, proposals, JsonBatchStore(root), hasher)


def test_batch_answer_approves_every_member(root: Path):
    _batch_root(root)
    batch = _propose_batch(root)
    proposals, receipts, _ = _stores(root)
    answer_batch_in_terminal(
        batch.batch_id, Answer.APPROVE, "2026-12-15", JsonBatchStore(root), proposals, receipts
    )
    assert [item.result for item in _apply(root)] == [ApplyResult.APPLIED] * 2
    assert (root / "approvals/proposals/sheet-1.md").is_file()


def test_changed_file_voids_only_its_own_item(root: Path):
    _batch_root(root)
    batch = _propose_batch(root)
    proposals, receipts, _ = _stores(root)
    answer_batch_in_terminal(
        batch.batch_id, Answer.APPROVE, "2026-12-15", JsonBatchStore(root), proposals, receipts
    )
    (root / SECOND).write_text("<svg id='changed'/>", encoding="utf-8")
    assert [item.result for item in _apply(root)] == [ApplyResult.APPLIED, ApplyResult.VOID]


def test_rejected_batch_approves_nothing(root: Path):
    _batch_root(root)
    batch = _propose_batch(root)
    proposals, receipts, _ = _stores(root)
    answer_batch_in_terminal(
        batch.batch_id, Answer.REJECT, "2026-12-15", JsonBatchStore(root), proposals, receipts
    )
    assert [item.result for item in _apply(root)] == [ApplyResult.REJECTED] * 2
    assert not (root / "video/config/art-approvals.toml").exists()


def test_empty_batch_is_refused(root: Path):
    with pytest.raises(ProposalError):
        _propose_batch(root, items=[])


def test_batch_id_that_fails_the_id_rule_is_refused(root: Path):
    proposals, _, hasher = _stores(root)
    with pytest.raises(ProposalError):
        propose_batch(
            "Bad Id", [BatchItem("art-approval", PICTURE)], proposals, JsonBatchStore(root), hasher
        )
