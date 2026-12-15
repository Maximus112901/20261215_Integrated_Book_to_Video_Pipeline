"""The book member's guards at the root: the type-list denial and the database and notes paths."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("guard_commands", HOOKS / "guard_commands.py")
guard = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = guard
_spec.loader.exec_module(guard)


def decision_for(command: str) -> str | None:
    # No explicit paths: these tests also check the project's own protected_paths.json.
    verdict = guard.check_shell_command(command)
    return verdict.decision if verdict else None


@pytest.mark.parametrize(
    "command",
    [
        'uv run puzzlebook type-list --book b --subtheme s --words "A,B"',
        "uv run --directory book puzzlebook type-list --book b --subtheme s --words A",
        "uv run --package puzzlebook puzzlebook type-list --book b --subtheme s --words A",
        "uv run python -m puzzlebook.cli type-list --book b --subtheme s --words A",
        ".venv\\Scripts\\puzzlebook.exe type-list --book b --subtheme s --words A",
        'puzzlebook type-list --book b --subtheme s --words "A,B"',
        "cd x && uv run puzzlebook type-list --book b --subtheme s --words A",
        "uv run puzzlebook `\n  type-list --book b --subtheme s --words A",
        "uv run puzzlebook --db s.db status; uv run puzzlebook type-list --book b --words A",
        'bash -c "uv run puzzlebook type-list --book b --subtheme s --words A"',
        "Set-Content book/puzzlebook.db 'x'",
        "echo x > book/backups/puzzlebook-1.db",
        "echo x >> book\\session_log\\notes.md",
        "git add book/session_log",
    ],
)
def test_denied(command):
    assert decision_for(command) == guard.DENY, command


@pytest.mark.parametrize(
    "command",
    [
        "uv run puzzlebook --db s.db type-list --book b --subtheme s --words A",
        'uv run puzzlebook --db "$scratch\\s.db" type-list --book b --subtheme s --words A',
        "uv run puzzlebook --db=s.db type-list --book b --subtheme s --words A",
        "uv run python -m puzzlebook.cli --db s.db type-list --book b --subtheme s --words A",
        "uv run puzzlebook edit-list --book b --position 1 --words A,B",
        "uv run puzzlebook check-reply --book b --subtheme s --file r.json",
        'git commit -m "Deny type-list in the hook"',
        "uv run --directory book puzzlebook status",
        "sqlite3 book/puzzlebook.db .tables",
        "Get-Content book/session_log/notes.md",
    ],
)
def test_allowed(command):
    assert decision_for(command) is None, command


def test_the_type_list_denial_names_the_reply_door():
    command = "uv run puzzlebook type-list --book b --subtheme s --words A"
    payload = {"tool_name": "PowerShell", "tool_input": {"command": command}}
    assert "save-reply" in guard.evaluate(payload).reason


def test_copying_the_database_asks():
    assert decision_for("cp book/puzzlebook.db elsewhere.db") == guard.ASK


def test_the_session_id_of_the_payload_reaches_the_research_gate(monkeypatch, tmp_path):
    monkeypatch.setenv("PUZZLEBOOK_RESEARCH_DIR", str(tmp_path))
    command = "uv run puzzlebook research-brief --book b --file r.json --chatbot X"
    payload = {"tool_name": "Bash", "session_id": "s1", "tool_input": {"command": command}}
    assert guard.evaluate(payload).decision == guard.DENY
    record = {"tool": "WebSearch", "detail": "garden words"}
    (tmp_path / "s1.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
    assert guard.evaluate(payload) is None
