"""Measure a traced rig's proportions from its part pictures and pivots (ADR 0013, Phase 5).

Only numbers are read, never outlines: the generated figure stays procedural, so the traced art
and its licence record are not copied. A part's bounding box is the rectangle of pixels it paints.
"""

import tomllib
from pathlib import Path

from .render import svg_to_png

BOX_PARTS = (
    "head",
    "hair_back",
    "torso",
    "arm_right",
    "forearm_right",
    "hand_right_open",
    "leg_upper_right",
    "leg_lower_right",
    "foot_right",
    "character_full",
)


def _alpha_box(png: bytes) -> tuple[int, int, int, int] | None:
    import pymupdf

    pixmap = pymupdf.Pixmap(png)
    samples, width, height, count = pixmap.samples, pixmap.width, pixmap.height, pixmap.n
    xs, ys = [], []
    for y in range(height):
        row = samples[y * width * count : (y + 1) * width * count]
        for x in range(width):
            if row[x * count + count - 1] > 8:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def measure(folder: Path) -> dict:
    """Pivots and bounding boxes, in the rig's 1024 x 1536 canvas units (the picture is drawn at
    that width, so pixels are canvas units)."""
    rig = tomllib.loads((folder / "rig.toml").read_text(encoding="utf-8"))
    boxes = {}
    for name in BOX_PARTS:
        path = folder / f"{name}.svg"
        if not path.exists():
            continue
        box = _alpha_box(svg_to_png(path.read_text(encoding="utf-8"), 1024, transparent=True))
        if box:
            boxes[name] = box
    pivots = {name: tuple(entry["pivot"]) for name, entry in rig["parts"].items()}
    return {"pivots": pivots, "boxes": boxes}


def proportions(data: dict) -> dict[str, float]:
    """The ratios a spec needs, all fractions of the figure's height (top of head to soles)."""
    boxes, pivots = data["boxes"], data["pivots"]
    top = min(box[1] for name, box in boxes.items() if name in ("head", "hair_back"))
    bottom = boxes["character_full"][3]
    height = bottom - top
    head = boxes["head"]
    torso = boxes["torso"]
    return {
        "height_px": height,
        "head_frac": (head[3] - top) / height,
        "head_width_frac": (head[2] - head[0]) / height,
        "shoulder_frac": (pivots["arm_right"][1] - top) / height,
        "shoulder_span_frac": (pivots["arm_left"][0] - pivots["arm_right"][0]) / height,
        "torso_width_frac": (torso[2] - torso[0]) / height,
        "hip_frac": (pivots["leg_upper_right"][1] - top) / height,
        "hip_span_frac": (pivots["leg_upper_left"][0] - pivots["leg_upper_right"][0]) / height,
        "knee_frac": (pivots["leg_lower_right"][1] - top) / height,
        "ankle_frac": (pivots["foot_right"][1] - top) / height,
        "upper_arm_frac": (pivots["forearm_right"][1] - pivots["arm_right"][1]) / height,
    }
