"""Tests for record_receipt.py and guard_questions.py (ADR 0003).

Run from the project root: uv run pytest .claude/hooks/tests -q
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


record_receipt = load("record_receipt")
guard_questions = load("guard_questions")

QUESTION = "[approve:scene-1] Approve scene-1.svg for video?"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    picture = tmp_path / "book" / "scene-1.svg"
    picture.parent.mkdir(parents=True)
    picture.write_text("<svg/>", encoding="utf-8")
    folder = tmp_path / "approvals" / "proposals"
    folder.mkdir(parents=True)
    (folder / "scene-1.json").write_text(
        json.dumps({
            "approval_id": "scene-1",
            "kind": "art-approval",
            "file": "book/scene-1.svg",
            "sha256": hashlib.sha256(b"<svg/>").hexdigest(),
        }),
        encoding="utf-8",
    )
    return tmp_path


def payload(question: str, label: str) -> dict:
    return {"tool_input": {"answers": {question: label}}}


def test_approve_writes_a_receipt(root: Path):
    written = record_receipt.receipts_for(payload(QUESTION, "Approve"), root, "2026-12-15")
    receipt = json.loads(written[0].read_text(encoding="utf-8"))
    assert receipt["answer"] == "approve"
    assert receipt["sha256"] == hashlib.sha256(b"<svg/>").hexdigest()


@pytest.mark.parametrize(
    ("label", "answer"),
    [("Reject", "reject"), ("Needs change", "needs-change"), ("Approve (Recommended)", "approve")],
)
def test_each_label_maps_to_an_answer(root: Path, label: str, answer: str):
    written = record_receipt.receipts_for(payload(QUESTION, label), root, "2026-12-15")
    assert json.loads(written[0].read_text(encoding="utf-8"))["answer"] == answer


@pytest.mark.parametrize("label", ["Sure, go ahead", "", None, 5])
def test_free_text_writes_nothing(root: Path, label):
    assert record_receipt.receipts_for(payload(QUESTION, label), root, "2026-12-15") == []


def test_changed_file_writes_nothing(root: Path):
    (root / "book" / "scene-1.svg").write_text("<svg>new</svg>", encoding="utf-8")
    assert record_receipt.receipts_for(payload(QUESTION, "Approve"), root, "2026-12-15") == []


def test_question_without_a_proposal_writes_nothing(root: Path):
    question = "[approve:unknown] Approve?"
    assert record_receipt.receipts_for(payload(question, "Approve"), root, "2026-12-15") == []


def test_ordinary_question_writes_nothing(root: Path):
    assert record_receipt.receipts_for(payload("Which?", "Approve"), root, "2026-12-15") == []


def test_proposal_pointing_outside_the_repository_writes_nothing(root: Path):
    path = root / "approvals" / "proposals" / "scene-1.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["file"] = "../elsewhere.svg"
    path.write_text(json.dumps(data), encoding="utf-8")
    assert record_receipt.receipts_for(payload(QUESTION, "Approve"), root, "2026-12-15") == []


def test_guard_denies_a_call_that_holds_answers():
    assert guard_questions.deny_reason({"tool_input": {"answers": {"q": "Approve"}}})


def test_guard_allows_a_plain_question():
    assert guard_questions.deny_reason({"tool_input": {"questions": []}}) is None


def test_guard_fails_closed_on_bad_input():
    with pytest.raises(ValueError):
        guard_questions.deny_reason({"tool_input": "text"})


def test_batch_question_writes_a_receipt_for_each_member(root: Path):
    second = root / "book" / "scene-2.svg"
    second.write_text("<svg id='2'/>", encoding="utf-8")
    proposals = root / "approvals" / "proposals"
    entry = json.loads((proposals / "scene-1.json").read_text(encoding="utf-8"))
    (proposals / "sheet-2.json").write_text(
        json.dumps({**entry, "approval_id": "sheet-2", "file": "book/scene-2.svg",
                    "sha256": hashlib.sha256(second.read_bytes()).hexdigest()}),
        encoding="utf-8",
    )
    batches = root / "approvals" / "batches"
    batches.mkdir()
    (batches / "sheet.json").write_text(
        json.dumps({"batch_id": "sheet", "member_ids": ["scene-1", "sheet-2"]}), encoding="utf-8"
    )
    written = record_receipt.receipts_for(
        payload("[approve:sheet] Approve all?", "Approve"), root, "2026-12-15"
    )
    assert sorted(path.name for path in written) == ["scene-1.json", "sheet-2.json"]
    second.write_text("<svg id='changed'/>", encoding="utf-8")
    again = record_receipt.receipts_for(
        payload("[approve:sheet] Approve all?", "Approve"), root, "2026-12-16"
    )
    assert [path.name for path in again] == ["scene-1.json"]


# --- guard_owner_records.py ---

guard_owner_records = load("guard_owner_records")

OWNER = 'checked_by = "owner"'


def _edit(path: Path, old: str, new: str, tool: str = "Edit") -> dict:
    return {
        "tool_name": tool,
        "tool_input": {"file_path": str(path), "old_string": old, "new_string": new},
    }


def test_adding_an_owner_record_is_denied(tmp_path: Path):
    payload = _edit(tmp_path / "LICENCES.toml", "result = x", f"{OWNER}\nresult = x")
    assert guard_owner_records.deny_reason(payload) is not None


def test_a_claude_record_is_allowed(tmp_path: Path):
    payload = _edit(tmp_path / "LICENCES.toml", "a", 'checked_by = "claude"')
    assert guard_owner_records.deny_reason(payload) is None


def test_an_edit_that_keeps_an_owner_line_is_allowed(tmp_path: Path):
    payload = _edit(tmp_path / "LICENCES.toml", f"{OWNER}\nx = 1", f"{OWNER}\nx = 2")
    assert guard_owner_records.deny_reason(payload) is None


def test_another_file_is_not_checked(tmp_path: Path):
    assert guard_owner_records.deny_reason(_edit(tmp_path / "notes.md", "a", OWNER)) is None


def test_write_that_adds_an_owner_line_is_denied(tmp_path: Path):
    path = tmp_path / "LICENCES.toml"
    path.write_text(f"{OWNER}\n", encoding="utf-8")
    keep = {"tool_name": "Write", "tool_input": {"file_path": str(path), "content": f"{OWNER}\n"}}
    add = {
        "tool_name": "Write",
        "tool_input": {"file_path": str(path), "content": f"{OWNER}\n{OWNER}\n"},
    }
    assert guard_owner_records.deny_reason(keep) is None
    assert guard_owner_records.deny_reason(add) is not None


def test_multiedit_is_summed(tmp_path: Path):
    payload = {
        "tool_name": "MultiEdit",
        "tool_input": {
            "file_path": str(tmp_path / "LICENCES.toml"),
            "edits": [
                {"old_string": "a", "new_string": "b"},
                {"old_string": "c", "new_string": OWNER},
            ],
        },
    }
    assert guard_owner_records.deny_reason(payload) is not None


def test_malformed_input_fails_closed():
    with pytest.raises(ValueError):
        guard_owner_records.deny_reason({"tool_name": "Edit"})
