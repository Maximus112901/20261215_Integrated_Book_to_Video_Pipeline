"""The ID of a narration line. Lines have no ID in the spec, so the ID comes from the text:
the same words always give the same ID, and no spec format changes (ADR 0025)."""

import hashlib
import unicodedata

LINE_ID_LENGTH = 12


def line_id(text: str) -> str:
    """12 hex characters of SHA-256 over the NFC text. Twelve characters are 48 bits, which makes
    a clash between two lines of one book very unlikely, and the file name stays short."""
    normal = unicodedata.normalize("NFC", str(text))
    return hashlib.sha256(normal.encode("utf-8")).hexdigest()[:LINE_ID_LENGTH]
