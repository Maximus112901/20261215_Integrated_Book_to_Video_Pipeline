"""The owner's approval of an episode spec: a stored SHA-256 of the exact bytes (ADR 0006)."""

import hashlib
import json

from kdp_longform.application.strict_json import loads_strict
from kdp_longform.domain.errors import PackError


def spec_digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def approval_record(raw: bytes, approved_on: str) -> str:
    return (
        json.dumps({"spec_sha256": spec_digest(raw), "approved_on": approved_on}, indent=2) + "\n"
    )


def require_approval(raw: bytes, record_text: str | None) -> None:
    """Raise unless `record_text` approves exactly these bytes."""
    if record_text is None:
        raise PackError("$", "the spec is not approved: read it, then run approve")
    record = loads_strict(record_text)
    if not isinstance(record, dict) or record.get("spec_sha256") != spec_digest(raw):
        raise PackError("$", "the spec changed after approval: read it again and run approve")
