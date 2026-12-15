"""Tests for the guard adapter used by Antigravity, Kiro and Kilo Code.

Run from the project root: uv run pytest .claude/hooks/tests -q
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

HOOK_PATH = Path(__file__).resolve().parents[1] / "agent_adapter.py"
_spec = importlib.util.spec_from_file_location("agent_adapter", HOOK_PATH)
adapter = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = adapter
_spec.loader.exec_module(adapter)

DENY, ASK = adapter.guard.DENY, adapter.guard.ASK
PROTECTED = ("private_notes", "data/store.db")


def shell(platform: str, command: str) -> dict:
    return {
        "antigravity": {"toolCall": {"name": "run_command", "args": {"CommandLine": command}}},
        "kiro": {"tool_name": "execute_pwsh", "tool_input": {"command": command}},
        "kilo": {"tool": "bash", "args": {"command": command}},
    }[platform]


def file_call(platform: str, kind: str, path: str) -> dict:
    return {
        "antigravity": {"toolCall": {"name": f"{kind}_file", "args": {"Path": path}}},
        "kiro": {"tool_name": {"read": "read_file", "write": "fs_write"}[kind],
                 "tool_input": {"path": path}},
        "kilo": {"tool": kind, "args": {"filePath": path}},
    }[platform]


def decision(platform: str, payload: dict) -> str | None:
    verdict = adapter.evaluate(platform, payload, protected=PROTECTED)
    return verdict.decision if verdict else None


@pytest.mark.parametrize("platform", adapter.PLATFORMS)
@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("git reset --hard", DENY),
        ("rm -rf build", DENY),
        ("cat .env", DENY),
        ("echo x > private_notes/a.md", DENY),
        ("git push", ASK),
        ("uv add requests", ASK),
        ("cd app && pip install x", ASK),
        ("git status", None),
        ("uv run pytest", None),
    ],
)
def test_shell_commands(platform, command, expected):
    assert decision(platform, shell(platform, command)) == expected


@pytest.mark.parametrize("platform", adapter.PLATFORMS)
@pytest.mark.parametrize(
    ("kind", "path", "expected"),
    [
        ("read", ".env", DENY),
        ("read", "app/.env.local", DENY),
        ("read", "certs/server.pem", DENY),
        ("read", "secrets/token.txt", DENY),
        ("read", ".env.example", None),
        ("read", "src/main.py", None),
        ("write", ".env", DENY),
        ("write", ".git/config", DENY),
        ("write", "private_notes/todo.md", DENY),
        ("write", "data/store.db", DENY),
        ("write", "book/puzzlebook.db", DENY),
        ("write", "cache/index.sqlite3", DENY),
        ("write", "src/../private_notes/todo.md", DENY),
        ("write", ".claude/settings.json", ASK),
        ("write", ".kilo/plugin/guard.js", ASK),
        ("write", "uv.lock", ASK),
        ("write", ".env.example", None),
        ("write", "private_notes_old.md", None),
        ("write", ".kiro/specs/feature.md", None),
    ],
)
def test_file_access(platform, kind, path, expected):
    assert decision(platform, file_call(platform, kind, path)) == expected


def test_absolute_paths_are_judged_relative_to_the_project():
    path = str(adapter.ROOT / "private_notes" / "todo.md")
    assert decision("kiro", file_call("kiro", "write", path)) == DENY


def test_patches_are_judged_by_every_file_they_name():
    patch = "*** Begin Patch\n*** Update File: src/a.py\n*** Add File: .env\n*** End Patch"
    payload = {"tool": "apply_patch", "args": {"patchText": patch}}
    assert decision("kilo", payload) == DENY


@pytest.mark.parametrize(
    ("platform", "payload"),
    [
        ("antigravity", {"toolCall": {"name": "search_web", "args": {}}}),
        ("kiro", {"tool_name": "web_search", "tool_input": {}}),
        ("kilo", {"tool": "glob", "args": {}}),
    ],
)
def test_other_tools_get_no_opinion(platform, payload):
    assert decision(platform, payload) is None


@pytest.mark.parametrize(
    ("platform", "payload"),
    [
        ("antigravity", {}),
        ("antigravity", {"toolCall": {"name": "run_command", "args": {"command": "x"}}}),
        ("kiro", {"tool_name": "execute_bash"}),
        ("kilo", {"tool": "read", "args": {"unknown": ".env"}}),
        ("kilo", {"tool": "apply_patch", "args": {"patchText": "nothing"}}),
    ],
)
def test_unknown_shapes_raise(platform, payload):
    with pytest.raises(ValueError):
        adapter.evaluate(platform, payload, protected=())


def run_hook(platform: str, stdin_text: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HOOK_PATH), platform],
        input=stdin_text.encode("utf-8"),
        capture_output=True,
        timeout=30,
        check=False,
    )


@pytest.mark.parametrize(
    ("command", "expected"), [("git reset --hard", "deny"), ("git push", "force_ask")]
)
def test_antigravity_answers_in_json(command, expected):
    result = run_hook("antigravity", json.dumps(shell("antigravity", command)))
    assert result.returncode == 0
    assert json.loads(result.stdout)["decision"] == expected


def test_antigravity_no_opinion_does_not_approve_and_bad_input_denies():
    allowed = run_hook("antigravity", json.dumps(shell("antigravity", "git status")))
    assert json.loads(allowed.stdout) == {}
    broken = run_hook("antigravity", "not json")
    assert broken.returncode == 0
    assert json.loads(broken.stdout)["decision"] == "deny"


@pytest.mark.parametrize(
    ("platform", "command", "code"),
    [
        ("kiro", "git reset --hard", 2),
        ("kiro", "git push", 2),
        ("kiro", "git status", 0),
        ("kilo", "git reset --hard", 2),
        ("kilo", "git push", 0),
        ("kilo", "git status", 0),
    ],
)
def test_exit_codes(platform, command, code):
    result = run_hook(platform, json.dumps(shell(platform, command)))
    assert result.returncode == code
    assert result.stdout == b""


@pytest.mark.parametrize("platform", ["kiro", "kilo"])
def test_malformed_input_blocks(platform):
    assert run_hook(platform, "not json").returncode == 2


def test_unknown_platform_is_an_error():
    assert run_hook("other", "{}").returncode == 2
