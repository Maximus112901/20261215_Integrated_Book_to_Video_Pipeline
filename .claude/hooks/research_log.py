"""Per-session record that a web search ran (ADR 0013, 0016).

The PostToolUse hook (`research_marker.py`) writes a line here for each WebSearch query and WebFetch
URL. The PreToolUse guard (`guard_commands.py`) refuses the prompt and save commands in a session
with no line. The file is also the owner's audit of what left the PC.

It proves a search tool ran in the session, nothing more, and it is text matching: not a boundary.
The files live in the system temp folder, outside the repository, so nothing here can be committed.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path

SEARCH_TOOLS = frozenset({"WebSearch", "WebFetch"})
_SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,100}")


def log_folder() -> Path:
    # The override is for tests; the real hooks use the default.
    override = os.environ.get("PUZZLEBOOK_RESEARCH_DIR")
    return Path(override) if override else Path(tempfile.gettempdir()) / "puzzlebook-research"


def log_path(session_id: object) -> Path | None:
    """None for a missing or odd session id, so a path can never be built from hook input."""
    if not isinstance(session_id, str) or not _SAFE_ID.fullmatch(session_id):
        return None
    return log_folder() / f"{session_id}.jsonl"


def record(payload: dict) -> bool:
    """Append one line for a successful WebSearch or WebFetch call. Returns whether it wrote."""
    tool_name = payload.get("tool_name")
    tool_input = payload.get("tool_input")
    path = log_path(payload.get("session_id"))
    if tool_name not in SEARCH_TOOLS or not isinstance(tool_input, dict) or path is None:
        return False
    # The docs say a failed call returns its error as a string; a failed search is not research.
    if isinstance(payload.get("tool_response"), str):
        return False
    detail = tool_input.get("query" if tool_name == "WebSearch" else "url")
    if not isinstance(detail, str) or not detail.strip():
        return False
    line = {"at": datetime.now(UTC).isoformat(), "tool": tool_name, "detail": detail}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(line) + "\n")
    return True


def has_search(session_id: object) -> bool:
    path = log_path(session_id)
    return path is not None and path.is_file() and path.stat().st_size > 0
