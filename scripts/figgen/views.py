"""The other views of a figure: side, back and three-quarter (ADR 0013, Phase 2).

Every view uses the front rig's part names and swap groups, so a pose names the same parts. A view
draws them differently: the side view has a near and a far limb and a profile head, the back view
has hair where the face was, and the three-quarter view turns only the head. Limbs are 2D: a side
view faces right, so a positive turn swings a limb backward and a negative one forward.
"""

import math
from dataclasses import replace

from . import hair as hairs
from . import outfit, shapes
from .figure import (
    Part,
    _brows,
    _eyes,
    _hand,
    _head,
    _mouth,
    _ring,
    build_parts,
)
from .props import held_prop, placed
from .skeleton import CENTRE_X, FEET_Y, Layout, layout_for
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
    _scale_head(parts, layout_for(spec))
    for name, part in parts.items():  # a pivot survives a round trip through rig.toml
        parts[name] = replace(part, pivot=(round(part.pivot[0], 1), round(part.pivot[1], 1)))
    for item in held:
        _hold(parts, item)
    return parts


HEAD_FAMILY = ("head", "hair_back", "glasses", "eyes_", "brows_", "mouth_")


def _scale_head(parts: dict[str, Part], layout: Layout) -> None:
    """The head, hair and face are drawn at a nominal size; scale them about the neck pivot."""
    if abs(layout.head_scale - 1.0) < 1e-9:
        return
    neck_x, neck_y = parts["head"].pivot
    wrap = (
        f'<g transform="translate({shapes.number(neck_x)} {shapes.number(neck_y)}) '
        f"scale({layout.head_scale:.4f}) "
        f'translate({shapes.number(-neck_x)} {shapes.number(-neck_y)})">'
    )
    for name, part in parts.items():
        if name.startswith(HEAD_FAMILY):
            parts[name] = replace(part, svg=f"{wrap}{part.svg}</g>")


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
    """The front rig mirrored, with no face: hair covers the head, and the front is gone."""
    parts = build_parts(spec, mirror=True)
    layout = layout_for(spec)
    centre_x, centre_y = layout.head_centre
    radius_y = layout.chin_y - centre_y
    for name in [name for name in parts if name.startswith(FACE_GROUPS) or name == "glasses"]:
        del parts[name]
    skin = spec.palette["skin"]
    head = [
        shapes.ellipse((centre_x - 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x + 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x, centre_y + radius_y - 10), 36, 14, spec.palette["skin_shade"]),
        hairs.cover_back(spec, layout),
    ]
    _replace(parts, "head", "".join(head))
    _replace(parts, "torso", outfit.torso_back(spec, layout))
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
    head_pivot, hip_pivot = (cx + 2, layout.neck_y), (cx, layout.hip_y)
    parts: list[Part] = []

    def add(name, pivot, z, parent, svg, swap=None, rest=True):
        parts.append(Part(name, pivot, z, parent, swap, rest, svg))

    def eye_group(maker, state, to_x):
        return shapes.moved(maker(spec, layout, state, (1,)), cx + 24, to_x)

    behind = hairs.behind_side(spec, layout, head_x)
    if behind:
        add("hair_back", head_pivot, 5, "head", behind)
    top = layout.shoulder_y
    add("torso", hip_pivot, 20, None, outfit.torso_side(spec, layout))
    if outfit.has_skirt(spec):
        add("skirt", hip_pivot, 21, "torso", outfit.skirt_side(spec, layout))
    if "bag" in spec.features:
        add("bag", hip_pivot, 28, "torso", outfit.bag(spec, layout, "side"))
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
                hand = hand.replace(spec.hand_colour, shapes.darken(spec.hand_colour, tone))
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
        hairs.cap_side(spec, layout, head_x),
    ]
    if "moustache" in spec.features:
        head.append(
            shapes.path(
                f"M{nose_x - 8} {centre_y + 34} Q{nose_x + 12} {centre_y + 30} {nose_x + 6} "
                f"{centre_y + 42} Q{nose_x - 8} {centre_y + 42} {nose_x - 22} {centre_y + 40} Z",
                palette["hair"],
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
            _ring((eye_x, centre_y + 6), 17, 15, 3, spec.frames_colour)
            + shapes.polygon(bar, spec.frames_colour),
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
