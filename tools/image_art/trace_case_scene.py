"""Trace a whole case scene into the six greys (ADR 0029).

The draft is cut into regions of like colour and each region takes one grey (ADR 0033). Black is
kept for near-black pixels only (L* below 7), so a dark coat stays dark grey. Where a scene leaks
one of the character's colours, it takes her grey for that colour; a companion's colours (ADR 0032)
are read first. Every other pixel takes the grey nearest in lightness. Nothing is keyed out: a scene
has its own ground.

Usage, from the repository root:
  uv run --no-project --with vtracer==0.6.15 --with pillow --with numpy
    --with scikit-image==0.26.0 python tools/image_art/trace_case_scene.py
    [--companion <companion.toml>] <character.toml> <out folder> <png>...
"""

import argparse
import tomllib
from functools import partial
from pathlib import Path

from greys import GREYS
from pixels import anchor_table, scene_grey
from regions import snapped_by_region
from trace_flat import trace_snapped

UPSCALE = 4  # her face is small in a scene: at 2 the glasses closed up and the mouth went
MODE_FILTER = 5
SPECKLE = 8  # at 24 her eyes and mouth are dropped as speckles
# Tuned by eye on one book's six scenes.
REGION_SHRINK = 2  # segmented at half the traced size
REGION_SCALE = 100  # higher gives fewer, larger regions; at 300 rain and curtain folds were lost
REGION_MIN = 60  # pixels of the shrunk picture
TWIN_LIGHTNESS = 2.0  # L*: touching regions this close take one grey
EDGE_BAND = 7  # pixels of the traced picture, an odd number


def grey_anchors(path: Path) -> dict[str, str]:
    return anchor_table(tomllib.loads(path.read_text(encoding="utf-8")), "grey_anchors")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("character", type=Path, help="the character's character.toml")
    parser.add_argument("out", type=Path)
    parser.add_argument("images", type=Path, nargs="+")
    parser.add_argument("--companion", type=Path, help="the book companion's companion.toml")
    arguments = parser.parse_args()
    anchors = grey_anchors(arguments.character)
    companion = grey_anchors(arguments.companion) if arguments.companion else None
    arguments.out.mkdir(parents=True, exist_ok=True)
    for source in arguments.images:
        trace_snapped(
            source,
            arguments.out,
            partial(scene_grey, anchors=anchors, companion=companion),
            list(GREYS),
            upscale=UPSCALE,
            mode_filter=MODE_FILTER,
            speckle=SPECKLE,
            snap=partial(
                snapped_by_region,
                shrink=REGION_SHRINK,
                scale=REGION_SCALE,
                min_size=REGION_MIN,
                tolerance=TWIN_LIGHTNESS,
                edge_band=EDGE_BAND,
            ),
        )


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
