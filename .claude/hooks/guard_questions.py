"""PreToolUse hook for AskUserQuestion: refuse a call that already holds answers (ADR 0003).

Only the harness fills `answers`, after the owner chooses. An agent that sets them itself would
fake an approval, so the call is denied. It fails closed.
"""

from __future__ import annotations

import json
import sys


def deny_reason(payload: dict) -> str | None:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        raise ValueError("tool_input is missing or not an object")
    if tool_input.get("answers"):
        return "A question call must not hold answers. Only the owner's choice fills them."
    return None


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        reason = deny_reason(payload)
    except Exception as error:
        print(f"guard_questions: blocked, could not evaluate the call ({error})", file=sys.stderr)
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
