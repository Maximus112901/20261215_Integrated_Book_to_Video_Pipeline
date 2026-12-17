"""Trace a polished flat-colour cover picture so that it stays close to the original (ADR 0028).

trace_scene.py snaps to a short anchor list and cuts shapes side by side. On a detailed picture that
gave splotches (a shade with no anchor) and hairlines of the background between shapes. This tracer
takes the picture's own colours, stacks the shapes and smooths each boundary.

The settings file is TOML, one for each picture:

    field = "#1F4D30"    # the picture's background colour
    paint = "#1E4D31"    # the cover's background colour, painted in its place
    colours = ["#F8F4ED", ...]

    [areas]              # optional: a colour used only inside these boxes, in picture pixels
    "#B56A2B" = [[345, 635, 425, 708]]

An area is for a shade that also matches the blend along an edge, which would else leave beads
there.

Usage, from the repository root:
  uv run --no-project --with vtracer==0.6.15 --with pillow --with numpy
    python book/tools/image_art/trace_polished.py <settings.toml> <picture.png> <art.svg>
"""

import argparse
import tomllib
import trace
from pathlib import Path

import numpy
from PIL import Image, ImageFilter
from pixels import filled_paths, nearest, to_rgb

SCALE = 4
SPECKLE = 6
REACH = 11.0  # RGB distance: a pixel further than this from every colour is decided by neighbours
SMOOTHING = 2.2  # blur radius, in traced pixels, of the vote that smooths each boundary
MARGIN = 12


def labelled(image: Image.Image, colours: list[str], areas: dict) -> numpy.ndarray:
    """The index of the colour each upscaled pixel takes."""
    big = numpy.asarray(
        image.resize((image.width * SCALE, image.height * SCALE), Image.BICUBIC), numpy.float32
    )
    distance = numpy.stack(
        [((big - numpy.array(to_rgb(colour), numpy.float32)) ** 2).sum(-1) for colour in colours]
    )
    for colour, boxes in areas.items():
        allowed = numpy.zeros(big.shape[:2], bool)
        for left, top, right, bottom in boxes:
            allowed[top * SCALE : bottom * SCALE, left * SCALE : right * SCALE] = True
        distance[colours.index(colour)][~allowed] = numpy.inf
    label = distance.argmin(0)
    label[distance.min(0) > REACH**2] = -1
    # A soft edge pixel takes the closer of its neighbours' colours, never a third one.
    while (label == -1).any():
        best = numpy.full(label.shape, numpy.inf)
        chosen = label.copy()
        for axis, step in ((0, 1), (0, -1), (1, 1), (1, -1)):
            near = numpy.roll(label, step, axis)
            cost = numpy.take_along_axis(distance, numpy.maximum(near, 0)[None], 0)[0]
            take = (label == -1) & (near >= 0) & (cost < best)
            chosen[take] = near[take]
            best[take] = cost[take]
        if (chosen == label).all():
            break
        label = chosen
    return label


def smoothed(label: numpy.ndarray, count: int) -> numpy.ndarray:
    """Each pixel takes the colour that is strongest around it."""
    top = numpy.zeros(label.shape, numpy.float32)
    result = label.copy()
    for index in range(count):
        mask = Image.fromarray(((label == index) * 255).astype(numpy.uint8))
        weight = numpy.asarray(mask.filter(ImageFilter.GaussianBlur(SMOOTHING)), numpy.float32)
        take = weight > top
        result[take] = index
        top[take] = weight[take]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("settings", type=Path)
    parser.add_argument("picture", type=Path)
    parser.add_argument("target", type=Path)
    arguments = parser.parse_args()
    settings = tomllib.loads(arguments.settings.read_text(encoding="utf-8"))
    seen = [settings["field"].upper(), *(colour.upper() for colour in settings["colours"])]
    areas = {colour.upper(): boxes for colour, boxes in settings.get("areas", {}).items()}
    image = Image.open(arguments.picture).convert("RGB")
    label = smoothed(labelled(image, seen, areas), len(seen))
    choices = [settings["paint"].upper(), *seen[1:]]
    table = numpy.array([to_rgb(colour) for colour in choices], numpy.uint8)
    prepared = arguments.target.with_suffix(".prepared.png")
    Image.fromarray(table[label]).save(prepared)
    svg = trace.vectorize(prepared, arguments.target, "stacked", SPECKLE)
    prepared.unlink()
    paths = [
        path.replace(fill, nearest(fill, choices))
        for path, fill in filled_paths(svg)
        if ' d=""' not in path
    ]
    rows, columns = numpy.nonzero(label != 0)
    box = (
        columns.min() - MARGIN,
        rows.min() - MARGIN,
        columns.max() - columns.min() + 2 * MARGIN,
        rows.max() - rows.min() + 2 * MARGIN,
    )
    # LF only: the art hashes cover these bytes.
    arguments.target.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="{} {} {} {}" '
        'preserveAspectRatio="xMidYMid meet">\n'.format(*box)
        + "\n".join(paths)
        + "\n</svg>\n",
        encoding="utf-8",
        newline="\n",
    )
    size = arguments.target.stat().st_size / 1024
    print(f"{arguments.target.name}: {len(paths)} paths, {size:.1f} KB")


if __name__ == "__main__":
    main()
