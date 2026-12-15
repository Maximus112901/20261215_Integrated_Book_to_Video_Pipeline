"""commit-msg check: enforce the mechanical limits of the commit skill.

Called by .githooks/commit-msg with the path of the message file. Blocks (exit 1) on a subject
over 72 characters, a lowercase or period-ended subject, a missing blank line after the subject,
a body line over 72 characters (a Co-Authored-By trailer is exempt) and "Step N" labels. A
subject of 51 to 72 characters only warns: the skill allows it when no shorter wording keeps the
meaning. Merge, revert, fixup and squash messages are not checked.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SUBJECT_AIM = 50
LIMIT = 72
_SKIPPED = ("Merge ", "Revert ", "fixup!", "squash!")


def check(message: str) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for a commit message."""
    lines = [line.rstrip() for line in message.splitlines() if not line.startswith("#")]
    while lines and not lines[0]:
        lines.pop(0)
    if not lines:
        return ["empty commit message"], []
    subject = lines[0]
    if subject.startswith(_SKIPPED):
        return [], []
    errors: list[str] = []
    warnings: list[str] = []
    if len(subject) > LIMIT:
        errors.append(f"subject is {len(subject)} characters; the ceiling is {LIMIT}")
    elif len(subject) > SUBJECT_AIM:
        warnings.append(f"subject is {len(subject)} characters; aim for {SUBJECT_AIM} or fewer")
    if not subject[0].isupper():
        errors.append("subject must start with a capital letter")
    if subject.endswith("."):
        errors.append("subject must not end with a period")
    if len(lines) > 1 and lines[1]:
        errors.append("leave one blank line after the subject")
    for number, line in enumerate(lines[1:], start=2):
        if len(line) > LIMIT and not line.startswith("Co-Authored-By:"):
            errors.append(f"line {number} is {len(line)} characters; wrap at {LIMIT}")
        if re.search(r"\bStep \d+\b", line):
            errors.append(f"line {number} uses an internal sequence label (Step N)")
    return errors, warnings


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check_commit_message.py <message-file>", file=sys.stderr)
        return 2
    errors, warnings = check(Path(argv[1]).read_text(encoding="utf-8"))
    for warning in warnings:
        print(f"commit message warning: {warning}", file=sys.stderr)
    for error in errors:
        print(f"commit message rejected: {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
