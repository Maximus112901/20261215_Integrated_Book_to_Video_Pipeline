"""A sprite atlas of one figgen cast member drawn by toon2d: every pose once, plus an 8 frame walk.

Run from the repository root, in an environment with skia-python and numpy:
    uv run --project video --with skia-python --with numpy python video/scripts/spikes/toon2d/cast_atlas.py [archetype]
Writes build/toon2d-cast/<archetype>-atlas.png and .json (git-ignored), in the figgen-atlas format
that scripts/figgen/atlas.py reads. Frames are transparent, drawn on one fixed canvas with a shared
ground point, in the 'day' mood. Only the head is an anchor: toon2d does not report where its hands are.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(HERE, "engine"))
sys.path.insert(0, os.path.join(REPO, "scripts"))

import skia  # noqa: E402

from figgen.toon import atlas_manifest, grid_rects  # noqa: E402
from toon2d.character import ARCHETYPES, draw_character, make  # noqa: E402

SCALE = 0.6
FRAME = (340, 440)
GROUND = (170, 416)  # the soles, outline included
HEAD_ABOVE_FEET = 375  # character.head_box: the head centre, in character units
POSES = ["stand", "wave", "point", "think", "hips", "shrug", "arms_crossed", "cheer", "hold", "sit"]
WALK_PERIOD = 1 / 1.9  # seconds; pose_angles walks at 1.9 steps a second
WALK_FRAMES = 8


def main(name):
    if name not in ARCHETYPES:
        raise SystemExit("unknown archetype %s" % name)
    entries, draws = [], []
    for pose in POSES:
        entries.append({"name": pose, "pose": pose, "expression": "neutral"})
        draws.append((pose, 0.5))
    walk = []
    for i in range(WALK_FRAMES):
        label = "walk_%d" % (i + 1)
        walk.append(label)
        entries.append({"name": label, "pose": "walk", "expression": "neutral"})
        draws.append(("walk", i * WALK_PERIOD / WALK_FRAMES))
    for entry in entries:
        entry["anchors"] = {"head": [GROUND[0], round(GROUND[1] - HEAD_ABOVE_FEET * SCALE)]}
    rig_id = name
    image = "%s-atlas.png" % name
    manifest = atlas_manifest(rig_id, image, FRAME, GROUND, SCALE, entries, {"walk": walk})
    rects, size = grid_rects(len(entries), FRAME)
    surface = skia.Surface(size[0], size[1])
    canvas = surface.getCanvas()
    canvas.clear(skia.ColorTRANSPARENT)
    for (pose, t), rect in zip(draws, rects):
        canvas.save()
        canvas.clipRect(skia.Rect.MakeXYWH(*rect))
        draw_character(
            canvas,
            make(name, pose=pose, expr="neutral"),
            rect[0] + GROUND[0],
            rect[1] + GROUND[1],
            SCALE,
            t,
            "day",
        )
        canvas.restore()
    out = os.path.join(REPO, "build", "toon2d-cast")
    os.makedirs(out, exist_ok=True)
    surface.makeImageSnapshot().save(os.path.join(out, image))
    with open(os.path.join(out, "%s-atlas.json" % name), "w", encoding="utf-8") as handle:
        handle.write(json.dumps(manifest, indent=2) + "\n")
    print("%s: %d frames, %dx%d" % (name, len(entries), size[0], size[1]))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fg-auburn-curls-gen")
