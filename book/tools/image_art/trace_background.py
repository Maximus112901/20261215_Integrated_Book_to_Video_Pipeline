"""Trace a whole case background into flat colour vectors, 16:9 (ADR 0042).

An outside tool run by hand. The draft's own main colours are the palette, so each room keeps its
look. As for a case scene, the draft is cut into regions of like colour and each region takes one
colour (ADR 0033): pixel by pixel, a flat wall traced as blobs. The draft is first cropped to
exactly 16:9, because the model draws multiples of 16 pixels.

Usage, from the repository root:
  uv run --no-project --with vtracer==0.6.15 --with pillow --with numpy
    --with scikit-image==0.26.0 python tools/image_art/trace_background.py
    [--colours 20] <out folder> <png>...
"""

import argparse
import tempfile
from functools import partial
from pathlib import Path

from greys import lightness
from PIL import Image
from pixels import art_name, nearest, to_hex, to_rgb
from regions import snapped_by_region
from trace_flat import trace_snapped

UPSCALE = 2
MODE_FILTER = 5
# Tuned by eye on one book's two backgrounds.
REGION_SHRINK = 2
REGION_SCALE = 150  # higher gives fewer, larger regions
REGION_MIN = 80
# No twin joining: it treats neighbours in the palette as near shades, which holds for greys only.
# In colour, a door could take the colour of the wall beside it.
TWIN_LIGHTNESS = -1.0
EDGE_BAND = 5


def widescreen(image: Image.Image) -> Image.Image:
    """The middle of the picture, cut to 16:9."""
    width = min(image.width, image.height * 16 // 9)
    height = width * 9 // 16
    left, top = (image.width - width) // 2, (image.height - height) // 2
    return image.crop((left, top, left + width, top + height))


def main_colours(image: Image.Image, count: int) -> list[str]:
    """The picture's main colours, darkest first, as the region snap needs them."""
    reduced = image.quantize(colors=count, method=Image.Quantize.MEDIANCUT).convert("RGB")
    found = {to_hex(pixel) for _, pixel in reduced.getcolors(reduced.width * reduced.height)}
    return sorted(found, key=lambda colour: (lightness(*to_rgb(colour)), colour))


def _target(pixel: tuple[int, int, int], palette: list[str]) -> str:
    return nearest(to_hex(pixel), palette)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("out", type=Path)
    parser.add_argument("images", type=Path, nargs="+")
    parser.add_argument("--colours", type=int, default=20)
    arguments = parser.parse_args()
    arguments.out.mkdir(parents=True, exist_ok=True)
    for source in arguments.images:
        cut = widescreen(Image.open(source).convert("RGB"))
        palette = main_colours(cut, arguments.colours)
        with tempfile.TemporaryDirectory() as scratch:
            cropped = Path(scratch) / f"{art_name(source.stem)}.png"
            cut.save(cropped)
            trace_snapped(
                cropped,
                arguments.out,
                partial(_target, palette=palette),
                palette,
                upscale=UPSCALE,
                mode_filter=MODE_FILTER,
                snap=partial(
                    snapped_by_region,
                    shrink=REGION_SHRINK,
                    scale=REGION_SCALE,
                    min_size=REGION_MIN,
                    tolerance=TWIN_LIGHTNESS,
                    edge_band=EDGE_BAND,
                ),
            )


if __name__ == "__main__":
    main()
