"""SessionStart hook: put the ROADMAP "Status and resume point" section into the session.

CLAUDE.md tells the agent to read it first; this does it. Prints nothing when the file or the
section is missing, and never blocks the session.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

HEADING = "## Status and resume point"


def extract_status(roadmap: str) -> str | None:
    """Return the status section (heading included) up to the next `## ` heading."""
    match = re.search(rf"^{re.escape(HEADING)}[ \t]*\n(.*?)(?=^## |\Z)", roadmap, re.S | re.M)
    if match is None:
        return None
    return f"{HEADING}\n{match.group(1)}".strip()


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
        root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd") or ".")
        roadmap = root / "docs" / "ROADMAP.md"
        if not roadmap.is_file():
            return 0
        status = extract_status(roadmap.read_text(encoding="utf-8"))
    except Exception:  # Context is a convenience; a failure must not block the session.
        return 0
    if status:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "SessionStart",
                        "additionalContext": "docs/ROADMAP.md status at session start:\n\n"
                        + status,
                    }
                }
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
