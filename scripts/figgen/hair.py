"""Hair in every view (ADR 0013, Phase 5). One style is one set of drawings per view.

Styles: short, curly, curly_long (curls to the shoulders), long (a smooth fall to the shoulders),
bun, bald. `behind` is drawn behind the head (the rig's hair_back part), `cap` over it.
"""

import math
import random

from . import shapes
from .skeleton import Layout
from .spec import Spec

HEAD_RX = 58.0
SIDE_RX = 54.0


def _head(layout: Layout) -> tuple[float, float, float]:
    centre_x, centre_y = layout.head_centre
    return centre_x, centre_y, layout.chin_y - centre_y


def _curl(rng: random.Random, x: float, y: float, fill: str) -> str:
    return shapes.ellipse((x, y), rng.uniform(19, 25), rng.uniform(19, 25), fill)


def _arc_of_curls(spec, centre, radius, start, step, count, jitter_seed=None) -> str:
    rng = random.Random(spec.seed if jitter_seed is None else jitter_seed)
    out = []
    for index in range(count):
        angle = math.radians(start + index * step)
        x = centre[0] + math.cos(angle) * radius[0] + rng.uniform(-3, 3)
        y = centre[1] + math.sin(angle) * radius[1] + rng.uniform(-3, 3)
        out.append(_curl(rng, x, y, spec.palette["hair"]))
    return "".join(out)


def _falling_curls(spec, columns: list[float], top: float, rows: tuple[int, ...]) -> str:
    rng = random.Random(spec.seed + 1)
    return "".join(
        _curl(rng, x + rng.uniform(-3, 3), top + dy, spec.palette["hair"])
        for x in columns
        for dy in rows
    )


def _panel(spec, left: float, right: float, top: float, bottom: float) -> str:
    """A smooth fall of hair: a rounded block."""
    n = shapes.number
    return shapes.path(
        f"M{n(left)} {n(top)} Q{n(left - 8)} {n(bottom)} {n(left + 22)} {n(bottom + 2)} "
        f"L{n(right - 22)} {n(bottom + 2)} Q{n(right + 8)} {n(bottom)} {n(right)} {n(top)} Z",
        spec.palette["hair"],
    )


def behind_front(spec: Spec, layout: Layout) -> str:
    """Hair behind the head, front view. Empty when the style has none."""
    centre_x, centre_y, radius_y = _head(layout)
    style, ring = spec.hair_style, (HEAD_RX + 6, radius_y - 2)
    arc = (centre_x, centre_y - 10)
    if style in ("curly", "curly_long"):
        curls = _arc_of_curls(spec, arc, ring, 200, 140 / 14, 15)
        if style == "curly":
            return curls
        sides = [centre_x - HEAD_RX - 12, centre_x + HEAD_RX + 12]
        return curls + _falling_curls(spec, sides, centre_y, (20, 48, 76, 102))
    if style == "long":
        return _panel(
            spec,
            centre_x - HEAD_RX - 12,
            centre_x + HEAD_RX + 12,
            centre_y - 10,
            layout.chin_y + 80,
        )
    if style == "bun":
        return shapes.ellipse((centre_x, centre_y - radius_y - 14), 28, 28, spec.palette["hair"])
    return ""


def cap_front(spec: Spec, layout: Layout) -> str:
    """Hair over the head, front view."""
    centre_x, centre_y, radius_y = _head(layout)
    radius_x, hair = HEAD_RX, spec.palette["hair"]
    if spec.hair_style == "bald":
        return ""
    if spec.hair_style in ("curly", "curly_long"):
        return shapes.path(
            f"M{centre_x - radius_x} {centre_y - 14} A{radius_x} {radius_y - 8} 0 0 1 "
            f"{centre_x + radius_x} {centre_y - 14} Q{centre_x} {centre_y - 40} "
            f"{centre_x - radius_x} {centre_y - 14} Z",
            hair,
        )
    return shapes.path(
        f"M{centre_x - radius_x - 5} {centre_y - 4} "
        f"A{radius_x + 5} {radius_y + 7} 0 0 1 {centre_x + radius_x + 5} {centre_y - 4} "
        f"Q{centre_x + radius_x - 4} {centre_y - 34} {centre_x} {centre_y - 36} "
        f"Q{centre_x - radius_x + 4} {centre_y - 34} {centre_x - radius_x - 5} {centre_y - 4} Z",
        hair,
    )


def behind_side(spec: Spec, layout: Layout, head_x: float) -> str:
    _, centre_y, radius_y = _head(layout)
    style, radius_x = spec.hair_style, SIDE_RX
    if style in ("curly", "curly_long"):
        curls = _arc_of_curls(
            spec, (head_x, centre_y - 8), (radius_x + 4, radius_y - 2), 150, 200 / 12, 13
        )
        if style == "curly":
            return curls
        return curls + _falling_curls(spec, [head_x - radius_x + 2], centre_y, (20, 46, 72, 98))
    if style == "long":
        n = shapes.number
        return shapes.path(
            f"M{n(head_x - radius_x - 6)} {n(centre_y - 10)} "
            f"Q{n(head_x - radius_x - 20)} {n(layout.chin_y + 80)} {n(head_x - radius_x + 6)} "
            f"{n(layout.chin_y + 82)} L{n(head_x - 8)} {n(layout.chin_y + 82)} "
            f"L{n(head_x - 10)} {n(centre_y + 10)} Z",
            spec.palette["hair"],
        )
    if style == "bun":
        return shapes.ellipse(
            (head_x - radius_x + 14, centre_y - radius_y + 12), 26, 26, spec.palette["hair"]
        )
    return ""


def cap_side(spec: Spec, layout: Layout, head_x: float) -> str:
    """The hair over the top of a profile head. Its outer edge is the head's own outline, a little
    enlarged, so no skin shows between the cap and the curls behind it."""
    if spec.hair_style == "bald":
        return ""
    _, centre_y, radius_y = _head(layout)
    reach_x, reach_y = SIDE_RX + 4, radius_y + 4
    n = shapes.number

    def edge_x(dy: float, sign: float) -> float:  # a point of the enlarged ellipse at height dy
        return head_x + sign * reach_x * math.sqrt(1 - (dy / reach_y) ** 2)

    back_y, front_y = centre_y + 26, centre_y - 24
    return shapes.path(
        f"M{n(edge_x(26, -1))} {n(back_y)} "
        f"A{n(reach_x)} {n(reach_y)} 0 0 1 {n(head_x)} {n(centre_y - reach_y)} "
        f"A{n(reach_x)} {n(reach_y)} 0 0 1 {n(edge_x(24, 1))} {n(front_y)} "
        f"Q{n(head_x + 8)} {n(centre_y - 34)} {n(head_x - SIDE_RX + 16)} {n(centre_y + 4)} Z",
        spec.palette["hair"],
    )


def cover_back(spec: Spec, layout: Layout) -> str:
    """The whole back of the head, seen from behind. Long styles fall over the neck."""
    centre_x, centre_y, radius_y = _head(layout)
    colour = spec.palette["skin"] if spec.hair_style == "bald" else spec.palette["hair"]
    out = [shapes.ellipse((centre_x, centre_y + 2), 62, radius_y + 4, colour)]
    if spec.hair_style in ("curly", "curly_long", "bun"):
        out.append(behind_front(spec, layout))
    if spec.hair_style == "curly_long":
        out.append(shapes.ellipse((centre_x, centre_y + radius_y + 30), 66, 52, colour))
    if spec.hair_style == "long":
        out.append(_panel(spec, centre_x - 70, centre_x + 70, centre_y, layout.chin_y + 80))
    return "".join(out)
