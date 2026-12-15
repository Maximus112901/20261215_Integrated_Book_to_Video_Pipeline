"""Put our own grey picture of a series character, or of a book's companion, into ComfyUI's input
folder (ADR 0029, ADR 0032).

The picture is one grey pose of the character's folder, or the grey.svg of a book's companion
folder, on white: the only reference images a case scene is drawn from. The folder passes its
licence gate first.

Usage, from the repository root:
  uv run --with pymupdf python tools/image_art/character_reference.py --id <id>
  uv run --with pymupdf python tools/image_art/character_reference.py --id <id> --book <slug>
"""

import argparse
from pathlib import Path

from job_records import INPUT_FOLDER
from svg_render import ROOT, render

from puzzlebook.design import companion_folder, load_character, load_companion
from puzzlebook.design.character import scene_reference_name
from puzzlebook.design.companion import GREY_ART, companion_reference_name

POSE = "pose-p1.svg"
HEIGHT = 768
# The art is cut out, so a ground is drawn under it: a transparent one reaches the model black.
GROUND = '<rect x="-10000" y="-10000" width="30000" height="30000" fill="#FFFFFF"/>'


def on_white(svg: str) -> str:
    opening = svg.index(">", svg.index("<svg")) + 1
    return svg[:opening] + GROUND + svg[opening:]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--id", required=True)
    parser.add_argument("--book", help="the book slug, when --id names that book's companion")
    parser.add_argument("--to", type=Path, default=INPUT_FOLDER)
    arguments = parser.parse_args()
    if arguments.book:
        folder = companion_folder(ROOT, arguments.book)
        art = load_companion(folder, arguments.id).art[GREY_ART]
        name = companion_reference_name(arguments.book, arguments.id)
    else:
        character = load_character(arguments.id)
        if POSE not in character.art:
            raise SystemExit(f"{arguments.id} has no {POSE}")
        art, name = character.art[POSE], scene_reference_name(arguments.id)
    arguments.to.mkdir(parents=True, exist_ok=True)
    target = arguments.to / name
    render(on_white(art), target, HEIGHT)
    print(target)


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
