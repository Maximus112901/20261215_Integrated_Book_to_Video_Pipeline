"""PostToolUse hook: lint, format-check and architecture-check a Python file right after an edit.

Runs after Edit, Write and MultiEdit. For an edited ``*.py`` file it runs ``ruff check`` and
``ruff format --check`` on that file; when the file is under ``src/`` it also runs
``tests/test_architecture.py`` (the Dependency Rule). Findings go to stderr with exit code 2, which
Claude Code feeds back to the agent. Mid-refactor the architecture test can fail briefly; the
message says so. The full gate (``.\\check.ps1``) is still the end-of-work check.

It stays silent when the file is not Python, lives under ``.claude/``, or ``uv`` is missing.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TIMEOUT_SECONDS = 90


def commands_for(file_path: Path, root: Path) -> list[tuple[str, list[str]]]:
    """Return (label, command) pairs to run for an edited file; empty when it needs none."""
    try:
        relative = file_path.resolve().relative_to(root.resolve())
    except ValueError:
        return []
    if file_path.suffix != ".py" or relative.parts[0] == ".claude" or not file_path.is_file():
        return []
    target = str(relative)
    commands = [
        ("ruff check", ["uv", "run", "ruff", "check", target]),
        ("ruff format --check", ["uv", "run", "ruff", "format", "--check", target]),
    ]
    architecture_test = root / "tests" / "test_architecture.py"
    if relative.parts[0] == "src" and architecture_test.is_file():
        commands.append(
            ("architecture test", ["uv", "run", "pytest", "tests/test_architecture.py", "-q"])
        )
    return commands


def run_checks(commands: list[tuple[str, list[str]]], root: Path) -> list[str]:
    problems = []
    for label, command in commands:
        result = subprocess.run(
            command,
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
        if result.returncode != 0:
            output = (result.stdout + result.stderr).strip()
            problems.append(f"{label} failed:\n{output[-1500:]}")
    return problems


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        tool_input = payload.get("tool_input") or {}
        file_path = tool_input.get("file_path")
        if not isinstance(file_path, str) or shutil.which("uv") is None:
            return 0
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
        commands = commands_for(Path(file_path), root)
        problems = run_checks(commands, root) if commands else []
    except Exception as error:  # A broken helper must not stop the agent's work.
        print(f"post_edit_check: skipped ({error})", file=sys.stderr)
        return 0
    if problems:
        print("\n\n".join(problems), file=sys.stderr)
        print(
            "\nFix these before moving on (an architecture failure can be a half-finished "
            "refactor).",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
