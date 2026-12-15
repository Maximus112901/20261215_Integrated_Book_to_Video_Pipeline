"""Render traced SVGs to PNGs and run the build's own art checks on them.

--grey checks the six interior greys and the interior renderer's path rules; without it only the
SVG gate runs. Reads the app's code and changes nothing.

Usage, from the repository root:
  uv run --with pymupdf python tools/image_art/svg_render.py [--grey] [--height 600]
    <out folder> <svg>...
"""

import argparse
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from puzzlebook.core.scene.svg_art import parse_art  # noqa: E402
from puzzlebook.design.design_folder import GREYS, check_svg  # noqa: E402
from puzzlebook.design.flat_style import check_flat_art  # noqa: E402


def render(svg: str, target: Path, height: int) -> None:
    with pymupdf.open(stream=svg.encode(), filetype="svg") as document:
        page = document[0]
        scale = height / page.rect.height
        page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).save(target)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--grey", action="store_true")
    parser.add_argument("--height", type=int, default=600)
    parser.add_argument("out", type=Path)
    parser.add_argument("sources", type=Path, nargs="+")
    arguments = parser.parse_args()
    arguments.out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for source in arguments.sources:
        try:
            svg = check_svg(source.read_text(encoding="utf-8"))
            if arguments.grey:
                check_flat_art(svg, list(GREYS))
                parse_art(svg)
        except ValueError as error:
            print(f"{source.name}: FAIL {error}")
            failed += 1
            continue
        render(svg, arguments.out / f"{source.stem}.png", arguments.height)
        print(f"{source.name}: pass")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
