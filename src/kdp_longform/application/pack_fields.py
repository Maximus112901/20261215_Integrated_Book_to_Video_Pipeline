"""Field readers that every part of the video pack parser shares. The pack is untrusted."""

import re
from pathlib import PurePosixPath, PureWindowsPath

from kdp_longform.application.strict_json import ObjectReader
from kdp_longform.domain.errors import PackError

SHA256_PATTERN = re.compile(r"[0-9a-f]{64}")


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
    return value


def reject_duplicates(values: list, path: str, what: str) -> None:
    for value in values:
        if values.count(value) > 1:
            raise PackError(path, f"duplicate {what} {value!r}")
