"""The gate: ruff check, ruff format --check, pytest. Stops at the first failure."""

import subprocess
import sys

STEPS = [
    ["ruff", "check", "."],
    ["ruff", "format", "--check", "."],
    ["pytest", "-q", "-n", "auto"],
]


def main() -> int:
    for step in STEPS:
        print(f"\n>>> {' '.join(step)}", flush=True)
        result = subprocess.run([sys.executable, "-m", *step], check=False)
        if result.returncode != 0:
            print(f"\nGate failed at: {' '.join(step)}")
            return result.returncode
    print("\nGate passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
