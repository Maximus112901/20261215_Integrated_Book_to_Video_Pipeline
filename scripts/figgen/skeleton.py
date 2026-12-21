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


# Where each landmark sits, as a fraction of the figure's height from the top of the head to the
# soles. The defaults are the mean of the four traced kit figures (measure.py); a spec can override
# any of them with a `proportions` table, e.g. a big-headed, short-legged detective.
DEFAULTS = {"head": 0.19, "hip": 0.58, "knee": 0.755}
SHOULDER_BELOW_CHIN = 0.012  # the shoulder line, unless the spec gives `shoulder`
HEM_BELOW_HIP = {"jacket": 0.045, "sweater": 0.0, "coat": 0.0, "dress": 0.0}
SKIRT = {"coat": 0.74, "dress": 0.70}
ANKLE_ABOVE_FLOOR = 38.0
NECK = 20.0  # from the chin to the neck pivot, in nominal head units
SHOULDER_DROP = 14.0  # the arm pivot sits this far below the shoulder line


@dataclass(frozen=True)
class Layout:
    """Measurements in canvas units, derived once from the spec.

    The head is drawn at a nominal size (a 150 unit cell, `head_centre` and `chin_y` are in that
    nominal drawing) and then scaled by `head_scale` about the neck pivot, so every head, hair and
    face routine works for any head size.
    """

    top_y: float
    head_centre: Point  # nominal drawing
    chin_y: float  # nominal drawing
    neck_y: float  # the neck pivot, the same in the nominal and the scaled drawing
    head_scale: float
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
    height = spec.height_heads * HEAD_HEIGHT
    top_y = FEET_Y - height
    unit = height / 7.0  # widths and arm lengths are in sevenths of the height
    fractions = {**DEFAULTS, **spec.proportions}

    def at(fraction: float) -> float:
        return top_y + fraction * height

    head_scale = fractions["head"] * height / HEAD_HEIGHT
    neck_y = at(fractions["head"]) + NECK * head_scale
    nominal_chin = neck_y - NECK
    return Layout(
        top_y=top_y,
        head_centre=(CENTRE_X, nominal_chin - HEAD_HEIGHT / 2),
        chin_y=nominal_chin,
        neck_y=neck_y,
        head_scale=head_scale,
        shoulder_y=at(fractions.get("shoulder", fractions["head"] + SHOULDER_BELOW_CHIN)),
        shoulder_half=spec.shoulder_heads * unit / 2,
        hip_y=at(fractions["hip"]),
        hip_half=spec.hip_heads * unit / 2,
        hem_y=at(fractions.get("hem", fractions["hip"] + HEM_BELOW_HIP[spec.outfit])),
        skirt_y=at(
            fractions.get(
                "skirt", SKIRT.get(spec.outfit, fractions["hip"] + HEM_BELOW_HIP[spec.outfit])
            )
        ),
        knee_y=at(fractions["knee"]),
        ankle_y=FEET_Y - ANKLE_ABOVE_FLOOR,
        upper_arm=unit * 0.9,
        forearm=unit * 0.85,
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
        origin = (CENTRE_X - sign * flip * layout.shoulder_half, layout.shoulder_y + SHOULDER_DROP)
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
        head_pivot=(CENTRE_X, layout.neck_y),
        head_turn=turns.get("head", 0.0),
    )
