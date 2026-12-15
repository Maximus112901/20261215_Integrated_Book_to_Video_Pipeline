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
from factory.domain.approval import Answer, ApplyResult
from factory.infrastructure.approval_files import (
    JsonProposalStore,
    JsonReceiptStore,
    RepositoryHasher,
    TomlRecordWriter,
)

PICTURE = "book/designs/demo/interior/scene-1.svg"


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
    assert 'path = "designs/demo/interior/scene-1.svg"' in text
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
    text = (root / "book/designs/demo/video/LICENCES.toml").read_text(encoding="utf-8")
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
