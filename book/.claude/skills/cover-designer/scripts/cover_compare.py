"""Covers side by side: the full wrap, the front, the author line and thumbnails.

  uv run --with pymupdf --with pillow python .claude/skills/cover-designer/scripts/cover_compare.py
      [--old <copy of the old cover.pdf>] --new <scratch cover.pdf> [<more>] --to <scratch folder>

--new takes up to three candidates. Every file must be outside out/ (copy an exported one first).
The front is cut at the trim size and bleed of config.toml, so every cover must be this project's
trim.
"""

import argparse
import sys
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

from puzzlebook.config import load_config

# The path guards live with the other art review scripts.
sys.path.append(str(Path(__file__).resolve().parents[2] / "interior-art" / "scripts"))

THUMBNAIL_HEIGHTS = (500, 160)  # the two sizes Amazon shows a cover at (cover-designer skill)
CANDIDATE_LABELS = ("A", "B", "C")
GAP = 16
LABEL = 28


def render(page, dpi: int, clip=None) -> Image.Image:
    pixels = page.get_pixmap(dpi=dpi, clip=clip, colorspace=pymupdf.csRGB)
    return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def side_by_side(images: dict[str, Image.Image], path: Path, stacked: bool = False) -> None:
    cells = list(images.items())
    widths = [image.width for _, image in cells]
    heights = [image.height + LABEL for _, image in cells]
    if stacked:
        size = (max(widths) + 2 * GAP, sum(heights) + GAP * (len(cells) + 1))
    else:
        size = (sum(widths) + GAP * (len(cells) + 1), max(heights) + 2 * GAP)
    sheet = Image.new("RGB", size, (90, 90, 90))
    draw = ImageDraw.Draw(sheet)
    left, top = GAP, GAP
    for label, image in cells:
        draw.text((left, top), label, fill="white", font=ImageFont.load_default(size=18))
        sheet.paste(image, (left, top + LABEL))
        if stacked:
            top += image.height + LABEL + GAP
        else:
            left += image.width + GAP
    sheet.save(path)
    print(path)


def main() -> None:
    from scratch import readable, writable

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--old")
    parser.add_argument("--new", required=True, nargs="+")
    parser.add_argument("--to", required=True)
    arguments = parser.parse_args()
    if len(arguments.new) > len(CANDIDATE_LABELS):
        parser.error(f"--new takes at most {len(CANDIDATE_LABELS)} covers")
    labels = ["NEW"] if len(arguments.new) == 1 else CANDIDATE_LABELS
    # Fewer covers than labels is normal; the count above is already checked.
    files = dict(zip(labels, arguments.new, strict=False))
    if arguments.old:
        files = {"OLD": arguments.old, **files}
    pages = {label: pymupdf.open(readable(path))[0] for label, path in files.items()}
    target = writable(arguments.to)
    target.mkdir(parents=True, exist_ok=True)

    config = load_config()
    trim = config.layout.trim_width_in * 72
    bleed = config.kdp.bleed_in * 72
    fronts, authors = {}, {}
    for label, page in pages.items():
        right, bottom = page.rect.width - bleed, page.rect.height - bleed
        front = pymupdf.Rect(right - trim, bleed, right, bottom)
        fronts[label] = render(page, 150, front)
        authors[label] = render(page, 220, pymupdf.Rect(front.x0, bottom - 130, right, bottom))

    wraps = {label: render(page, 110) for label, page in pages.items()}
    side_by_side(wraps, target / "cover-wrap-compare.png", stacked=True)
    side_by_side(fronts, target / "cover-front-full.png")
    side_by_side(authors, target / "cover-author-zoom.png")
    for height in THUMBNAIL_HEIGHTS:
        small = {
            label: image.resize((height * image.width // image.height, height), Image.LANCZOS)
            for label, image in fronts.items()
        }
        side_by_side(small, target / f"cover-thumb-{height}.png")


if __name__ == "__main__":
    main()
