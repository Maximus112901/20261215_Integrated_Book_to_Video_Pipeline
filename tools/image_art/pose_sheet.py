"""Draw every pose and expression of a posable rig on a loud ground, so a gap at a joint shows.

An outside tool run by hand: the app never imports it. It reads the part files with the rig's own
checks, so it works on a candidate rig that has no likeness record yet. It composes with the app's
composer, so the sheet shows what `video-pack` draws. It changes nothing.

Usage, from the repository root:
  uv run --with pymupdf --with pillow python tools/image_art/pose_sheet.py <rig folder> <out.png>
    [--character <character.toml>] [--ground "#33DD33"] [--faces-only]
"""

import argparse
import tomllib
from pathlib import Path

from puzzlebook.design.pose import (
    Piece,
    compose,
    face_box,
    load_dog_poses,
    load_expressions,
    load_poses,
    pose_box,
    svg_of,
)
from puzzlebook.design.rig import DOG, Rig, RigSpec, load_rig, part_file, read_paths

CELL = 340


def read_pieces(folder: Path, palette: list[str] | None = None) -> tuple[dict[str, Piece], tuple]:
    spec = RigSpec.model_validate(tomllib.loads((folder / "rig.toml").read_text(encoding="utf-8")))
    palette = spec.palette or palette
    view_box = tuple(spec.viewbox)
    pieces = {}
    for name, part in spec.parts.items():
        text = (folder / part_file(name)).read_text(encoding="utf-8")
        paths = read_paths(text, part_file(name), palette, view_box)
        drawn = tuple((path.d, path.fill) for path in paths)
        pieces[name] = Piece(part.pivot, part.parent, part.z, part.swap, part.rest, drawn)
    return pieces, view_box


def candidate_rig(rig_id: str, rigs_dir: Path) -> Rig:
    """A rig through its whole gate but the owner's likeness record: for review only."""
    return load_rig(rig_id, rigs_dir, owner_signed=False)


def render(paths, view_box, width: int, ground: str):
    import pymupdf  # here, so pose_scene.py needs no picture library
    from PIL import Image

    x, y, w, h = view_box
    back = f'<path d="M{x} {y}H{x + w}V{y + h}H{x}Z" fill="{ground}"/>'
    svg = svg_of(paths, view_box).replace("<path", back + "<path", 1)
    with pymupdf.open(stream=svg.encode(), filetype="svg") as document:
        page = document[0]
        scale = width / page.rect.width
        pixels = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale))
        return Image.frombytes("RGB", (pixels.width, pixels.height), pixels.samples)


def grid(images: list, columns: int):
    from PIL import Image, ImageDraw

    width, height = images[0][1].width, images[0][1].height + 16
    rows = -(-len(images) // columns)
    sheet = Image.new("RGB", (columns * (width + 6), rows * height), "#ECECEC")
    draw = ImageDraw.Draw(sheet)
    for index, (label, image) in enumerate(images):
        left, top = (index % columns) * (width + 6), (index // columns) * height
        draw.text((left + 4, top + 2), label, fill="#000000")
        sheet.paste(image, (left, top + 14))
    return sheet


def stack(sheets: list):
    from PIL import Image

    width = max(sheet.width for sheet in sheets)
    joined = Image.new("RGB", (width, sum(sheet.height for sheet in sheets)), "#ECECEC")
    top = 0
    for sheet in sheets:
        joined.paste(sheet, (0, top))
        top += sheet.height
    return joined


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--character", type=Path, help="character.toml, for its colour anchors")
    parser.add_argument("--ground", default="#33DD33")
    parser.add_argument("--faces-only", action="store_true")
    arguments = parser.parse_args()
    palette = None
    if arguments.character:
        data = tomllib.loads(arguments.character.read_text(encoding="utf-8"))
        palette = list(data["colour_anchors"].values())
    pieces, view_box = read_pieces(arguments.folder, palette)
    spec = tomllib.loads((arguments.folder / "rig.toml").read_text(encoding="utf-8"))
    dog = spec.get("kind") == DOG
    sheets = []
    if not dog:  # a dog has no expressions
        box = face_box(pieces)
        faces = [
            (name, render(compose(pieces, swaps=one.swaps()), box, CELL, arguments.ground))
            for name, one in load_expressions().items()
        ]
        sheets.append(grid(faces, 5))
    if dog or not arguments.faces_only:
        poses = []
        for name, one in (load_dog_poses(arguments.folder) if dog else load_poses()).items():
            paths = compose(pieces, one.turns, one.swaps(), one.front)
            poses.append((name, render(paths, pose_box(view_box), CELL, arguments.ground)))
        sheets.insert(0, grid(poses, 3 if dog else 4))
    sheet = stack(sheets)
    sheet.save(arguments.out)
    print(f"{arguments.out}: {sheet.width} x {sheet.height}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError) as error:
        raise SystemExit(f"Error: {error}") from error
