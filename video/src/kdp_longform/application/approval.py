"""The owner's approval of an episode spec: a stored SHA-256 of the exact bytes (ADR 0006), and of
the book content that the spec uses (ADR 0005 of the repository root)."""

import hashlib
import json

from pack_contract.errors import PackError
from pack_contract.strict_json import loads_strict


def spec_digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def approval_record(raw: bytes, approved_on: str, content_sha256: str) -> str:
    record = {
        "approved_on": approved_on,
        "content_sha256": content_sha256,
        "spec_sha256": spec_digest(raw),
    }
    return json.dumps(record, indent=2) + "\n"


def require_approval(raw: bytes, record_text: str | None, content_sha256: str) -> None:
    """Raise unless `record_text` approves exactly these bytes and this book content."""
    if record_text is None:
        raise PackError("$", "the spec is not approved: read it, then run approve")
    record = loads_strict(record_text)
    if not isinstance(record, dict) or record.get("spec_sha256") != spec_digest(raw):
        raise PackError("$", "the spec changed after approval: read it again and run approve")
    if "content_sha256" not in record:
        raise PackError(
            "$", "the approval is from before the content check: read the spec again, run approve"
        )
    if record["content_sha256"] != content_sha256:
        raise PackError(
            "$",
            "the words or grids that this spec uses changed since approval: "
            "read the spec again and run approve",
        )
