"""Add the owner's likeness record to a licence file (ADR 0003, book ADR 0028).

The record goes into the entry that names the picture: an `[[asset]]` block gets
`[asset.likeness]`, and the kit's `[sheet]` gets `[sheet.likeness]`. The book's `Likeness` model
forbids extra keys, so who prepared the record goes in the `compared_with` text.
"""

import json
import re
import tomllib

PROVENANCE = "Prepared by Claude Code, approved by the owner by question and answer (ADR 0003)."

# A block starts at its `[[asset]]` header. Comments after a block stay with that block.
_ASSET_START = re.compile(r"(?m)^(?=\[\[asset\]\][ \t]*$)")


class LikenessError(ValueError):
    """The record cannot be added. The message says why, for the owner."""


def _record(table: str, compared_with: str, answered_on: str) -> str:
    text = compared_with.strip()
    if not text:
        raise LikenessError("a likeness record needs a compared_with text")
    if PROVENANCE not in text:
        text = f"{text} {PROVENANCE}"
    return (
        f"[{table}]\n"
        f"checked_on = {answered_on}\n"
        'checked_by = "owner"\n'
        # A JSON string is a valid TOML basic string.
        f"compared_with = {json.dumps(text, ensure_ascii=False)}\n"
        'result = "unlike"\n'
    )


def _parse(text: str) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise LikenessError(f"the licence file does not parse: {error}") from error


def _without_likeness(data: dict) -> dict:
    """The parsed file with every likeness table removed, to prove that nothing else changed."""
    copy = json.loads(json.dumps(data, default=str))
    for entry in copy.get("asset", []):
        entry.pop("likeness", None)
    copy.get("sheet", {}).pop("likeness", None)
    return copy


def add_likeness(text: str, file_name: str, compared_with: str, answered_on: str) -> str:
    """The licence text with the record added for `file_name`. Never edits another byte."""
    before = _parse(text)
    sheet = before.get("sheet")
    if isinstance(sheet, dict) and sheet.get("file") == file_name:
        if "likeness" in sheet:
            raise LikenessError(f"{file_name} already has a likeness record")
        record = _record("sheet.likeness", compared_with, answered_on)
        updated = text.rstrip("\n") + "\n\n" + record
    else:
        updated = _add_to_asset(text, file_name, compared_with, answered_on)
    after = _parse(updated)
    if _without_likeness(after) != _without_likeness(before):
        raise LikenessError("the edit would change more than the likeness record; nothing written")
    return updated


def _add_to_asset(text: str, file_name: str, compared_with: str, answered_on: str) -> str:
    pieces = _ASSET_START.split(text)
    found = False
    for i, piece in enumerate(pieces):
        if not piece.startswith("[[asset]]"):
            continue  # the comments above the first entry
        entry = _parse(piece)["asset"][0]
        if entry.get("file") != file_name:
            continue
        if "likeness" in entry:
            raise LikenessError(f"{file_name} already has a likeness record")
        record = _record("asset.likeness", compared_with, answered_on)
        tail = "\n\n" if i + 1 < len(pieces) else "\n"
        pieces[i] = piece.rstrip("\n") + "\n\n" + record + tail
        found = True
        break
    if not found:
        raise LikenessError(f"no entry for {file_name} in the licence file")
    return "".join(pieces)
