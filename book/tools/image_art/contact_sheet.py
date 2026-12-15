"""A labelled sheet of images, to look at many drafts or renders side by side.

Usage, from the repository root:
  uv run --no-project --with pillow python tools/image_art/contact_sheet.py
    <sheet.png> <columns> <cell height> <png>...
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw
from pixels import art_name

GAP, LABEL = 10, 26


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sheet", type=Path)
    parser.add_argument("columns", type=int)
    parser.add_argument("height", type=int)
    parser.add_argument("images", type=Path, nargs="+")
    arguments = parser.parse_args()
    cells = []
    for path in arguments.images:
        image = Image.open(path).convert("RGB")
        width = round(image.width * arguments.height / image.height)
        cells.append((art_name(path.stem), image.resize((width, arguments.height))))
    width = max(image.width for _, image in cells)
    rows = (len(cells) + arguments.columns - 1) // arguments.columns
    sheet = Image.new(
        "RGB", (arguments.columns * (width + GAP), rows * (arguments.height + LABEL)), "white"
    )
    draw = ImageDraw.Draw(sheet)
    for index, (name, image) in enumerate(cells):
        row, column = divmod(index, arguments.columns)
        left, top = column * (width + GAP), row * (arguments.height + LABEL)
        draw.text((left + 4, top + 4), name, fill="black")
        sheet.paste(image, (left, top + 20))
    arguments.sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(arguments.sheet)
    print(f"{arguments.sheet}: {sheet.width} x {sheet.height}")


if __name__ == "__main__":
    main()
