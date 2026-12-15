"""Rasterises SVG and PDF art with PyMuPDF into `cache/raster/` (ADR 0001, ADR 0010).

PyMuPDF is imported only on a cache miss, so a repeat render never loads it. The fidelity test of
ADR 0010 found its SVG output correct for the factory's flat scenes.
"""

import os
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from kdp_longform.application.art_raster import Raster, parse_raster_name, raster_name


def _open_with_pymupdf(path: Path):
    import pymupdf

    return pymupdf.open(path)


class PyMuPdfRasteriser:
    def __init__(
        self, cache_folder: Path, open_document: Callable[[Path], object] = _open_with_pymupdf
    ) -> None:
        self._cache = cache_folder
        self._open = open_document

    def raster(self, source: Path, sha256: str, width: int) -> Raster:
        if width < 1:
            raise ValueError("raster width must be at least 1")
        for hit in sorted(self._cache.glob(f"{sha256}_{width}x*.png")):
            parsed = parse_raster_name(hit.name)
            if parsed:
                return Raster(hit, parsed[1], parsed[2])
        return self._render(source, sha256, width)

    def _render(self, source: Path, sha256: str, width: int) -> Raster:
        import pymupdf

        document = self._open(source)
        try:
            page = document[0]
            page_w, page_h = page.rect.width, page.rect.height
            height = max(1, round(width * page_h / page_w))
            pixmap = page.get_pixmap(
                matrix=pymupdf.Matrix(width / page_w, height / page_h), alpha=False
            )
            image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        finally:
            document.close()
        if image.size != (width, height):  # a rounding step of one pixel is possible
            image = image.resize((width, height), Image.Resampling.BICUBIC)
        self._cache.mkdir(parents=True, exist_ok=True)
        target = self._cache / raster_name(sha256, width, height)
        partial = target.with_suffix(".tmp")
        image.save(partial, format="PNG")
        os.replace(partial, target)  # a half-written file is never read as a hit
        return Raster(target, width, height)


def rasterise_svg(source: bytes, size: tuple[int, int]) -> Image.Image:
    """An SVG held in memory, as a transparent picture of `size`. Not cached: the caller changes
    the shapes before it draws them."""
    import pymupdf

    document = pymupdf.open(stream=source, filetype="svg")
    try:
        page = document[0]
        matrix = pymupdf.Matrix(size[0] / page.rect.width, size[1] / page.rect.height)
        pixmap = page.get_pixmap(matrix=matrix, alpha=True)
        # MuPDF stores colour already multiplied by alpha, which Pillow calls "RGBa".
        image = Image.frombytes("RGBa", (pixmap.width, pixmap.height), pixmap.samples)
    finally:
        document.close()
    image = image.convert("RGBA")
    return image if image.size == size else image.resize(size, Image.Resampling.BICUBIC)
