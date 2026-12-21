"""Scenes and the props sheet (ADR 0013, Phase 3).

A scene is a review picture, not an asset: it shows that the props fit a figure. The chair goes
under the figure's own hips and the desk under its own hands, both read from the posed parts, so
nothing is placed by eye and a taller or shorter figure gets a matching chair and desk.
"""

import html
import math

from .figure import THIGH_RADIUS, build_pose_turns, figure_group, world_pivot
from .props import HELD, Prop, chair, desk, mug, papers, placed
from .skeleton import FEET_Y, layout_for
from .spec import Spec
from .views import build_view_parts
from .vocab import poses_for_view

HAND_RADIUS = 21.0  # the hand capsule's radius: the desk top meets its underside
DESK_WIDTH = 440.0
FLOOR = "#d8cfbc"


def desk_scene(spec: Spec, expression: str = "neutral") -> tuple[str, dict[str, float]]:
    """The figure seated at a desk with papers and a mug. Returns the SVG and the measurements
    the layout came from (seat_y, desk_top, hip, wrist), which the tests check."""
    parts = build_view_parts(spec, "side")
    pose = poses_for_view("side")["sit_write"]
    turns = build_pose_turns(parts, pose)
    thigh = math.dist(parts["leg_upper_right"].pivot, parts["leg_lower_right"].pivot)
    drop = pose["drop_thighs"] * thigh
    hip_x, hip_y = world_pivot(parts, turns, "leg_upper_right")
    hip_y += drop
    wrist_x, wrist_y = world_pivot(parts, turns, "hand_right_open")
    wrist_y += drop
    seat_y = hip_y + THIGH_RADIUS
    desk_top = wrist_y + HAND_RADIUS
    desk_left = wrist_x - 80.0
    measures = {
        "seat_y": seat_y,
        "desk_top": desk_top,
        "hip_x": hip_x,
        "hip_y": hip_y,
        "wrist_y": wrist_y,
        "desk_left": desk_left,
    }
    layout = layout_for(spec)
    left, right = hip_x - 150, desk_left + DESK_WIDTH + 40
    top, bottom = layout.top_y - 30, FEET_Y + 30
    scene = [
        f'<rect x="{left:.0f}" y="{FEET_Y}" width="{right - left:.0f}" height="6" fill="{FLOOR}"/>',
        placed(chair(FEET_Y - seat_y), (hip_x - 14, seat_y), anchor="seat"),
        placed(desk(FEET_Y - desk_top, DESK_WIDTH), (desk_left, desk_top), anchor="surface_left"),
        figure_group(spec, {**pose, "id": spec.id}, expression, "side"),
        placed(papers(), (wrist_x + 90, desk_top), anchor="base"),
        placed(mug(), (desk_left + DESK_WIDTH - 220, desk_top), anchor="base"),
    ]
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:.0f} {top:.0f} '
        f'{right - left:.0f} {bottom - top:.0f}"><rect x="{left:.0f}" y="{top:.0f}" '
        f'width="{right - left:.0f}" height="{bottom - top:.0f}" fill="#ffffff"/>'
        f"{''.join(scene)}</svg>"
    )
    return svg, measures


def _catalogue() -> list[Prop]:
    return [*(make() for make in HELD.values()), papers(), desk(300.0, 300.0), chair(210.0)]


def props_sheet_svg() -> str:
    """Every prop in a cell, labelled, with a red dot on each named anchor."""
    cell_w, cell_h = 300, 330
    cells = []
    for index, prop in enumerate(_catalogue()):
        column, row = index % 4, index // 4
        scale = 0.5 if prop.name in ("desk", "chair") else 1.0
        x = column * cell_w + (60 if prop.name in ("desk", "chair", "papers") else cell_w / 2)
        y = row * cell_h + (130 if prop.name in ("desk", "chair") else 50)
        dots = "".join(
            f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="{3 / scale:.1f}" fill="#e02020"/>'
            for ax, ay in prop.anchors.values()
        )
        cells.append(
            f'<g transform="translate({x:.0f} {y:.0f}) scale({scale})">{prop.svg}{dots}</g>'
            f'<text x="{column * cell_w + cell_w / 2:.0f}" y="{row * cell_h + cell_h - 14}" '
            f'font-size="14" text-anchor="middle">{html.escape(prop.name)}</text>'
        )
    rows = -(-len(_catalogue()) // 4)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {4 * cell_w} {rows * cell_h}">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>{"".join(cells)}</svg>'
    )
