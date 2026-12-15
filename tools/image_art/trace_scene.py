"""Trace a whole-cover composition draft into flat SVG with hand-picked colour anchors (ADR 0028).

Each pixel snaps to the nearest anchor (a colour seen in the draft), and each anchor stands for a
colour of the cover, or for "field". Field paths are dropped, because the cover draws its own
background. A fixed palette cannot do this: drafts hold several teals that must stay apart.

The anchors file is TOML, one draft's colours each:

    [anchors]
    "#00575C" = "field"
    "#023B3E" = "#0B2E33"

--list prints each draft's twelve main colours, to pick anchors from.
--lift moves the art up by that many pixels of the traced picture (twice the draft's size), when
the cover's title zone needs more room.

Writes <name>.full.svg (the whole picture, for template = "full") and <name>.crop.svg (the art's
own box, for a pop card). A hand redraw replaces this when the trace breaks up.

Usage, from the repository root:
  uv run --no-project --with vtracer==0.6.15 --with pillow
    python tools/image_art/trace_scene.py <anchors.toml> <out folder> <png>...
  uv run --no-project --with vtracer==0.6.15 --with pillow
    python tools/image_art/trace_scene.py --list <png>...
"""

import argparse
import re
import sys
import tomllib
import trace
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

FIELD = "field"
FIELD_MARK = "#FF00FF"  # stands for the field while tracing
COLOUR = re.compile(r"#[0-9A-F]{6}")


def read_anchors(path: Path) -> dict[str, str]:
    """Draft colour to cover colour or FIELD_MARK; exits with a message when the file is wrong."""
    anchors = tomllib.loads(path.read_text(encoding="utf-8")).get("anchors")
    if not isinstance(anchors, dict) or not anchors:
        sys.exit(f"{path}: needs an [anchors] table")
    result = {}
    for source, target in anchors.items():
        mapped = FIELD_MARK if target == FIELD else str(target).upper()
        if not COLOUR.fullmatch(source.upper()) or not COLOUR.fullmatch(mapped):
            sys.exit(f'{path}: write anchors as "#RRGGBB" = "#RRGGBB" or "field"')
        result[source.upper()] = mapped
    if FIELD_MARK not in result.values() or set(result.values()) == {FIELD_MARK}:
        sys.exit(f"{path}: needs at least one field anchor and one art colour")
    return result


def list_colours(source: Path) -> None:
    image = Image.open(source).convert("RGB")
    reduced = image.quantize(colors=12, method=Image.Quantize.MEDIANCUT).convert("RGB")
    total = reduced.width * reduced.height
    print(source.name)
    for count, pixel in sorted(reduced.getcolors(total), reverse=True):
        print("  #{:02X}{:02X}{:02X}".format(*pixel) + f"  {count / total:.1%}")


def snapped(source: Path, anchors: dict[str, str]) -> Image.Image:
    """The upscaled draft with every pixel on a cover colour or the field mark."""
    sources = list(anchors)
    image = trace.upscaled(source)
    palette = Image.new("P", (1, 1))
    trace.set_palette(palette, sources)
    indexed = image.quantize(palette=palette, dither=Image.Dither.NONE)
    # Several anchors may stand for one cover colour, so the palette is swapped, then filtered.
    targets = [anchors[colour] for colour in sources]
    trace.set_palette(indexed, targets)
    final = Image.new("P", (1, 1))
    trace.set_palette(final, sorted(set(targets)))
    mapped = indexed.convert("RGB").quantize(palette=final, dither=Image.Dither.NONE)
    return mapped.filter(ImageFilter.ModeFilter(5)).convert("RGB")


def svg_file(view_box: str, align: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}" '
        f'preserveAspectRatio="{align}">\n{body}\n</svg>\n'
    )


def trace_scene(source: Path, anchors: dict[str, str], folder: Path, lift: int) -> None:
    name = source.stem.removesuffix("_00001_")
    prepared = folder / f"{name}.prepared.png"
    traced = folder / f"{name}.svg"
    image = snapped(source, anchors)
    image.save(prepared)
    svg = trace.vectorize(prepared, traced, "cutout")
    targets = sorted(set(anchors.values()))
    paths = []
    for path, fill in trace.filled_paths(svg):
        nearest = trace.nearest(fill, targets)
        if nearest != FIELD_MARK:
            paths.append(path.replace(fill, nearest))
    traced.unlink()
    prepared.unlink()
    if not paths:
        sys.exit(f"{source.name}: every path was the field; check the anchors")
    body = "\n".join(paths)
    if lift:
        body = f'<g transform="translate(0 {-lift})">\n{body}\n</g>'
    field = Image.new("RGB", image.size, trace.to_rgb(FIELD_MARK))
    left, top, right, bottom = ImageChops.difference(image, field).getbbox()
    full = folder / f"{name}.full.svg"
    # Anchored at the bottom: the cover's art box is a little taller than the draft's shape.
    full.write_text(
        svg_file(f"0 0 {image.width} {image.height}", "xMidYMax slice", body),
        encoding="utf-8",
        newline="\n",
    )
    crop = f"{left} {top - lift} {right - left} {bottom - top}"
    (folder / f"{name}.crop.svg").write_text(
        svg_file(crop, "xMidYMid meet", body), encoding="utf-8", newline="\n"
    )
    print(
        f"{name}: {len(paths)} paths, {full.stat().st_size / 1024:.1f} KB, "
        f"art starts {(top - lift) / image.height:.0%} down"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("paths", type=Path, nargs="+", help="anchors.toml, out folder, png...")
    parser.add_argument("--list", action="store_true", help="print the drafts' main colours")
    parser.add_argument("--lift", type=int, default=0)
    arguments = parser.parse_args()
    if arguments.list:
        for source in arguments.paths:
            list_colours(source)
        return
    if len(arguments.paths) < 3:
        parser.error("give <anchors.toml> <out folder> <png>...")
    anchors_file, folder, *sources = arguments.paths
    anchors = read_anchors(anchors_file)
    folder.mkdir(parents=True, exist_ok=True)
    for source in sources:
        trace_scene(source, anchors, folder, arguments.lift)


if __name__ == "__main__":
    main()
