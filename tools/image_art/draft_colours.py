"""Print the main colours of a figure drawn on green, whole or in a box, to pick anchors from.

Usage, from the repository root:
  uv run --no-project --with pillow python tools/image_art/draft_colours.py <png>
    [--box left top right bottom]
"""

import argparse
from pathlib import Path

from greys import is_key_green
from PIL import Image
from pixels import to_hex

COLOURS = 14


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("image", type=Path)
    parser.add_argument("--box", type=int, nargs=4, help="left top right bottom, in pixels")
    arguments = parser.parse_args()
    image = Image.open(arguments.image).convert("RGB")
    if arguments.box:
        image = image.crop(tuple(arguments.box))
    pixels = [pixel for pixel in image.get_flattened_data() if not is_key_green(*pixel)]
    if not pixels:
        raise SystemExit("Only the green ground there")
    strip = Image.new("RGB", (len(pixels), 1))
    strip.putdata(pixels)
    reduced = strip.quantize(colors=COLOURS, method=Image.Quantize.MEDIANCUT).convert("RGB")
    for count, pixel in sorted(reduced.getcolors(len(pixels)), reverse=True):
        print(f"{to_hex(pixel)}  {count / len(pixels):.1%}")


if __name__ == "__main__":
    main()
