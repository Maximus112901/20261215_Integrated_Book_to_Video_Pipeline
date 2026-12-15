"""Saving cases or picture phrases on the real database needs a recent database backup."""

from __future__ import annotations

import importlib.util
import os
import sys
import time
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


guard = load("guard_commands")
gates = guard.book_gates

SAVE = "uv run python -m puzzlebook.cli save-cases --book b --part 1 --chatbot X --file r.txt"


@pytest.fixture
def backups(tmp_path, monkeypatch):
    folder = tmp_path / "backups"
    monkeypatch.setenv("PUZZLEBOOK_BACKUP_DIR", str(folder))
    return folder


def make_backup(folder: Path, age_seconds: float, name: str = "puzzlebook-1.db") -> None:
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_bytes(b"")
    stamp = time.time() - age_seconds
    os.utime(path, (stamp, stamp))


def test_saving_picture_phrases_is_gated_the_same_way(backups):
    command = SAVE.replace("save-cases", "save-illustrations").replace(" --part 1", "")
    assert gates.backup_reason(command)
    make_backup(backups, age_seconds=60)
    assert gates.backup_reason(command) is None


def test_denied_when_there_is_no_backups_folder(backups):
    reason = gates.backup_reason(SAVE)
    assert reason is not None and "backup-db.ps1" in reason


def test_denied_when_the_only_backup_is_old(backups):
    make_backup(backups, age_seconds=31 * 60)
    assert gates.backup_reason(SAVE)


def test_a_file_that_is_not_a_database_does_not_count(backups):
    make_backup(backups, age_seconds=10, name="notes.txt")
    assert gates.backup_reason(SAVE)


def test_allowed_with_a_fresh_backup(backups):
    make_backup(backups, age_seconds=60)
    assert gates.backup_reason(SAVE) is None


def test_an_old_backup_beside_a_fresh_one_is_fine(backups):
    make_backup(backups, age_seconds=5 * 3600, name="old.db")
    make_backup(backups, age_seconds=60, name="new.db")
    assert gates.backup_reason(SAVE) is None


@pytest.mark.parametrize(
    "command",
    [
        SAVE.replace("save-cases", "save-cases --db s.db"),  # a scratch database needs no backup
        SAVE.replace("puzzlebook.cli", "puzzlebook.cli --db s.db"),
        "uv run python -m puzzlebook.cli check-cases --book b --part 1 --file r.txt",
        "uv run python -m puzzlebook.cli save-reply --book b --subtheme A --chatbot X --file r",
        'git commit -m "save-cases needs a backup"',
        "echo puzzlebook save-cases",
        SAVE.replace("save-cases", "save-illustrations --db s.db"),
        SAVE.replace("save-cases", "check-illustrations"),
    ],
)
def test_other_commands_are_not_affected(backups, command):
    assert gates.backup_reason(command) is None


def test_the_rule_runs_inside_the_full_guard(backups):
    verdict = guard.check_shell_command(SAVE, session_id="s1")
    assert verdict is not None and verdict.decision == guard.DENY
    assert verdict.reason == gates.BACKUP_REASON
    # With a fresh backup nothing else stops it: the stored brief is checked in code (ADR 0039).
    make_backup(backups, age_seconds=60)
    assert guard.check_shell_command(SAVE, session_id="s1") is None

def test_the_default_folder_is_the_book_members_backups(monkeypatch):
    monkeypatch.delenv("PUZZLEBOOK_BACKUP_DIR", raising=False)
    assert gates.backup_folder() == HOOKS.parents[1] / "book" / "backups"


@pytest.mark.parametrize(
    "launcher",
    [
        "uv run --directory book puzzlebook",
        "uv run --package puzzlebook puzzlebook",
        "uv run --package puzzlebook --directory book puzzlebook",
    ],
)
def test_the_workspace_forms_are_gated(backups, launcher):
    assert gates.backup_reason(f"{launcher} save-cases --book b --part 1 --file r.txt")
