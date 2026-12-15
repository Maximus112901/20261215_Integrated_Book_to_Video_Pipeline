"""Quality gate: lint, format check, tests, then the gate of each workspace member.

Run from the project root with `uv run python scripts/check.py`. Prints CHECK PASSED, or
CHECK FAILED: <step> for the first failing step, and exits non-zero on failure. It changes no
files; to fix findings run `uv run ruff check --fix` and `uv run ruff format`.

pytest also collects .claude/hooks/tests (see pyproject.toml), so a change that weakens the
command guard fails the gate instead of going unnoticed.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# `uv run --directory` runs each member from its own folder, with its own config and dev tools.
BOOK = ["uv", "run", "--directory", "book"]
VIDEO = ["uv", "run", "--directory", "video"]

STEPS: list[tuple[str, list[str]]] = [
    ("ruff check", [sys.executable, "-m", "ruff", "check"]),
    ("ruff format --check", [sys.executable, "-m", "ruff", "format", "--check"]),
    ("pytest", [sys.executable, "-m", "pytest", "-q"]),
    ("book gate", [*BOOK, "python", "scripts/check.py"]),
    (
        "book hook tests",
        [
            *BOOK,
            "--with",
            "pytest",
            "pytest",
            ".claude/hooks/tests",
            "-q",
            "-p",
            "no:cacheprovider",
        ],
    ),
    ("video gate", [*VIDEO, "python", "scripts/check.py"]),
]


def main() -> int:
    for name, command in STEPS:
        print(f"==> {name}", flush=True)
        result = subprocess.run(command, cwd=ROOT, check=False)
        if result.returncode != 0:
            print(f"CHECK FAILED: {name}")
            return 1
    print("CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
