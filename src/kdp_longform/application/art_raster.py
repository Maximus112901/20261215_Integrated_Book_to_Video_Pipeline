"""The port that turns an art file into a cached PNG. The cache key is the file hash and size."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

_NAME = re.compile(r"([0-9a-f]{64})_(\d+)x(\d+)\.png")


@dataclass(frozen=True)
class Raster:
    path: Path
    width: int
    height: int


class ArtRasteriser(Protocol):
    def raster(self, source: Path, sha256: str, width: int) -> Raster:
        """The first page of `source` as a PNG `width` pixels wide. A repeat call with the same
        hash and width reads the cache and does not open the file."""
        ...


def raster_name(sha256: str, width: int, height: int) -> str:
    return f"{sha256}_{width}x{height}.png"


def parse_raster_name(name: str) -> tuple[str, int, int] | None:
    found = _NAME.fullmatch(name)
    return (found[1], int(found[2]), int(found[3])) if found else None
