"""The other views of a figure: side, back and three-quarter (ADR 0013, Phase 2).

Every view uses the front rig's part names and swap groups, so a pose names the same parts. A view
draws them differently: the side view has a near and a far limb and a profile head, the back view
has hair where the face was, and the three-quarter view turns only the head. Limbs are 2D: a side
view faces right, so a positive turn swings a limb backward and a negative one forward.
"""

import math
import random

from . import shapes
from .figure import (
    Part,
    _brows,
    _eyes,
    _hand,
    _head,
    _mouth,
    _ring,
    _torso,
    build_parts,
)
from .props import held_prop, placed
from .skeleton import CENTRE_X, FEET_Y, layout_for
from .spec import Spec

VIEWS = ("front", "side", "back", "three_quarter")
FAR_SHADE = 0.8
FACE_GROUPS = ("eyes_", "brows_", "mouth_")


def build_view_parts(
    spec: Spec, view: str = "front", held: tuple[str, ...] = ()
) -> dict[str, Part]:
    """The parts of a view. `held` lists props as "name@side", e.g. "lantern@right"."""
    builders = {
        "front": build_parts,
        "back": _back,
        "three_quarter": _three_quarter,
        "side": _side,
    }
    if view not in builders:
        raise KeyError(f"unknown view {view!r}; known: {list(VIEWS)}")
    parts = builders[view](spec)
    for item in held:
        _hold(parts, item)
    return parts


PALM = 20.0  # from the wrist to the middle of the hand


def _hold(parts: dict[str, Part], item: str) -> None:
    """Add a prop as a part of the forearm, its `grip` in the palm and its length along the arm."""
    name, _, side = item.partition("@")
    if side not in ("right", "left"):
        raise ValueError(f"a held prop is written name@right or name@left, not {item!r}")
    if any(key.startswith("prop_") and key.endswith(f"_{side}") for key in parts):
        raise ValueError(f"the {side} hand already holds a prop")
    prop = held_prop(name)
    elbow, wrist = parts[f"forearm_{side}"].pivot, parts[f"hand_{side}_open"].pivot
    length = math.dist(elbow, wrist)
    forward = ((wrist[0] - elbow[0]) / length, (wrist[1] - elbow[1]) / length)
    palm = (wrist[0] + forward[0] * PALM, wrist[1] + forward[1] * PALM)
    turn = math.degrees(math.atan2(-forward[0], forward[1]))
    svg = placed(prop, palm, turn, "grip")
    part_name = f"prop_{name}_{side}"
    parts[part_name] = Part(part_name, palm, 33, f"forearm_{side}", None, True, svg, prop.level)


def _replace(parts: dict[str, Part], name: str, svg: str) -> None:
    old = parts[name]
    parts[name] = Part(name, old.pivot, old.z, old.parent, old.swap, old.rest, svg)


def _back(spec: Spec) -> dict[str, Part]:
    """The front rig mirrored, with no face: hair covers the head, and the jacket front is gone."""
    parts = build_parts(spec, mirror=True)
    layout = layout_for(spec)
    centre_x, centre_y = layout.head_centre
    radius_y = layout.chin_y - centre_y
    hair = spec.palette["hair"]
    for name in [name for name in parts if name.startswith(FACE_GROUPS) or name == "glasses"]:
        del parts[name]
    skin = spec.palette["skin"]
    head = [
        shapes.ellipse((centre_x - 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x + 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x, centre_y + 2), 62, radius_y + 4, hair),
        shapes.ellipse((centre_x, centre_y + radius_y - 10), 36, 14, spec.palette["skin_shade"]),
    ]
    _replace(parts, "head", "".join(head))
    torso = _torso(spec, layout)
    if spec.outfit == "jacket":  # no shirt at the back: one seam down the middle
        torso = torso.split("<path")[0] + "".join(
            f"<path{piece}" for piece in torso.split("<path")[1:3]
        )
        torso += shapes.polygon(
            [
                (CENTRE_X - 4, layout.shoulder_y),
                (CENTRE_X + 4, layout.shoulder_y),
                (CENTRE_X + 6, layout.hem_y),
                (CENTRE_X - 6, layout.hem_y),
            ],
            spec.palette["top_shade"],
        )
    _replace(parts, "torso", torso)
    return parts


