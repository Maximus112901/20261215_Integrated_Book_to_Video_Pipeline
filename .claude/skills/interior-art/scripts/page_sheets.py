"""Contact sheets of the pages that carry art, from a preview with and without it.

  uv run --with pymupdf --with pillow python .claude/skills/interior-art/scripts/page_sheets.py
      --art <preview>/out-art/interior.pdf --plain <preview>/out-noart/interior.pdf
      --tags <folder>/tag_pages.json --to <scratch folder>

Writes: page-NNN.png (each art page, 150 dpi), sheet-tag-pages.png (all of them, small),
sheet-closeups.png (every placement, code drawing beside traced art) and sheet-smallest.png
(each object where it prints smallest, at 200 dpi: the weak-object look).
"""

import argparse
import json

import pymupdf
from PIL import Image, ImageDraw, ImageFont
from scratch import readable, writable

BACKGROUND = (110, 120, 135)
GAP = 16
LABEL = 30


def render(page, dpi: int, clip=None) -> Image.Image:
    pixels = page.get_pixmap(dpi=dpi, clip=clip, colorspace=pymupdf.csRGB)
    return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def contact_sheet(cells: list[tuple[Image.Image, str]], columns: int, path) -> None:
    width = max(image.width for image, _ in cells)
    height = max(image.height for image, _ in cells)
    rows = (len(cells) + columns - 1) // columns
    size = (columns * (width + GAP) + GAP, rows * (height + LABEL + GAP) + GAP)
    sheet = Image.new("RGB", size, BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=20)
    for index, (image, label) in enumerate(cells):
        left = GAP + index % columns * (width + GAP)
        top = GAP + index // columns * (height + LABEL + GAP)
        draw.text((left, top), label, fill="white", font=font)
        sheet.paste(image, (left, top + LABEL))
    sheet.save(path)
    print(path)


def around(page, hit: dict, side_pt: float) -> pymupdf.Rect:
    """A square around a placement. The log counts y from the bottom, PyMuPDF from the top."""
    x, y = hit["x"], page.rect.height - hit["y"]
    half = side_pt / 2
    return pymupdf.Rect(x - half, y - half, x + half, y + half) & page.rect


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--art", required=True)
    parser.add_argument("--plain", required=True)
    parser.add_argument("--tags", required=True)
    parser.add_argument("--to", required=True)
    arguments = parser.parse_args()

    art = pymupdf.open(readable(arguments.art))
    plain = pymupdf.open(readable(arguments.plain))
    uses = json.loads(readable(arguments.tags).read_text(encoding="utf-8"))
    if not uses:
        parser.error("No art was placed on any page")
    target = writable(arguments.to)
    target.mkdir(parents=True, exist_ok=True)

    tags_on: dict[int, list[str]] = {}
    for tag, hits in uses.items():
        for hit in hits:
            tags_on.setdefault(hit["page"], []).append(tag)

    cells = []
    for number in sorted(tags_on):
        page = art[number - 1]
        render(page, 150).save(target / f"page-{number:03d}.png")
        cells.append((render(page, 60), f"p{number}: {', '.join(sorted(set(tags_on[number])))}"))
    contact_sheet(cells, 6, target / "sheet-tag-pages.png")

    pairs, smallest = [], []
    for tag, hits in sorted(uses.items()):
        for hit in hits:
            side = max(hit["width_in"], hit["height_in"]) * 72 * 1.6
            pair = Image.new("RGB", (560, 270), (235, 235, 235))
            for column, document in enumerate((plain, art)):
                page = document[hit["page"] - 1]
                clip = around(page, hit, side)
                # Rendered to fill the cell: the sheet shows shape and greys, not print size.
                crop = render(page, round(270 * 72 / max(clip.width, clip.height)), clip)
                pair.paste(crop, (column * 290, 0))
            ImageDraw.Draw(pair).line((280, 0, 280, 270), fill=(200, 0, 0), width=3)
            label = f"p{hit['page']} {tag} {hit['width_in']} in (code | traced)"
            pairs.append((pair, label))
        weakest = min(hits, key=lambda hit: hit["width_in"])
        page = art[weakest["page"] - 1]
        crop = render(page, 200, around(page, weakest, 2.0 * 72))
        smallest.append((crop, f"p{weakest['page']} {tag} {weakest['width_in']} in"))
    contact_sheet(pairs, 3, target / "sheet-closeups.png")
    contact_sheet(smallest, 4, target / "sheet-smallest.png")


if __name__ == "__main__":
    main()
