"""Map every fill of an SVG to the nearest colour of a design's art_palette (CIEDE2000).

Usage, from the repository root:
  uv run python .claude/skills/colour-palette/scripts/snap.py <in.svg> <out.svg> --design <folder>

Writes a new file and never overwrites: the traced file and its reference image stay as made. A
snapped colour can still be the wrong one (a shadow can land on the clue colour), so look at it.
"""

import argparse
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path

from puzzlebook.design.colour import nearest_colour

FILL = re.compile(r'(\bfill=")(#[0-9A-Fa-f]{6})(")')


def snap(svg: str, art_palette: list[str]) -> tuple[str, Counter]:
    """The SVG with palette fills, and how often each colour was changed."""
    changes: Counter = Counter()

    def replace(match: re.Match) -> str:
        colour = match.group(2)
        target = nearest_colour(colour, art_palette)
        if target.upper() != colour.upper():
            changes[(colour.upper(), target.upper())] += 1
        return match.group(1) + target + match.group(3)

    return FILL.sub(replace, svg), changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--design", type=Path, required=True)
    arguments = parser.parse_args()
    settings = tomllib.loads((arguments.design / "design.toml").read_text(encoding="utf-8"))
    art_palette = settings.get("art_palette")
    if not art_palette:
        print("design.toml has no art_palette")
        return 1
    if arguments.target.exists():
        print(f"{arguments.target} exists; give a new file name")
        return 1
    text, changes = snap(arguments.source.read_text(encoding="utf-8"), art_palette)
    arguments.target.write_text(text, encoding="utf-8")
    for (before, after), count in sorted(changes.items()):
        print(f"{before} -> {after}: {count}")
    print(f"Wrote {arguments.target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
