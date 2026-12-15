"""PostToolUse hook for AskUserQuestion: write a receipt for each answered approval (ADR 0003).

A question that starts with `[approve:<id>]` asks about the open proposal `<id>`. The answer
`Approve`, `Reject` or `Needs change` becomes a receipt for the proposal's file and SHA-256.
Free text, a missing proposal or a changed file writes nothing, so the item stays unapproved.

It uses only the standard library, because hooks run without the factory package. The receipt
format is the one in `src/factory/infrastructure/approval_files.py`.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUESTION = re.compile(r"\[approve:([a-z0-9][a-z0-9-]{0,63})\]")
ANSWERS = {"approve": "approve", "reject": "reject", "needs change": "needs-change"}


def answer_of(label: object) -> str | None:
    """Map the chosen label to an answer. Anything else, such as free text, is no answer."""
    if not isinstance(label, str):
        return None
    cleaned = re.sub(r"\s*\(recommended\)\s*$", "", label.strip(), flags=re.IGNORECASE)
    return ANSWERS.get(cleaned.lower())


def receipts_for(payload: dict, root: Path, today: str) -> list[Path]:
    """Write the receipts that the payload justifies and return their paths."""
    tool_input = payload.get("tool_input")
    answers = tool_input.get("answers") if isinstance(tool_input, dict) else None
    if not isinstance(answers, dict):
        return []
    written = []
    for question, label in answers.items():
        found = QUESTION.match(question) if isinstance(question, str) else None
        answer = answer_of(label)
        if found is None or answer is None:
            continue
        approval_id = found.group(1)
        proposal_path = root / "approvals" / "proposals" / f"{approval_id}.json"
        if not proposal_path.is_file():
            continue
        proposal = json.loads(proposal_path.read_text(encoding="utf-8"))
        target = (root / proposal["file"]).resolve()
        if root.resolve() not in target.parents or not target.is_file():
            continue
        if hashlib.sha256(target.read_bytes()).hexdigest() != proposal["sha256"]:
            continue  # The file changed since the proposal. Ask again after a new proposal.
        folder = root / "approvals" / "receipts"
        folder.mkdir(parents=True, exist_ok=True)
        receipt = {
            "approval_id": approval_id,
            "sha256": proposal["sha256"],
            "answer": answer,
            "answered_on": today,
        }
        path = folder / f"{approval_id}.json"
        path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        written.append(path)
    return written


def main() -> int:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        receipts_for(payload, ROOT, date.today().isoformat())
    except Exception as error:  # A hook that fails writes no receipt, so nothing is approved.
        print(f"record_receipt: no receipt written ({error})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
