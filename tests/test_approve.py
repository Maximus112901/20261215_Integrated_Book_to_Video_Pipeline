"""Approval by question and answer (ADR 0003): a record needs a matching receipt."""

import json
import tomllib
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


# --- likeness records (ADR 0003) ---

RIG_FILE = "assets/rigs/demo/character_full.svg"
LICENCES = """# The demo rig.

[[asset]]
file = "character_full.svg"
source = "traced"
licence = "model-traced"
commercial_use = true

[[asset.part]]
name = "full"
seed = 1

[[asset]]
file = "arm_left.svg"
source = "traced"
licence = "model-traced"
commercial_use = true
likeness_of = "character_full.svg"
"""
CHECK = "Searched for look-alike detectives; no reverse image search run."


@pytest.fixture
def rig_root(tmp_path: Path) -> Path:
    folder = tmp_path / "assets/rigs/demo"
    folder.mkdir(parents=True)
    (folder / "character_full.svg").write_text("<svg/>", encoding="utf-8")
    (folder / "LICENCES.toml").write_text(LICENCES, encoding="utf-8", newline="\n")
    return tmp_path


def _propose_likeness(root: Path, compared_with: str = CHECK) -> None:
    proposals, _, hasher = _stores(root)
    propose(
        "rig-1",
        "likeness",
        RIG_FILE,
        {"compared_with": compared_with},
        proposals,
        hasher,
        TomlRecordWriter(root),
    )


def _approve(root: Path, approval_id: str = "rig-1") -> None:
    proposals, receipts, _ = _stores(root)
    answer_in_terminal(approval_id, Answer.APPROVE, "2026-12-16", proposals, receipts)


def _licences(root: Path) -> dict:
    return tomllib.loads((root / "assets/rigs/demo/LICENCES.toml").read_text(encoding="utf-8"))


def test_likeness_needs_a_receipt(rig_root: Path):
    _propose_likeness(rig_root)
    assert [item.result for item in _apply(rig_root)] == [ApplyResult.NO_RECEIPT]
    assert "likeness" not in _licences(rig_root)["asset"][0]


def test_approved_likeness_is_written_as_the_owner(rig_root: Path):
    _propose_likeness(rig_root)
    _approve(rig_root)
    assert [item.result for item in _apply(rig_root)] == [ApplyResult.APPLIED]
    data = _licences(rig_root)
    record = data["asset"][0]["likeness"]
    assert record["checked_by"] == "owner"
    assert str(record["checked_on"]) == "2026-12-16"
    assert record["result"] == "unlike"
    assert record["compared_with"].startswith(CHECK)
    assert "approved by the owner by question and answer" in record["compared_with"]
    assert "likeness" not in data["asset"][1]  # the other entry is untouched
    assert data["asset"][0]["part"][0]["seed"] == 1


def test_likeness_keeps_every_other_byte(rig_root: Path):
    _propose_likeness(rig_root)
    _approve(rig_root)
    _apply(rig_root)
    after = (rig_root / "assets/rigs/demo/LICENCES.toml").read_text(encoding="utf-8")
    start = after.index("[asset.likeness]")
    end = after.index("[[asset]]", start)
    assert after[:start] + after[end:] == LICENCES


def test_second_record_is_refused_and_nothing_changes(rig_root: Path):
    _propose_likeness(rig_root)
    _approve(rig_root)
    _apply(rig_root)
    before = (rig_root / "assets/rigs/demo/LICENCES.toml").read_bytes()
    proposals, _, hasher = _stores(rig_root)
    with pytest.raises(ValueError, match="already has a likeness record"):
        propose(
            "rig-2",
            "likeness",
            RIG_FILE,
            {"compared_with": CHECK},
            proposals,
            hasher,
            TomlRecordWriter(rig_root),
        )
    assert (rig_root / "assets/rigs/demo/LICENCES.toml").read_bytes() == before


def test_likeness_without_compared_with_is_refused(rig_root: Path):
    with pytest.raises(ProposalError, match="compared_with"):
        _propose_likeness(rig_root, "   ")


def test_likeness_for_a_picture_with_no_entry_is_refused(rig_root: Path):
    (rig_root / "assets/rigs/demo/other.svg").write_text("<svg/>", encoding="utf-8")
    proposals, _, hasher = _stores(rig_root)
    with pytest.raises(ValueError, match="no entry for other.svg"):
        propose(
            "rig-3",
            "likeness",
            "assets/rigs/demo/other.svg",
            {"compared_with": CHECK},
            proposals,
            hasher,
            TomlRecordWriter(rig_root),
        )


def test_changed_picture_voids_the_likeness_receipt(rig_root: Path):
    _propose_likeness(rig_root)
    _approve(rig_root)
    (rig_root / RIG_FILE).write_text("<svg>changed</svg>", encoding="utf-8")
    assert [item.result for item in _apply(rig_root)] == [ApplyResult.VOID]
    assert "likeness" not in _licences(rig_root)["asset"][0]


def test_rejected_likeness_writes_nothing(rig_root: Path):
    _propose_likeness(rig_root)
    proposals, receipts, _ = _stores(rig_root)
    answer_in_terminal("rig-1", Answer.REJECT, "2026-12-16", proposals, receipts)
    assert [item.result for item in _apply(rig_root)] == [ApplyResult.REJECTED]
    assert "likeness" not in _licences(rig_root)["asset"][0]


