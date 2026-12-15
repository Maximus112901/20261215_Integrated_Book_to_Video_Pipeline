"""PostToolUse hook for WebSearch and WebFetch: leaves the session's research record.

Never blocks a tool call: it runs after the call, and any error is reported on stderr and ignored
(a missing record makes the guard refuse the prompt commands, which is the safe direction).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from research_log import record  # noqa: E402


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if isinstance(payload, dict):
            record(payload)
    except Exception as error:
        print(f"research_marker: could not record the search ({error})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
