"""Quality gate: lint, format check, tests.

Run from the project root with `uv run python scripts/check.py`. Prints CHECK PASSED, or
CHECK FAILED: <step> for the first failing step, and exits non-zero on failure. It changes no
files; to fix findings run `uv run ruff check --fix` and `uv run ruff format`.

pytest also collects .claude/hooks/tests (see pyproject.toml), so a change that weakens the
command guard fails the gate instead of going unnoticed.
"""

import subprocess
import sys

STEPS: list[tuple[str, list[str]]] = [
    ("ruff check", [sys.executable, "-m", "ruff", "check"]),
    ("ruff format --check", [sys.executable, "-m", "ruff", "format", "--check"]),
    ("pytest", [sys.executable, "-m", "pytest", "-q"]),
]


def main() -> int:
    for name, command in STEPS:
        print(f"==> {name}", flush=True)
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            print(f"CHECK FAILED: {name}")
            return 1
    print("CHECK PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
