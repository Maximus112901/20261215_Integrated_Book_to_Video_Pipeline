"""Stills sheet of the figgen cast in toon2d's style, beside two stock archetypes.

Run from the repository root, in an environment with skia-python and numpy:
    uv run --project video --with skia-python --with numpy python video/scripts/spikes/toon2d/cast_sheet.py
Writes build/toon2d-cast/sheet.png (git-ignored). A look at the art only, not a render of a scene.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "engine"))

import skia  # noqa: E402

from toon2d.character import ARCHETYPES, draw_character, make  # noqa: E402

OUT = os.path.join(HERE, "..", "..", "..", "..", "build", "toon2d-cast")
CELL_W, CELL_H, SCALE = 330, 560, 0.72
LABEL_H = 34

POSES = [
    ("stand", "neutral"),
    ("wave", "happy"),
    ("point", "neutral"),
    ("think", "neutral"),
    ("hips", "smug"),
    ("cheer", "shocked"),
]
COMPARE = [
    "scientist",
    "cop",
    "fg-auburn-curls-gen",
    "fg-suspect-bun-dress",
    "fg-suspect-bald-sweater",
    "fg-sample-jacket",
]


def main():
    os.makedirs(OUT, exist_ok=True)
    width, height = CELL_W * len(POSES), (CELL_H + LABEL_H) * 2
    surface = skia.Surface(width, height)
    canvas = surface.getCanvas()
    canvas.clear(skia.Color(0xF4, 0xEF, 0xE6))
    font = skia.Font(skia.Typeface.MakeDefault(), 18)
    label = skia.Paint(AntiAlias=True, Color=skia.Color(0x33, 0x2A, 0x30))
    rows = [
        [("fg-auburn-curls-gen", pose, expr) for pose, expr in POSES],
        [(name, "stand", "neutral") for name in COMPARE],
    ]
    for row, cells in enumerate(rows):
        for column, (name, pose, expr) in enumerate(cells):
            if name not in ARCHETYPES:
                raise SystemExit("unknown archetype %s (is scripts/figgen/specs there?)" % name)
            x = column * CELL_W + CELL_W / 2
            y = row * (CELL_H + LABEL_H) + CELL_H - 30
            draw_character(canvas, make(name, pose=pose, expr=expr), x, y, SCALE, 0.5, "day")
            canvas.drawString(
                "%s / %s" % (name, pose),
                column * CELL_W + 12,
                row * (CELL_H + LABEL_H) + CELL_H + 22,
                font,
                label,
            )
    path = os.path.join(OUT, "sheet.png")
    surface.makeImageSnapshot().save(path)
    print(path)


if __name__ == "__main__":
    main()
