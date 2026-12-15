"""The research marker and the guard rule that needs it (ADR 0013, 0016)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HOOKS))


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


research_log = load("research_log")
guard = load("guard_commands")


@pytest.fixture(autouse=True)
def log_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("PUZZLEBOOK_RESEARCH_DIR", str(tmp_path / "log"))
    # save-cases also needs a fresh backup (test_backup_gate.py); give it one so these tests
    # stay about research only.
    backups = tmp_path / "backups"
    backups.mkdir()
    (backups / "fresh.db").write_bytes(b"")
    monkeypatch.setenv("PUZZLEBOOK_BACKUP_DIR", str(backups))
    return tmp_path / "log"


def search(session_id="s1", tool="WebSearch", **fields):
    tool_input = {"query": "garden words"} if tool == "WebSearch" else {"url": "https://a.org/"}
    return {
        "session_id": session_id,
        "tool_name": tool,
        "tool_input": {**tool_input, **fields},
        "tool_response": {"ok": True},
    }


SAVE = "uv run puzzlebook research-brief --book b --file r.json --chatbot"
GATED = [
    f'{SAVE} "Claude Code (claude-sonnet-5-5)"',
    f"{SAVE} 'Claude Code (x)'",
    f"{SAVE} ChatGPT",
    f'{SAVE} claude.ai --chatbot "Claude Code (x)"',  # the last writer is the one saved
    "uv run puzzlebook research-brief --book b --file r.json",  # no writer named
    "uv run puzzlebook research-brief --book b --fil=r.json --chatbot X",  # argparse shortening
    'uv run puzzlebook --db s.db research-brief --book b --file - --chatbot "Claude"',
    "uv run python -m puzzlebook.cli research-brief --book b --file r.json --chatbot X",
    ".venv\\Scripts\\puzzlebook.exe research-brief --book b --file r.json --chatbot X",
    "cd x && uv run puzzlebook research-brief --book b --file r.json --chatbot X",
    'bash -c "uv run puzzlebook research-brief --book b --file r.json --chatbot X"',
    # The workspace forms name the package or the member folder before the program.
    "uv run --package puzzlebook puzzlebook research-brief --book b --file r.json --chatbot X",
    "uv run --directory book puzzlebook research-brief --book b --file r.json --chatbot X",
    "uv run --package puzzlebook --directory book puzzlebook research-brief --file r --chatbot X",
]
NOT_GATED = [
    f'{SAVE} "claude.ai (Opus 5.5)"',
    f"{SAVE}=claude.ai",
    "uv run puzzlebook research-brief --book b",
    "uv run puzzlebook research-brief --book b --file r.json --check",
    "uv run puzzlebook research prompt brief --book b",
    # The code gate needs a stored brief for these, so the session needs no search of its own.
    "uv run puzzlebook prompt --book b --subtheme Fruit",
    "uv run puzzlebook subthemes-prompt --book b --count 5",
    "uv run puzzlebook save-reply --book b --subtheme A --chatbot X --file r.txt",
    "uv run puzzlebook save-subthemes --book b --count 5 --chatbot X --file r.txt",
    "uv run puzzlebook case-prompt --book b --part finale",
    "uv run puzzlebook save-cases --book b --part 1 --chatbot X --file r.txt",
    'git commit -m "puzzlebook research-brief --file needs research"',
    "echo puzzlebook research-brief --file r.json",
]


@pytest.mark.parametrize("command", GATED)
def test_gated_commands_are_denied_without_a_search(command):
    verdict = guard.check_shell_command(command, session_id="s1")
    assert verdict is not None and verdict.decision == guard.DENY
    assert "Research the niche first" in verdict.reason


@pytest.mark.parametrize("command", GATED)
def test_gated_commands_are_allowed_after_a_search(command):
    assert research_log.record(search("s1"))
    assert guard.check_shell_command(command, session_id="s1") is None


@pytest.mark.parametrize("command", NOT_GATED)
def test_other_commands_never_need_research(command):
    verdict = guard.check_shell_command(command, session_id="s1")
    assert verdict is None or "Research the niche" not in verdict.reason


def test_a_search_in_another_session_does_not_count():
    research_log.record(search("other"))
    assert guard.check_shell_command(GATED[0], session_id="s1").decision == guard.DENY


@pytest.mark.parametrize("session_id", [None, "", "../x", "a/b", 5])
def test_a_missing_or_odd_session_id_is_denied_and_builds_no_path(session_id):
    assert guard.check_shell_command(GATED[0], session_id=session_id).decision == guard.DENY
    assert research_log.log_path(session_id) is None


def test_web_fetch_counts_too_and_the_log_names_what_was_sent(log_folder):
    assert research_log.record(search("s1", tool="WebFetch"))
    lines = [json.loads(line) for line in (log_folder / "s1.jsonl").read_text().splitlines()]
    assert lines[0]["tool"] == "WebFetch" and lines[0]["detail"] == "https://a.org/"


@pytest.mark.parametrize(
    "payload",
    [
        {**search(), "tool_response": "Error: network down"},  # a failed call is not research
        {**search(), "tool_name": "Read"},
        {**search(), "tool_input": {"query": "  "}},
        {**search(), "tool_input": "garden"},
        {**search(), "session_id": "../x"},
    ],
)
def test_only_a_successful_search_leaves_a_record(payload, log_folder):
    assert research_log.record(payload) is False
    assert not log_folder.exists() or not list(log_folder.iterdir())


def run_script(name: str, payload: dict, folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-I", str(HOOKS / name)],
        input=json.dumps(payload).encode("utf-8"),
        capture_output=True,
        env={"SYSTEMROOT": "C:\\Windows", "PUZZLEBOOK_RESEARCH_DIR": str(folder)},
        timeout=30,
        check=False,
    )


def test_end_to_end_marker_then_guard(tmp_path):
    folder = tmp_path / "e2e"
    ask = {
        "session_id": "s9",
        "tool_name": "Bash",
        "tool_input": {"command": GATED[0]},
    }
    denied = run_script("guard_commands.py", ask, folder)
    assert denied.returncode == 0
    assert json.loads(denied.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"

    marked = run_script("research_marker.py", search("s9"), folder)
    assert marked.returncode == 0 and marked.stdout == b""
    allowed = run_script("guard_commands.py", ask, folder)
    assert allowed.returncode == 0 and allowed.stdout == b""


def test_the_marker_never_blocks_even_on_bad_input(tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", str(HOOKS / "research_marker.py")],
        input=b"not json",
        capture_output=True,
        env={"SYSTEMROOT": "C:\\Windows", "PUZZLEBOOK_RESEARCH_DIR": str(tmp_path)},
        timeout=30,
        check=False,
    )
    assert result.returncode == 0 and b"could not record" in result.stderr
