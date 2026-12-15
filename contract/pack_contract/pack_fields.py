"""Field readers that every part of the video pack parser shares. The pack is untrusted."""

import re
from pathlib import PurePosixPath, PureWindowsPath

from pack_contract.errors import PackError
from pack_contract.strict_json import ObjectReader

SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")

# A pack written before ADR 0008 names files by the book folder's layout. The files moved
# unchanged, so the parser gives the new path and every reader finds the file (first match wins).
MOVED_PREFIXES = (
    ("puzzlebook/assets/", "assets/"),
    ("designs/", "assets/books/"),
    ("out/", "book/out/"),
)


def current_path(value: str) -> str:
    for old, new in MOVED_PREFIXES:
        if value.startswith(old):
            return new + value.removeprefix(old)
    return value


def safe_relative_path(reader: ObjectReader, key: str) -> str:
    """Accept only a forward-slash path that stays below the pack folder."""
    value = reader.text(key)
    where = f"{reader.path}.{key}"
    if "\\" in value or "\x00" in value:
        raise PackError(where, "use forward slashes and no control characters")
    windows = PureWindowsPath(value)
    if windows.drive or windows.root or PurePosixPath(value).is_absolute():
        raise PackError(where, "must be a relative path")
    if any(part in ("", ".", "..") for part in value.split("/")):
        raise PackError(where, "must not contain empty, '.' or '..' parts")
    return current_path(value)


def reject_duplicates(values: list, path: str, what: str) -> None:
    for value in values:
        if values.count(value) > 1:
            raise PackError(path, f"duplicate {what} {value!r}")
