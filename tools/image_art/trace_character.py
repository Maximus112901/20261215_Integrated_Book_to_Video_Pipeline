"""Trace a series character's pictures by colour anchors, into greys or her art colours (ADR 0029).

Each colour seen in a draft is given one grey (or colour), the same in every picture. The bright
green ground is keyed out. Traced at four times the draft size, so thin glasses frames and the
eyes survive the mode filter. The anchors are the [grey_anchors] or [colour_anchors] table of a
character.toml, or of a draft of one.

Usage, from the repository root:
  uv run --no-project --with vtracer==0.6.15 --with pillow
    python tools/image_art/trace_character.py <character.toml> grey|colour <out folder> <png>...
"""

import argparse
import tomllib
from functools import partial
from pathlib import Path

from pixels import GROUND_MARK, anchor_table, character_target
from trace_flat import trace_snapped

UPSCALE = 4
MODE_FILTER = 7


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("character", type=Path, help="character.toml or a draft of one")
    parser.add_argument("mode", choices=("grey", "colour"))
    parser.add_argument("out", type=Path)
    parser.add_argument("images", type=Path, nargs="+")
    arguments = parser.parse_args()
    data = tomllib.loads(arguments.character.read_text(encoding="utf-8"))
    anchors = anchor_table(data, f"{arguments.mode}_anchors")
    choices = [*sorted(set(anchors.values())), GROUND_MARK]
    arguments.out.mkdir(parents=True, exist_ok=True)
    for source in arguments.images:
        trace_snapped(
            source,
            arguments.out,
            partial(character_target, anchors=anchors),
            choices,
            upscale=UPSCALE,
            mode_filter=MODE_FILTER,
        )


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
