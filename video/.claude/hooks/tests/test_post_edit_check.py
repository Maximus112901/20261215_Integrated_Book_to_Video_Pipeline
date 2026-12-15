"""Tests for the PostToolUse check (.claude/hooks/post_edit_check.py)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HOOK_PATH = Path(__file__).resolve().parents[1] / "post_edit_check.py"
_spec = importlib.util.spec_from_file_location("post_edit_check", HOOK_PATH)
hook = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = hook
_spec.loader.exec_module(hook)


def make(root: Path, relative: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x = 1\n", encoding="utf-8")
    return path


def labels(path: Path, root: Path) -> list[str]:
    return [label for label, _ in hook.commands_for(path, root)]


def test_python_file_gets_lint_and_format(tmp_path):
    assert labels(make(tmp_path, "scripts/tool.py"), tmp_path) == [
        "ruff check",
        "ruff format --check",
    ]


def test_source_file_also_gets_the_architecture_test(tmp_path):
    make(tmp_path, "tests/test_architecture.py")
    assert "architecture test" in labels(make(tmp_path, "src/pkg/domain/a.py"), tmp_path)


def test_source_file_without_the_architecture_test_skips_it(tmp_path):
    assert "architecture test" not in labels(make(tmp_path, "src/pkg/a.py"), tmp_path)


def test_other_files_get_nothing(tmp_path):
    assert labels(make(tmp_path, "README.md"), tmp_path) == []
    assert labels(make(tmp_path, ".claude/hooks/x.py"), tmp_path) == []
    assert labels(tmp_path / "missing.py", tmp_path) == []
    assert labels(make(tmp_path.parent / "outside", "a.py"), tmp_path) == []


def test_failing_command_is_reported_and_passing_one_is_not(tmp_path):
    ok = [sys.executable, "-c", "pass"]
    bad = [sys.executable, "-c", "import sys; print('boom'); sys.exit(1)"]
    problems = hook.run_checks([("good", ok), ("bad", bad)], tmp_path)
    assert len(problems) == 1 and "bad failed" in problems[0] and "boom" in problems[0]
