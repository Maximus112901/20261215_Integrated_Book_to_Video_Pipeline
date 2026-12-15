"""Tests for guard_commit.py, session_start.py and check_commit_message.py.

Run from the project root: uv run pytest .claude/hooks/tests -q
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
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


guard_commit = load("guard_commit")
session_start = load("session_start")
commit_message = load("check_commit_message")

# Built from pieces so this file does not itself look like a committed secret.
FAKE_AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
FAKE_PRIVATE_KEY = "-----BEGIN " + "RSA PRIVATE KEY-----"
FAKE_ASSIGNMENT = 'API_KEY = "' + "x" * 20 + '"'


# --- guard_commit ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m x",
        "git add a && git commit -am x",
        "git -C repo commit --amend",
        "GIT COMMIT -m x",
    ],
)
def test_commits_are_recognised(command):
    assert guard_commit.is_commit(command)


@pytest.mark.parametrize(
    "command", ["git status", "git log --format=%s", "echo git committee", "git diff commit"]
)
def test_other_commands_are_not_commits(command):
    assert not guard_commit.is_commit(command)


def test_commit_all_flag_detection():
    assert guard_commit.commits_all("git commit -am x")
    assert guard_commit.commits_all("git commit --all -m x")
    assert not guard_commit.commits_all("git commit -m x")


@pytest.mark.parametrize(
    "path", [".env", "app/.env.local", "keys/server.pem", "id_rsa", "secrets/token.txt", "a/b.key"]
)
def test_secret_paths_are_found(path):
    assert guard_commit.find_secrets([path], "")


@pytest.mark.parametrize("path", [".env.example", "src/environment.py", "docs/keys.md"])
def test_ordinary_paths_are_not_secrets(path):
    assert guard_commit.find_secrets([path], "") == []


@pytest.mark.parametrize("line", [FAKE_AWS, FAKE_PRIVATE_KEY, FAKE_ASSIGNMENT])
def test_secret_lines_are_found_without_echoing_them(line):
    findings = guard_commit.find_secrets([], f"+{line}\n")
    assert findings
    assert line not in " ".join(findings)


def test_removed_and_header_lines_are_ignored():
    assert guard_commit.find_secrets([], f"-{FAKE_AWS}\n+++ b/{FAKE_AWS}\n") == []


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    return tmp_path


def payload_for(repo: Path, command: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(repo)}


def test_commit_of_a_staged_secret_is_denied(repo):
    (repo / "config.py").write_text(f"{FAKE_ASSIGNMENT}\n", encoding="utf-8")
    git(repo, "add", "config.py")
    assert "secret" in guard_commit.evaluate(payload_for(repo, "git commit -m x"))


def test_commit_all_checks_unstaged_tracked_changes(repo):
    (repo / "a.txt").write_text("ok\n", encoding="utf-8")
    git(repo, "add", "a.txt")
    git(repo, "commit", "-qm", "Add a")
    (repo / "a.txt").write_text(f"{FAKE_AWS}\n", encoding="utf-8")
    assert guard_commit.evaluate(payload_for(repo, "git commit -m x")) is None
    assert guard_commit.evaluate(payload_for(repo, "git commit -am x")) is not None


def test_clean_commit_and_other_commands_are_allowed(repo):
    (repo / "a.txt").write_text("hello\n", encoding="utf-8")
    git(repo, "add", "a.txt")
    assert guard_commit.evaluate(payload_for(repo, "git commit -m x")) is None
    assert guard_commit.evaluate(payload_for(repo, "ls")) is None
    assert guard_commit.evaluate({"tool_name": "Edit", "tool_input": {}}) is None


@pytest.mark.parametrize("stdin_text", ["", "not json", "[1]", '{"tool_name": "Bash"}'])
def test_guard_commit_fails_closed_on_malformed_input(stdin_text):
    result = subprocess.run(
        [sys.executable, str(HOOKS / "guard_commit.py")],
        input=stdin_text.encode(),
        capture_output=True,
        check=False,
    )
    assert result.returncode == 2


def test_guard_commit_end_to_end_deny_shape(repo):
    (repo / ".env").write_text("A=1\n", encoding="utf-8")
    git(repo, "add", "-f", ".env")
    result = subprocess.run(
        [sys.executable, str(HOOKS / "guard_commit.py")],
        input=json.dumps(payload_for(repo, "git commit -m x")).encode(),
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0
    output = json.loads(result.stdout)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"


def run_pre_commit(cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(HOOKS / "guard_commit.py"), "--pre-commit"],
        cwd=cwd,
        capture_output=True,
        check=False,
    )


def test_pre_commit_blocks_a_staged_secret_and_passes_clean_files(repo):
    (repo / "a.txt").write_text("hello\n", encoding="utf-8")
    git(repo, "add", "a.txt")
    assert run_pre_commit(repo).returncode == 0
    (repo / "config.py").write_text(f"{FAKE_ASSIGNMENT}\n", encoding="utf-8")
    git(repo, "add", "config.py")
    result = run_pre_commit(repo)
    assert result.returncode == 1
    assert b"possible secret" in result.stderr


def test_pre_commit_fails_closed_outside_a_repository(tmp_path):
    assert run_pre_commit(tmp_path).returncode == 1


# --- session_start ---------------------------------------------------------------------------

ROADMAP = """# Roadmap

## Status and resume point

- **Done:** x.
- **Next:** y.

## Milestones

- later
"""


def test_status_section_is_extracted_without_the_next_section():
    status = session_start.extract_status(ROADMAP)
    assert "**Next:** y." in status
    assert "Milestones" not in status


def test_status_section_at_end_of_file_and_missing_section():
    assert session_start.extract_status("## Status and resume point\n- a\n") is not None
    assert session_start.extract_status("# Roadmap\n") is None


def test_session_start_prints_context_and_survives_a_missing_file(tmp_path):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)}
    run = lambda: subprocess.run(  # noqa: E731
        [sys.executable, str(HOOKS / "session_start.py")],
        input=b"{}",
        capture_output=True,
        env=env,
        check=False,
    )
    assert run().stdout == b"" and run().returncode == 0
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "ROADMAP.md").write_text(ROADMAP, encoding="utf-8")
    context = json.loads(run().stdout)["hookSpecificOutput"]["additionalContext"]
    assert "**Done:** x." in context


# --- check_commit_message --------------------------------------------------------------------


def test_good_message_passes():
    message = "Add a thing\n\nReason.\n\n- one\n- two\n\nCo-Authored-By: A <a@b.c>\n"
    assert commit_message.check(message) == ([], [])


def test_long_subject_warns_then_errors():
    assert commit_message.check("A" * 60)[0] == []
    assert commit_message.check("A" * 60)[1]
    assert commit_message.check("A" * 73)[0]


@pytest.mark.parametrize(
    "message",
    [
        "add a thing",
        "Add a thing.",
        "Add a thing\nno blank line",
        "Add a thing\n\n" + "w" * 73,
        "Add a thing\n\n- Step 3 done",
        "",
        "# only a comment\n",
    ],
)
def test_bad_messages_are_rejected(message):
    assert commit_message.check(message)[0]


def test_trailer_and_special_commits_are_exempt():
    assert commit_message.check("Add a thing\n\nCo-Authored-By: " + "n" * 80)[0] == []
    assert commit_message.check("Merge branch 'x' into y")[0] == []
    assert commit_message.check("fixup! lowercase is fine here")[0] == []


def test_comment_lines_are_ignored():
    assert commit_message.check("Add a thing\n# a long " + "c" * 100 + "\n") == ([], [])
