"""Candidate objects side by side at their printed widths, on white paper and on a grey ground.

  uv run --with pymupdf --with pillow python .claude/skills/interior-art/scripts/object_sheet.py
      --sizes 0.55 0.36 --to <scratch>/candle.png <svg or pattern> ...

Take the widths from tag_pages.py's output. A sheet only narrows the choice: the pick is judged on
real book pages afterwards.
"""

import argparse
import glob
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont
from scratch import readable, writable

DPI = 300
GREY_GROUND = (204, 204, 204)
GAP = 40


def render(path: Path, width_in: float) -> Image.Image:
    """The object, cut to its drawn shapes and scaled to `width_in` wide."""
    page = pymupdf.open(path)[0]
    zoom = 1024 / page.rect.width
    pixels = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
    image = Image.frombytes("RGBA", (pixels.width, pixels.height), pixels.samples)
    image = image.crop(image.getbbox())
    width = round(width_in * DPI)
    return image.resize((width, max(1, round(width * image.height / image.width))), Image.LANCZOS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sources", nargs="+", help="SVG files or patterns such as folder/rope*.svg")
    parser.add_argument("--sizes", nargs="+", type=float, required=True, help="widths in inches")
    parser.add_argument("--to", required=True, help="the PNG to write")
    arguments = parser.parse_args()

    # PowerShell passes patterns through unexpanded.
    files = sorted({name for source in arguments.sources for name in glob.glob(source)})
    if not files:
        parser.error("No SVG matched")
    target = writable(arguments.to)
    target.parent.mkdir(parents=True, exist_ok=True)
    columns = [[render(readable(name), size) for size in arguments.sizes] for name in files]

    cell = max(sum(image.width + GAP for image in images) for images in columns)
    cell = max(cell, 320)
    row = max(image.height for images in columns for image in images) + GAP
    sheet = Image.new("RGB", (cell * len(files), 2 * row + 40), "white")
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, row + 40, sheet.width, sheet.height), fill=GREY_GROUND)
    font = ImageFont.load_default(size=20)
    for index, (name, images) in enumerate(zip(files, columns, strict=True)):
        draw.text((index * cell + 10, 8), Path(name).stem, fill="black", font=font)
        for top in (40, row + 40 + GAP // 2):
            left = index * cell + GAP // 2
            for image in images:
                sheet.paste(image, (left, top), image)
                left += image.width + GAP
    sheet.save(target)
    print(f"{target} ({DPI} dpi, widths {arguments.sizes} in)")


if __name__ == "__main__":
    main()
