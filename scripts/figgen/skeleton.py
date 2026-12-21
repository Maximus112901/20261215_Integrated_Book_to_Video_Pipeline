"""Joint positions by forward kinematics, in the rig's own conventions (ADR 0040).

The canvas is 1024 x 1536 with the soles on FEET_Y, as in assets/rigs. A turn is degrees about a
part's pivot, clockwise on the page, and a child inherits its parent's turn. The figure is built
in an A-pose (arms 14 degrees out), so the `stand` pose of poses.toml lowers the arms.
"""

import math
from dataclasses import dataclass

from .spec import Spec

CANVAS_W, CANVAS_H = 1024, 1536
FEET_Y = 1400.0
CENTRE_X = 512.0
HEAD_HEIGHT = 150.0
REST_ARM_OUT = 14.0

Point = tuple[float, float]


def direction(degrees_clockwise_from_down: float) -> Point:
    """Unit vector for an angle measured clockwise on the page from straight down."""
    radians = math.radians(degrees_clockwise_from_down)
    return (-math.sin(radians), math.cos(radians))


def step(origin: Point, degrees: float, length: float) -> Point:
    dx, dy = direction(degrees)
    return (origin[0] + dx * length, origin[1] + dy * length)


@dataclass(frozen=True)
class Layout:
    """Measurements in canvas units, derived once from the spec."""

    top_y: float
    head_centre: Point
    chin_y: float
    shoulder_y: float
    shoulder_half: float
    hip_y: float
    hip_half: float
    hem_y: float
    skirt_y: float  # the hem of a coat or dress; the same as hem_y for a short top
    knee_y: float
    ankle_y: float
    upper_arm: float
    forearm: float


def layout_for(spec: Spec) -> Layout:
    top_y = FEET_Y - spec.height_heads * HEAD_HEIGHT
    unit = spec.height_heads * HEAD_HEIGHT / 7.0  # proportions are drawn for 7 heads, then scaled

    def at(heads_from_top: float) -> float:
        return top_y + heads_from_top * unit

    hem_heads = {"jacket": 3.75, "sweater": 3.45, "coat": 3.5, "dress": 3.5}[spec.outfit]
    skirt_heads = {"coat": 5.0, "dress": 4.9}.get(spec.outfit, hem_heads)
    return Layout(
        top_y=top_y,
        head_centre=(CENTRE_X, top_y + unit / 2),
        chin_y=at(1.0),
        shoulder_y=at(1.3),
        shoulder_half=spec.shoulder_heads * unit / 2,
        hip_y=at(3.45),
        hip_half=spec.hip_heads * unit / 2,
        hem_y=at(hem_heads),
        skirt_y=at(skirt_heads),
        knee_y=at(5.4),
        ankle_y=at(6.75),
        upper_arm=unit * 1.45,
        forearm=unit * 1.25,
    )


@dataclass(frozen=True)
class Joints:
    shoulder: dict[str, Point]
    elbow: dict[str, Point]
    wrist: dict[str, Point]
    hand: dict[str, Point]
    head_pivot: Point
    head_turn: float


def solve(layout: Layout, turns: dict[str, float], mirror: bool = False) -> Joints:
    """Place both arms and the head pivot for a pose's turns. `mirror` is the back view, where
    the figure's right arm is on the right of the page."""
    flip = -1.0 if mirror else 1.0
    shoulder, elbow, wrist, hand = {}, {}, {}, {}
    for side, sign in (("right", 1.0), ("left", -1.0)):
        origin = (CENTRE_X - sign * flip * layout.shoulder_half, layout.shoulder_y + 14)
        upper_angle = sign * flip * REST_ARM_OUT + turns.get(f"arm_{side}", 0.0)
        fore_angle = upper_angle + turns.get(f"forearm_{side}", 0.0)
        shoulder[side] = origin
        elbow[side] = step(origin, upper_angle, layout.upper_arm)
        wrist[side] = step(elbow[side], fore_angle, layout.forearm)
        hand[side] = step(wrist[side], fore_angle, 22.0)
    return Joints(
        shoulder=shoulder,
        elbow=elbow,
        wrist=wrist,
        hand=hand,
        head_pivot=(CENTRE_X, layout.chin_y + 20),
        head_turn=turns.get("head", 0.0),
    )