def _three_quarter(spec: Spec) -> dict[str, Part]:
    """The front body with the head turned toward the right of the page: the face slides over
    and narrows, a nose appears, and the moustache and glasses follow the face."""
    parts = build_parts(spec)
    layout = layout_for(spec)
    centre_x, centre_y = layout.head_centre
    to_x = centre_x + 16

    def turned(svg: str) -> str:
        return shapes.moved(svg, centre_x, to_x, 0.86)

    nose = shapes.path(
        f"M{to_x - 4} {centre_y + 8} Q{to_x + 18} {centre_y + 30} {to_x + 2} {centre_y + 34} Z",
        spec.palette["skin_shade"],
    )
    moustache = ""
    if "moustache" in spec.features:
        base = _head(spec, layout, moustache=True)
        plain = _head(spec, layout, moustache=False)
        moustache = turned(base[len(plain) :])
    _replace(parts, "head", _head(spec, layout, moustache=False) + nose + moustache)
    for name in [name for name in parts if name.startswith(FACE_GROUPS)]:
        _replace(parts, name, turned(parts[name].svg))
    if "glasses" in parts:
        _replace(parts, "glasses", turned(parts["glasses"].svg))
    return parts


def _side(spec: Spec) -> dict[str, Part]:
    layout = layout_for(spec)
    palette, cx = spec.palette, CENTRE_X
    centre_y = layout.head_centre[1]
    head_x, radius_x, radius_y = cx + 6, 54.0, layout.chin_y - centre_y
    head_pivot, hip_pivot = (cx + 2, layout.chin_y + 20), (cx, layout.hip_y)
    parts: list[Part] = []

    def add(name, pivot, z, parent, svg, swap=None, rest=True):
        parts.append(Part(name, pivot, z, parent, swap, rest, svg))

    def eye_group(maker, state, to_x):
        return shapes.moved(maker(spec, layout, state, (1,)), cx + 24, to_x)

    hair = palette["hair"]
    if spec.hair_style == "curly":
        rng, curls = random.Random(spec.seed), []
        for index in range(13):
            angle = math.radians(150 + index * (200 / 12))
            curls.append(
                shapes.ellipse(
                    (
                        head_x + math.cos(angle) * (radius_x + 4) + rng.uniform(-3, 3),
                        centre_y - 8 + math.sin(angle) * (radius_y - 2) + rng.uniform(-3, 3),
                    ),
                    rng.uniform(19, 25),
                    rng.uniform(19, 25),
                    hair,
                )
            )
        add("hair_back", head_pivot, 5, "head", "".join(curls))
    top, hem = layout.shoulder_y, layout.hem_y
    torso = [
        shapes.path(
            shapes.capsule((cx + 4, layout.chin_y - 6), (cx + 2, top + 6), 22, 26),
            palette["skin_shade"],
        ),
        shapes.path(
            f"M{cx - 50} {top + 20} Q{cx - 54} {top} {cx - 30} {top - 2} L{cx + 30} {top - 2} "
            f"Q{cx + 60} {top} {cx + 62} {top + 30} L{cx + 54} {hem} L{cx - 52} {hem} Z",
            palette["top"],
        ),
    ]
    if spec.outfit == "jacket":
        torso.append(
            shapes.polygon(
                [(cx + 24, top - 2), (cx + 44, top - 2), (cx + 54, hem - 40), (cx + 38, hem - 40)],
                palette["shirt"],
            )
        )
    add("torso", hip_pivot, 20, None, "".join(torso))
    for side, depth, hip_x, tone in (("left", 8, cx - 4, FAR_SHADE), ("right", 12, cx + 4, 1.0)):
        shade = (lambda colour, tone=tone: shapes.darken(colour, tone)) if tone < 1 else str
        hip = (hip_x, layout.hip_y)
        knee, ankle = (hip_x, layout.knee_y), (hip_x, layout.ankle_y)
        add(
            f"leg_upper_{side}",
            hip,
            depth,
            "torso",
            shapes.path(shapes.capsule(hip, knee, 40, 30), shade(palette["bottom"])),
        )
        add(
            f"leg_lower_{side}",
            knee,
            depth + 1,
            f"leg_upper_{side}",
            shapes.path(shapes.capsule(knee, ankle, 30, 23), shade(palette["bottom"])),
        )
        shoe = shapes.capsule((hip_x - 12, FEET_Y - 17), (hip_x + 40, FEET_Y - 17), 17, 17)
        add(
            f"foot_{side}",
            ankle,
            depth + 2,
            f"leg_lower_{side}",
            shapes.path(shoe, shade(palette["shoes"])),
        )
        shoulder = (cx, top + 14)
        elbow = (cx, top + 14 + layout.upper_arm)
        wrist = (cx, elbow[1] + layout.forearm)
        arm_z = 15 if side == "left" else 30
        add(
            f"arm_{side}",
            shoulder,
            arm_z,
            "torso",
            shapes.path(shapes.capsule(shoulder, elbow, 31, 26), shade(palette["top"])),
        )
        add(
            f"forearm_{side}",
            elbow,
            arm_z + 2,
            f"arm_{side}",
            shapes.path(shapes.capsule(elbow, wrist, 26, 21), shade(palette["top"])),
        )
        for state in ("open", "fist", "point"):
            hand = _hand(spec, wrist, (0.0, 1.0), state)
            if tone < 1:
                hand = hand.replace(palette["skin"], shapes.darken(palette["skin"], tone))
            add(
                f"hand_{side}_{state}",
                wrist,
                arm_z + 1,
                f"forearm_{side}",
                hand,
                swap=f"hand_{side}",
                rest=state == "open",
            )
    skin = palette["skin"]
    nose_x = head_x + radius_x
    head = [
        shapes.ellipse((head_x - 10, centre_y + 12), 11, 18, palette["skin_shade"]),
        shapes.ellipse((head_x, centre_y), radius_x, radius_y, skin),
        shapes.path(
            f"M{nose_x - 6} {centre_y + 4} Q{nose_x + 22} {centre_y + 26} "
            f"{nose_x - 2} {centre_y + 32} Z",
            skin,
        ),
        shapes.path(
            f"M{head_x - radius_x - 4} {centre_y + 26} A{radius_x + 4} {radius_y + 6} 0 0 1 "
            f"{head_x + radius_x - 4} {centre_y - 24} Q{head_x + 8} {centre_y - 34} "
            f"{head_x - radius_x + 16} {centre_y + 4} Z",
            hair,
        ),
    ]
    if "moustache" in spec.features:
        head.append(
            shapes.path(
                f"M{nose_x - 8} {centre_y + 34} Q{nose_x + 12} {centre_y + 30} {nose_x + 6} "
                f"{centre_y + 42} Q{nose_x - 8} {centre_y + 42} {nose_x - 22} {centre_y + 40} Z",
                hair,
            )
        )
    add("head", head_pivot, 40, "torso", "".join(head))
    if "glasses" in spec.features:
        eye_x = head_x + 30
        bar = [
            (eye_x - 16, centre_y + 2),
            (head_x - 8, centre_y + 4),
            (head_x - 8, centre_y + 9),
            (eye_x - 16, centre_y + 7),
        ]
        add(
            "glasses",
            head_pivot,
            45,
            "head",
            _ring((eye_x, centre_y + 6), 17, 15, 3, palette["ink"])
            + shapes.polygon(bar, palette["ink"]),
        )
    for state in ("open", "closed", "narrow", "wide"):
        add(
            f"eyes_{state}",
            head_pivot,
            50,
            "head",
            eye_group(_eyes, state, head_x + 30),
            swap="eyes",
            rest=state == "open",
        )
    for state in ("neutral", "raised", "angry", "sad", "skew"):
        add(
            f"brows_{state}",
            head_pivot,
            50,
            "head",
            eye_group(_brows, state, head_x + 30),
            swap="brows",
            rest=state == "neutral",
        )
    for state in ("closed", "open", "wide", "smile", "frown", "sneer", "side"):
        mouth = shapes.moved(_mouth(layout, state), cx, nose_x - 12, 0.55)
        add(f"mouth_{state}", head_pivot, 50, "head", mouth, swap="mouth", rest=state == "closed")
    return {part.name: part for part in parts}