def test_kit_sheet_gets_a_sheet_likeness(tmp_path: Path):
    folder = tmp_path / "assets/rigs/kit"
    folder.mkdir(parents=True)
    (folder / "kit-sheet.png").write_bytes(b"png")
    (folder / "LICENCES.toml").write_text(
        '[sheet]\nfile = "kit-sheet.png"\nsha256 = "ab"\n\n[sheet.groups]\nmale = ["kit-a"]\n',
        encoding="utf-8",
        newline="\n",
    )
    proposals, _, hasher = _stores(tmp_path)
    propose(
        "kit-1",
        "likeness",
        "assets/rigs/kit/kit-sheet.png",
        {"compared_with": CHECK},
        proposals,
        hasher,
        TomlRecordWriter(tmp_path),
    )
    _approve(tmp_path, "kit-1")
    assert [item.result for item in _apply(tmp_path)] == [ApplyResult.APPLIED]
    data = tomllib.loads((folder / "LICENCES.toml").read_text(encoding="utf-8"))
    assert data["sheet"]["likeness"]["checked_by"] == "owner"
    assert data["sheet"]["groups"] == {"male": ["kit-a"]}


def test_likeness_batch_sheet_shows_the_picture_and_the_check(rig_root: Path):
    proposals, _, hasher = _stores(rig_root)
    batches = JsonBatchStore(rig_root)
    propose_batch(
        "rig-batch",
        [BatchItem("likeness", RIG_FILE, compared_with=CHECK)],
        proposals,
        batches,
        hasher,
        TomlRecordWriter(rig_root),
    )
    sheet = (rig_root / "approvals/proposals/rig-batch.md").read_text(encoding="utf-8")
    assert f"![{RIG_FILE}](../../{RIG_FILE})" in sheet
    assert CHECK in sheet


CONCEPT_FILE = "book/research/concepts/demo-case.json"


def _concept_text(status: str = "proposed") -> str:
    # Same layout the book writes (`research/concepts.py` `_text`): indent 1, final newline.
    data = {"status": status, "book_slug": None, "concept": {"id": "demo-case", "title": "Démo"}}
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


@pytest.fixture
def concept_root(tmp_path: Path) -> Path:
    path = tmp_path / CONCEPT_FILE
    path.parent.mkdir(parents=True)
    path.write_text(_concept_text(), encoding="utf-8", newline="\n")
    return tmp_path


def _propose_concept(root: Path) -> None:
    proposals, _, hasher = _stores(root)
    propose("demo-case", "concept", CONCEPT_FILE, {}, proposals, hasher, TomlRecordWriter(root))


def test_concept_needs_a_receipt(concept_root: Path):
    _propose_concept(concept_root)
    assert [item.result for item in _apply(concept_root)] == [ApplyResult.NO_RECEIPT]
    assert (concept_root / CONCEPT_FILE).read_text(encoding="utf-8") == _concept_text()


def test_approved_concept_changes_only_its_status(concept_root: Path):
    _propose_concept(concept_root)
    proposals, receipts, _ = _stores(concept_root)
    answer_in_terminal("demo-case", Answer.APPROVE, "2026-12-21", proposals, receipts)
    assert [item.result for item in _apply(concept_root)] == [ApplyResult.APPLIED]
    assert (concept_root / CONCEPT_FILE).read_bytes() == _concept_text("approved").encode("utf-8")
    assert _apply(concept_root) == []  # a second run changes nothing


@pytest.mark.parametrize("answer", [Answer.REJECT, Answer.NEEDS_CHANGE])
def test_rejected_concept_stays_proposed(concept_root: Path, answer: Answer):
    _propose_concept(concept_root)
    proposals, receipts, _ = _stores(concept_root)
    answer_in_terminal("demo-case", answer, "2026-12-21", proposals, receipts)
    _apply(concept_root)
    assert (concept_root / CONCEPT_FILE).read_text(encoding="utf-8") == _concept_text()


def test_changed_concept_voids_the_receipt(concept_root: Path):
    _propose_concept(concept_root)
    proposals, receipts, _ = _stores(concept_root)
    answer_in_terminal("demo-case", Answer.APPROVE, "2026-12-21", proposals, receipts)
    changed = _concept_text().replace("Démo", "Other")
    (concept_root / CONCEPT_FILE).write_text(changed, encoding="utf-8", newline="\n")
    assert [item.result for item in _apply(concept_root)] == [ApplyResult.VOID]
    assert (concept_root / CONCEPT_FILE).read_text(encoding="utf-8") == changed


@pytest.mark.parametrize("status", ["in production", "published", "dropped"])
def test_concept_that_is_not_proposed_is_refused(concept_root: Path, status: str):
    (concept_root / CONCEPT_FILE).write_text(_concept_text(status), encoding="utf-8", newline="\n")
    with pytest.raises(ValueError, match="cannot be approved"):
        _propose_concept(concept_root)


@pytest.mark.parametrize(
    "file",
    ["book/research/concepts/sub/demo-case.json", "book/research/notes.json", "video/x.json"],
)
def test_concept_outside_the_concepts_folder_is_refused(concept_root: Path, file: str):
    other = concept_root / file
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_text(_concept_text(), encoding="utf-8")
    proposals, _, hasher = _stores(concept_root)
    with pytest.raises(ValueError, match="book/research/concepts"):
        propose("demo-case", "concept", file, {}, proposals, hasher, TomlRecordWriter(concept_root))
