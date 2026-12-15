"""Fonts behind the licence gate: a font with no entry in `fonts.toml` is refused."""

import tomllib
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

REQUIRED_KEYS = ("id", "file", "licence", "licence_file", "commercial_use", "source", "accessed")


class FontLicenceError(ValueError):
    pass


class FontRegistry:
    def __init__(self, folder: Path) -> None:
        self._folder = folder
        try:
            with (folder / "fonts.toml").open("rb") as handle:
                entries = tomllib.load(handle).get("font", [])
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise FontLicenceError(f"cannot read fonts.toml in {folder}: {error}") from error
        self._entries: dict[str, dict] = {}
        for entry in entries:
            missing = [key for key in REQUIRED_KEYS if key not in entry]
            if missing:
                raise FontLicenceError(f"font entry {entry.get('id')!r} lacks {missing}")
            if entry["commercial_use"] is not True:
                raise FontLicenceError(f"font {entry['id']} is not cleared for commercial use")
            self._entries[entry["id"]] = entry

    def path(self, font_id: str) -> Path:
        entry = self._entries.get(font_id)
        if entry is None:
            raise FontLicenceError(f"font {font_id!r} has no entry in fonts.toml")
        for key in ("file", "licence_file"):
            if not (self._folder / entry[key]).is_file():
                raise FontLicenceError(f"font {font_id}: {entry[key]} is missing")
        return self._folder / entry["file"]

    def load(self, font_id: str, size: int) -> ImageFont.FreeTypeFont:
        return _load(str(self.path(font_id)), size)


@lru_cache(maxsize=256)
def _load(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size)
