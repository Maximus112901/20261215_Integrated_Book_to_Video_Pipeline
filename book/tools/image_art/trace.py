"""Trace flat-colour PNGs into palette-locked SVGs with vtracer (ADR 0023).

File names carry two switches: "m_" cuts away the outer background of a single object, and
"m_flat" also removes green fills (the ground flat objects are generated on). The colours are a
working palette; the colour-palette skill's snap.py maps them to a book's own palette afterwards.

--grey is for interior art (ADR 0024): the green ground is keyed out wherever it shows, and every
other pixel and fill becomes the one of six greys nearest to it in lightness.

Usage, from the repository root:
  uv run --no-project --with vtracer==0.6.15 --with pillow
    python tools/image_art/trace.py [--grey] <out folder> <png>...
"""

import re
import sys
from collections.abc import Callable
from pathlib import Path

import vtracer
from greys import GREYS, is_key_green, nearest_grey
from PIL import Image, ImageDraw, ImageFilter
from pixels import art_name, filled_paths, nearest, svg_document, to_rgb

PALETTE = [
    "#1B1B1E",  # ink
    "#16265C",  # navy
    "#1E6FB8",  # blue
    "#9FDDF2",  # sky
    "#F2461F",  # vermilion
    "#FF8A3D",  # orange
    "#FFD21F",  # yellow
    "#FFF6E0",  # cream
    "#FFFFFF",  # white
    "#74A62E",  # green
]
BACKGROUND = "#FF00FF"
UPSCALE = 2
# vtracer drops patches smaller than this many pixels square.
SPECKLE = 24
# How far from the corner colour a pixel may be and still count as background.
BACKGROUND_TOLERANCE = 24


def upscaled(source: Path, factor: int = UPSCALE) -> Image.Image:
    image = Image.open(source).convert("RGB")
    return image.resize((image.width * factor, image.height * factor), Image.LANCZOS)


def set_palette(image: Image.Image, colours: list[str]) -> None:
    """Give a palette image these colours; the unused entries repeat the first one."""
    flat = [channel for colour in colours for channel in to_rgb(colour)]
    image.putpalette(flat + flat[:3] * (256 - len(colours)))


def snapped(
    image: Image.Image,
    target_of: Callable[[tuple[int, int, int]], str],
    choices: list[str],
    mode_filter: int,
) -> Image.Image:
    """Give every pixel one of `choices`, then filter away the fringes."""
    counted = image.getcolors(image.width * image.height)
    index_of = {pixel: choices.index(target_of(pixel)) for _, pixel in counted}
    # Filtered as a palette image, so the filter picks whole colours and never mixes channels.
    result = Image.new("P", image.size)
    set_palette(result, choices)
    result.putdata(bytearray(map(index_of.__getitem__, image.get_flattened_data())))
    return result.filter(ImageFilter.ModeFilter(mode_filter)).convert("RGB")


def prepare(source: Path, cut_background: bool) -> Image.Image:
    """Upscale, snap every pixel to the palette, and mark the outer background."""
    image = upscaled(source)
    mask = None
    if cut_background:
        marked = image.copy()
        for corner in ((0, 0), (marked.width - 1, marked.height - 1)):
            ImageDraw.floodfill(marked, corner, to_rgb(BACKGROUND), thresh=BACKGROUND_TOLERANCE)
        mask = Image.new("1", image.size, 0)
        mask.putdata([pixel == to_rgb(BACKGROUND) for pixel in marked.get_flattened_data()])
    palette_image = Image.new("P", (1, 1))
    set_palette(palette_image, PALETTE)
    snapped = image.quantize(palette=palette_image, dither=Image.Dither.NONE)
    # A mode filter removes the one-pixel colour fringes that anti-aliasing leaves on outlines.
    snapped = snapped.filter(ImageFilter.ModeFilter(5)).convert("RGB")
    if mask is not None:
        snapped.paste(to_rgb(BACKGROUND), mask=mask)
    return snapped


def prepare_grey(source: Path) -> Image.Image:
    """Upscale, then turn every pixel into a grey step or, where the ground shows, the marker.

    Keyed before the greys: bright green is as light as a mid grey and would merge with the object.
    """
    return snapped(
        upscaled(source),
        lambda pixel: BACKGROUND if is_key_green(*pixel) else nearest_grey(*pixel),
        [*GREYS, BACKGROUND],
        5,
    )


def grey_fill(fill: str) -> str:
    """The tracer averages colours, so its fills are snapped again; magenta marks the ground."""
    red, green, blue = to_rgb(fill)
    if min(red, blue) - green > 60:
        return BACKGROUND
    return nearest_grey(red, green, blue)


def vectorize(prepared: Path, target: Path, hierarchical: str, speckle: int = SPECKLE) -> str:
    """Run the tracer with this project's settings; the SVG it wrote to `target`."""
    vtracer.convert_image_to_svg_py(
        str(prepared),
        str(target),
        colormode="color",
        hierarchical=hierarchical,
        mode="spline",
        filter_speckle=speckle,
        color_precision=8,
        layer_difference=8,
        corner_threshold=60,
        length_threshold=4.0,
        splice_threshold=45,
        path_precision=1,
    )
    return target.read_text(encoding="utf-8")


def trace(source: Path, target: Path, grey: bool = False) -> None:
    cut_background = grey or source.name.startswith("m_")
    prepared_path = target.with_suffix(".prepared.png")
    prepared = prepare_grey(source) if grey else prepare(source, cut_background)
    prepared.save(prepared_path)
    svg = vectorize(prepared_path, target, "cutout" if cut_background else "stacked")
    width, height = re.search(r'<svg[^>]*width="(\d+)" height="(\d+)"', svg).groups()
    paths = []
    for path, fill in filled_paths(svg):
        snapped = grey_fill(fill) if grey else nearest(fill, PALETTE + [BACKGROUND])
        # Flat motifs are generated on green, which also fills holes such as a ring's centre.
        keyed_out = cut_background and source.name.startswith("m_flat") and snapped == "#74A62E"
        if snapped != BACKGROUND and not keyed_out:
            paths.append(path.replace(fill, snapped))
    target.write_text(svg_document(paths, width, height), encoding="utf-8")
    prepared_path.unlink()
    print(f"{target.name}: {len(paths)} paths, {target.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    arguments = [argument for argument in sys.argv[1:] if argument != "--grey"]
    grey_mode = "--grey" in sys.argv[1:]
    output_folder = Path(arguments[0])
    output_folder.mkdir(parents=True, exist_ok=True)
    for argument in arguments[1:]:
        source_path = Path(argument)
        target_path = output_folder / f"{art_name(source_path.stem)}.svg"
        trace(source_path, target_path, grey_mode)
