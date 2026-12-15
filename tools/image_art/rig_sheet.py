"""Draw the review sheet of a character rig: the rest pose, then each joint turned (ADR 0036).

An outside tool run by hand: the app never imports it. Each part is drawn with the rotations of its
parent chain around their pivots, in z order, so the sheet tests the pivots and the parents that the
video pack will carry, not only the pictures. Panels: the rest pose and its original trace, the head
at -15 and +15 degrees, the arms at -30 and +30, the forearms at -45 and +45, and each swap state in
a close-up of the head. Reads a rig folder (rig.toml and the part SVGs) and changes nothing.

Usage, from the repository root:
  uv run --no-project --with pymupdf --with pillow python tools/image_art/rig_sheet.py
    <rig folder> <out.png> [--original <traced.svg>]
"""

import argparse
import re
import tomllib
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

PANEL_WIDTH = 330
BACKGROUND = (236, 236, 236)
# The close-ups of the swap states use a loud ground, so a hole in the head shows at once.
GAP_GROUND = "#FF00FF"


def inner_svg(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", text, flags=re.S)


def chain(parts: dict, name: str) -> list[str]:
    names = []
    while name:
        names.append(name)
        name = parts[name].get("parent")
    return names[::-1]


def pose_svg(
    folder: Path, rig: dict, turns: dict[str, float], swaps: dict[str, str], ground: str = "#FFFFFF"
) -> str:
    """The figure with `turns` (part -> degrees) and `swaps` (group -> part drawn)."""
    parts = rig["parts"]
    drawn = []
    for name in sorted(parts, key=lambda part: (parts[part]["z"], part)):
        group = parts[name].get("swap")
        if group and swaps.get(group, _rest(parts, group)) != name:
            continue
        transform = " ".join(
            f"rotate({turns.get(step, 0)} {parts[step]['pivot'][0]} {parts[step]['pivot'][1]})"
            for step in chain(parts, name)
            if turns.get(step)
        )
        drawn.append(f'<g transform="{transform}">{inner_svg(folder / f"{name}.svg")}</g>')
    x, y, width, height = rig["viewbox"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {width} {height}">'
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="{ground}"/>'
        + "".join(drawn)
        + "</svg>"
    )


def _rest(parts: dict, group: str) -> str:
    return next(name for name, part in parts.items() if part.get("swap") == group and part["rest"])


def render(
    svg: str, width: int, crop: tuple[float, float, float, float] | None = None
) -> Image.Image:
    with pymupdf.open(stream=svg.encode(), filetype="svg") as document:
        page = document[0]
        scale = width / (crop[2] - crop[0] if crop else page.rect.width)
        clip = pymupdf.Rect(*crop) if crop else None
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=clip)
        return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--original", type=Path, help="the traced pose, for the first panel")
    arguments = parser.parse_args()
    rig = tomllib.loads((arguments.folder / "rig.toml").read_text(encoding="utf-8"))
    both = lambda part, angle: {f"{part}_left": angle, f"{part}_right": angle}  # noqa: E731
    panels: list[tuple[str, dict, dict, tuple | None]] = [
        ("rest", {}, {}, None),
        ("head -15", {"head": -15}, {}, None),
        ("head +15", {"head": 15}, {}, None),
        ("arms -30", both("arm", -30), {}, None),
        ("arms +30", both("arm", 30), {}, None),
        ("forearms -45", both("forearm", -45), {}, None),
        ("forearms +45", both("forearm", 45), {}, None),
    ]
    face = (300, 60, 740, 460)
    for label, swap in (
        ("eyes_closed", {"eyes": "eyes_closed"}),
        ("mouth_open", {"mouth": "mouth_open"}),
        ("mouth_wide", {"mouth": "mouth_wide"}),
    ):
        panels.append((label, {}, swap, face))
    images = []
    if arguments.original:
        original = arguments.original.read_text(encoding="utf-8")
        images.append(("original trace", render(original, PANEL_WIDTH)))
    for label, turns, swaps, crop in panels:
        images.append(
            (
                label,
                render(
                    pose_svg(
                        arguments.folder, rig, turns, swaps, GAP_GROUND if crop else "#FFFFFF"
                    ),
                    PANEL_WIDTH,
                    crop,
                ),
            )
        )
    columns = 4
    cell_height = max(image.height for _, image in images) + 18
    rows = -(-len(images) // columns)
    sheet = Image.new("RGB", (columns * (PANEL_WIDTH + 6), rows * cell_height), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    for index, (label, image) in enumerate(images):
        left, top = (index % columns) * (PANEL_WIDTH + 6), (index // columns) * cell_height
        draw.text((left + 4, top + 3), label, fill=(0, 0, 0))
        sheet.paste(image, (left, top + 16))
    sheet.save(arguments.out)
    print(f"{arguments.out}: {sheet.width} x {sheet.height}, {len(images)} panels")


if __name__ == "__main__":
    main()
