"""PreToolUse hook for Edit, Write and MultiEdit: an agent does not sign for the owner (ADR 0003).

An owner's likeness record has `checked_by = "owner"`. Only `factory approve apply` writes it,
after the owner's answer. This hook denies an edit of a licence file that adds such a line.
An edit that keeps the same number of owner lines passes, so other changes to the file work.

It guards the edit tools only. A shell write is not seen here, and text matching is not a
sandbox. It fails closed.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

OWNER_LINE = re.compile(r'(?m)^\s*checked_by\s*=\s*["\']owner["\']')
RECORD_FILES = ("LICENCES.toml", "fonts.toml")


def _count(text: object) -> int:
    return len(OWNER_LINE.findall(text)) if isinstance(text, str) else 0


def _added(tool_name: str, tool_input: dict) -> int:
    """How many owner lines the edit adds. A negative result means it removes some."""
    if tool_name == "Write":
        path = Path(str(tool_input.get("file_path", "")))
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        return _count(tool_input.get("content")) - _count(old)
    edits = tool_input.get("edits") if tool_name == "MultiEdit" else [tool_input]
    if not isinstance(edits, list):
        raise ValueError("edits is not a list")
    return sum(_count(edit.get("new_string")) - _count(edit.get("old_string")) for edit in edits)


def deny_reason(payload: dict) -> str | None:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        raise ValueError("tool_input is missing or not an object")
    name = Path(str(tool_input.get("file_path", ""))).name
    if name not in RECORD_FILES:
        return None
    if _added(str(payload.get("tool_name", "")), tool_input) > 0:
        return (
            "An owner's likeness record is written only by `factory approve apply` after the "
            "owner answers (ADR 0003). Propose it with `factory approve propose` instead."
        )
    return None


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        reason = deny_reason(payload)
    except Exception as error:
        print(f"guard_owner_records: blocked, could not evaluate ({error})", file=sys.stderr)
        return 2
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"Guardrail: {reason}",
        }}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
