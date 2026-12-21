"""Build a figure as rig parts, then compose any pose and expression from them.

Each part is drawn once, in the A-pose, on the 1024 x 1536 rig canvas. A pose turns parts about
their pivots and a child follows its parent, exactly as assets/rigs and toon2d do it. The preview
and the exported rig folder come from these same parts (ADR 0013).
"""

import math
import random
from dataclasses import dataclass

from . import shapes
from .skeleton import CANVAS_H, CANVAS_W, CENTRE_X, FEET_Y, Layout, Point, layout_for, solve
from .spec import Spec
from .vocab import load_expressions

BROWS = {  # (lift, tilt) for the page-left and the page-right brow
    "neutral": ((0, 0), (0, 0)),
    "raised": ((-7, 0), (-7, 0)),
    "sad": ((-2, -7), (-2, -7)),
    "angry": ((2, 8), (2, 8)),
    "skew": ((-8, 0), (3, 6)),
}
DARK_RED, LIP = "#7a1020", "#c97b61"
THIGH_RADIUS = 40  # where a seat or a desk meets the thigh
HAND_STATES = ("open", "fist", "point")


@dataclass(frozen=True)
class Part:
    name: str
    pivot: Point
    z: int
    parent: str | None
    swap: str | None
    rest: bool
    svg: str
    level: bool = False  # a held lantern or mug: counter-turned so it hangs upright


def _ring(centre: Point, radius_x: float, radius_y: float, width: float, fill: str) -> str:
    """An outline drawn as a filled ring, so no part needs a stroke."""

    def loop(rx: float, ry: float) -> str:
        x, y = centre
        return (
            f"M{shapes.number(x - rx)} {shapes.number(y)} A{shapes.number(rx)} {shapes.number(ry)} "
            f"0 1 0 {shapes.number(x + rx)} {shapes.number(y)} A{shapes.number(rx)} "
            f"{shapes.number(ry)} 0 1 0 {shapes.number(x - rx)} {shapes.number(y)} Z"
        )

    data = loop(radius_x, radius_y) + " " + loop(radius_x - width, radius_y - width)
    return f'<path d="{data}" fill="{fill}" fill-rule="evenodd"/>'


def _eyes(spec: Spec, layout: Layout, state: str, signs: tuple[int, ...] = (-1, 1)) -> str:
    ink = spec.palette["ink"]
    centre_x, centre_y = layout.head_centre
    out = []
    for sign in signs:
        eye = (centre_x + sign * 24, centre_y + 6)
        if state == "wide":
            out += [shapes.ellipse(eye, 10, 12, "#ffffff"), shapes.ellipse(eye, 5.5, 6.5, ink)]
        elif state == "narrow":
            out.append(shapes.ellipse((eye[0], eye[1] + 2), 9, 3, ink))
        elif state == "closed":
            x, y = eye
            out.append(
                shapes.path(
                    f"M{x - 9} {y + 1} Q{x} {y + 8} {x + 9} {y + 1} Q{x} {y + 4} {x - 9} {y + 1} Z",
                    ink,
                )
            )
        else:
            out.append(shapes.ellipse(eye, 6.5, 8.5, ink))
    return "".join(out)


def _brows(spec: Spec, layout: Layout, state: str, signs: tuple[int, ...] = (-1, 1)) -> str:
    centre_x, centre_y = layout.head_centre
    colour = spec.palette["hair"] if spec.hair_style == "short" else spec.palette["ink"]
    out = []
    for sign, (lift, tilt_value) in zip((-1, 1), BROWS[state], strict=True):
        if sign not in signs:
            continue
        eye_x, brow_y, tilt = centre_x + sign * 24, centre_y - 20 + lift, tilt_value * -sign
        n = shapes.number
        out.append(
            shapes.path(
                f"M{n(eye_x - 13)} {n(brow_y - tilt)} L{n(eye_x + 13)} {n(brow_y + tilt)} "
                f"L{n(eye_x + 13)} {n(brow_y + tilt + 5)} "
                f"L{n(eye_x - 13)} {n(brow_y - tilt + 5)} Z",
                colour,
            )
        )
    return "".join(out)


def _mouth(layout: Layout, state: str) -> str:
    x, centre_y = layout.head_centre
    y = centre_y + 46
    data = {
        "closed": f"M{x - 14} {y} L{x + 14} {y} L{x + 14} {y + 4} L{x - 14} {y + 4} Z",
        "smile": f"M{x - 20} {y - 2} Q{x} {y + 26} {x + 20} {y - 2} "
        f"Q{x} {y + 8} {x - 20} {y - 2} Z",
        "frown": f"M{x - 16} {y + 8} Q{x} {y - 8} {x + 16} {y + 8} L{x + 16} {y + 12} "
        f"Q{x} {y - 2} {x - 16} {y + 12} Z",
        "open": f"M{x - 8} {y} A8 11 0 1 0 {x + 8} {y} A8 11 0 1 0 {x - 8} {y} Z",
        "wide": f"M{x - 12} {y - 2} A12 16 0 1 0 {x + 12} {y - 2} A12 16 0 1 0 {x - 12} {y - 2} Z",
        "sneer": f"M{x - 18} {y + 4} Q{x - 2} {y + 8} {x + 18} {y - 6} L{x + 18} {y - 1} "
        f"Q{x - 2} {y + 14} {x - 18} {y + 9} Z",
        "side": f"M{x - 14} {y + 3} L{x + 14} {y - 3} L{x + 14} {y + 1} L{x - 14} {y + 7} Z",
    }[state]
    return shapes.path(data, DARK_RED if state in {"open", "wide", "smile"} else LIP)


def _head(spec: Spec, layout: Layout, moustache: bool = True) -> str:
    centre_x, centre_y = layout.head_centre
    radius_x, radius_y = 58.0, layout.chin_y - centre_y
    skin, hair = spec.palette["skin"], spec.palette["hair"]
    out = [
        shapes.ellipse((centre_x - 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x + 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x, centre_y), radius_x, radius_y, skin),
    ]
    if spec.hair_style == "short":
        out.append(
            shapes.path(
                f"M{centre_x - radius_x - 5} {centre_y - 4} "
                f"A{radius_x + 5} {radius_y + 7} 0 0 1 {centre_x + radius_x + 5} {centre_y - 4} "
                f"Q{centre_x + radius_x - 4} {centre_y - 34} {centre_x} {centre_y - 36} "
                f"Q{centre_x - radius_x + 4} {centre_y - 34} {centre_x - radius_x - 5} "
                f"{centre_y - 4} Z",
                hair,
            )
        )
    else:
        out.append(
            shapes.path(
                f"M{centre_x - radius_x} {centre_y - 14} A{radius_x} {radius_y - 8} 0 0 1 "
                f"{centre_x + radius_x} {centre_y - 14} Q{centre_x} {centre_y - 40} "
                f"{centre_x - radius_x} {centre_y - 14} Z",
                hair,
            )
        )
    if moustache and "moustache" in spec.features:
        x, y = centre_x, centre_y
        out.append(
            shapes.path(
                f"M{x} {y + 34} Q{x - 30} {y + 24} {x - 40} {y + 42} "
                f"Q{x - 18} {y + 36} {x} {y + 40} "
                f"Q{x + 18} {y + 36} {x + 40} {y + 42} Q{x + 30} {y + 24} {x} {y + 34} Z",
                hair,
            )
        )
    return "".join(out)


def _curls(spec: Spec, layout: Layout) -> str:
    centre_x, centre_y = layout.head_centre
    radius_x, radius_y = 58.0, layout.chin_y - centre_y
    rng = random.Random(spec.seed)
    out = []
    for index in range(15):
        angle = math.radians(200 + index * (140 / 14))
        out.append(
            shapes.ellipse(
                (
                    centre_x + math.cos(angle) * (radius_x + 6) + rng.uniform(-3, 3),
                    centre_y - 10 + math.sin(angle) * (radius_y - 2) + rng.uniform(-3, 3),
                ),
                rng.uniform(19, 25),
                rng.uniform(19, 25),
                spec.palette["hair"],
            )
        )
    return "".join(out)


def _torso(spec: Spec, layout: Layout) -> str:
    palette, top, hem = spec.palette, layout.shoulder_y, layout.hem_y
    half, hem_half = layout.shoulder_half, layout.hip_half / 2 + 56
    cx = CENTRE_X
    out = [
        shapes.path(
            shapes.capsule((cx, layout.chin_y - 6), (cx, top + 6), 26, 30), palette["skin_shade"]
        ),
        shapes.path(
            f"M{cx - half} {top + 22} Q{cx - half} {top} {cx - half + 30} {top - 2} "
            f"L{cx + half - 30} {top - 2} Q{cx + half} {top} {cx + half} {top + 22} "
            f"L{cx + hem_half} {hem} L{cx - hem_half} {hem} Z",
            palette["top"],
        ),
    ]
    if spec.outfit == "jacket":
        out.append(
            shapes.polygon(
                [(cx - 30, top - 2), (cx + 30, top - 2), (cx + 22, hem - 40), (cx - 22, hem - 40)],
                palette["shirt"],
            )
        )
        for sign in (-1, 1):
            out.append(
                shapes.polygon(
                    [
                        (cx + sign * 30, top - 2),
                        (cx + sign * 4, top + 70),
                        (cx + sign * 22, hem - 40),
                        (cx + sign * (hem_half - 20), hem),
                    ],
                    palette["top_shade"],
                )
            )
    else:
        out.append(shapes.ellipse((cx, top + 2), 36, 12, palette["top_shade"]))
    return "".join(out)


def _hand(spec: Spec, wrist: Point, forward: Point, state: str) -> str:
    skin = spec.palette["skin"]

    def along(distance: float) -> Point:
        return (wrist[0] + forward[0] * distance, wrist[1] + forward[1] * distance)

    if state == "fist":
        thumb = (forward[1], -forward[0])
        knuckle = (along(26)[0] + thumb[0] * 14, along(26)[1] + thumb[1] * 14)
        return shapes.path(shapes.capsule(along(10), along(30), 22, 22), skin) + shapes.ellipse(
            knuckle, 8, 8, skin
        )
    if state == "point":
        return shapes.path(shapes.capsule(along(6), along(26), 20, 18), skin) + shapes.path(
            shapes.capsule(along(20), along(70), 8, 6), skin
        )
    return shapes.path(shapes.capsule(along(6), along(38), 21, 18), skin)


def build_parts(spec: Spec, mirror: bool = False) -> dict[str, Part]:
    """Every part of the rig, at rest. Names follow assets/rigs so poses and faces apply as is."""
    layout = layout_for(spec)
    joints = solve(layout, {}, mirror)
    palette, parts = spec.palette, []
    head_pivot = joints.head_pivot
    hip_pivot = (CENTRE_X, layout.hip_y)

    def add(name, pivot, z, parent, svg, swap=None, rest=True):
        parts.append(Part(name, pivot, z, parent, swap, rest, svg))

    if spec.hair_style == "curly":
        add("hair_back", head_pivot, 5, "head", _curls(spec, layout))
    add("torso", hip_pivot, 20, None, _torso(spec, layout))
    for side, sign in (("right", 1 if mirror else -1), ("left", -1 if mirror else 1)):
        hip = (CENTRE_X + sign * layout.hip_half * 0.5, layout.hip_y)
        knee = (hip[0] + sign * 3, layout.knee_y)
        ankle = (knee[0] + sign * 2, layout.ankle_y)
        add(
            f"leg_upper_{side}",
            hip,
            10,
            "torso",
            shapes.path(shapes.capsule(hip, knee, THIGH_RADIUS, 30), palette["bottom"]),
        )
        add(
            f"leg_lower_{side}",
            knee,
            11,
            f"leg_upper_{side}",
            shapes.path(shapes.capsule(knee, ankle, 30, 23), palette["bottom"]),
        )
        heel, toe = (ankle[0] - sign * 4, FEET_Y - 17), (ankle[0] + sign * 30, FEET_Y - 17)
        add(
            f"foot_{side}",
            ankle,
            12,
            f"leg_lower_{side}",
            shapes.path(shapes.capsule(heel, toe, 17, 17), palette["shoes"]),
        )
    for side in ("right", "left"):
        shoulder, elbow, wrist = joints.shoulder[side], joints.elbow[side], joints.wrist[side]
        length = math.dist(elbow, wrist)
        forward = ((wrist[0] - elbow[0]) / length, (wrist[1] - elbow[1]) / length)
        add(
            f"arm_{side}",
            shoulder,
            30,
            "torso",
            shapes.path(shapes.capsule(shoulder, elbow, 31, 26), palette["top"]),
        )
        add(
            f"forearm_{side}",
            elbow,
            32,
            f"arm_{side}",
            shapes.path(shapes.capsule(elbow, wrist, 26, 21), palette["top"]),
        )
        for state in HAND_STATES:
            add(
                f"hand_{side}_{state}",
                wrist,
                31,
                f"forearm_{side}",
                _hand(spec, wrist, forward, state),
                swap=f"hand_{side}",
                rest=state == "open",
            )
    add("head", head_pivot, 40, "torso", _head(spec, layout))
    if "glasses" in spec.features:
        centre_x, centre_y = layout.head_centre
        rings = "".join(
            _ring((centre_x + sign * 24, centre_y + 6), 17, 15, 3, palette["ink"])
            for sign in (-1, 1)
        )
        add("glasses", head_pivot, 45, "head", rings)
    for state in ("open", "closed", "narrow", "wide"):
        add(
            f"eyes_{state}",
            head_pivot,
            50,
            "head",
            _eyes(spec, layout, state),
            swap="eyes",
            rest=state == "open",
        )
    for state in BROWS:
        add(
            f"brows_{state}",
            head_pivot,
            50,
            "head",
            _brows(spec, layout, state),
            swap="brows",
            rest=state == "neutral",
        )
    for state in ("closed", "open", "wide", "smile", "frown", "sneer", "side"):
        add(
            f"mouth_{state}",
            head_pivot,
            50,
            "head",
            _mouth(layout, state),
            swap="mouth",
            rest=state == "closed",
        )
    return {part.name: part for part in parts}


def _turn_chain(parts: dict[str, Part], name: str, turns: dict[str, float]) -> str:
    """The transform of a part: its ancestors' turns first (outermost), then its own. A `level`
    part adds a last, innermost counter-turn about its pivot, so it stays upright."""
    chain, node, ancestors_total = [], name, 0.0
    while node:
        angle = turns.get(node, 0.0)
        if angle:
            x, y, degrees = (shapes.number(value) for value in (*parts[node].pivot, angle))
            chain.append(f"rotate({degrees} {x} {y})")
        if node != name:
            ancestors_total += angle
        node = parts[node].parent
    chain.reverse()
    if parts[name].level and ancestors_total:
        x, y, degrees = (shapes.number(value) for value in (*parts[name].pivot, -ancestors_total))
        chain.append(f"rotate({degrees} {x} {y})")
    return " ".join(chain)


def build_pose_turns(parts: dict[str, Part], pose: dict) -> dict[str, float]:
    """A pose's turns with `flat_feet` applied: each foot undoes its leg's turns, then adds the
    pose's own foot turn, so a sole stays level."""
    turns = dict(pose.get("turns", {}))
    if pose.get("flat_feet"):
        for side in ("right", "left"):
            level = -(turns.get(f"leg_upper_{side}", 0.0) + turns.get(f"leg_lower_{side}", 0.0))
            turns[f"foot_{side}"] = level + turns.get(f"foot_{side}", 0.0)
    return turns


def compose(
    parts: dict[str, Part],
    pose: dict | None = None,
    expression: str = "neutral",
    figure_id: str = "figure",
) -> str:
    """One figure as an SVG group, from parts. `pose` is an entry of vocab.load_poses()."""
    pose = pose or {}
    faces = load_expressions()
    if expression not in faces:
        raise KeyError(f"unknown expression {expression!r}; known: {sorted(faces)}")
    chosen = {
        **faces[expression],  # the file names whole parts: eyes = "eyes_open"
        "hand_left": pose.get("hand_left", "hand_left_open"),
        "hand_right": pose.get("hand_right", "hand_right_open"),
    }
    front = set(pose.get("front", []))
    unknown = (set(pose.get("turns", {})) | front) - set(parts)
    if unknown:
        raise KeyError(f"the pose names parts the rig does not have: {sorted(unknown)}")
    turns = build_pose_turns(parts, pose)

    def lifted(name: str) -> bool:
        while name:
            if name in front:
                return True
            name = parts[name].parent
        return False

    visible = [
        (part.z + (1000 if lifted(part.name) else 0), part.name)
        for part in parts.values()
        if (chosen.get(part.swap) == part.name if part.swap else part.rest)
    ]
    body = []
    for _, name in sorted(visible):
        transform = _turn_chain(parts, name, turns)
        body.append(
            f'<g transform="{transform}">{parts[name].svg}</g>' if transform else parts[name].svg
        )
    return _placed(parts, pose, figure_id, "".join(body))


def _placed(parts: dict[str, Part], pose: dict, figure_id: str, body: str) -> str:
    """Move the whole figure for a pose: sit lower, shift, face left."""
    drop = pose.get("drop_thighs", 0.0)
    if drop:  # sitting: the hips fall one thigh so the shins still reach the floor
        thigh = math.dist(parts["leg_upper_right"].pivot, parts["leg_lower_right"].pivot)
        drop *= thigh
    shift_x, shift_y = pose.get("shift", (0.0, 0.0))
    moves = []
    if pose.get("facing") == "left":
        moves.append(f"translate({CANVAS_W} 0) scale(-1 1)")
    if shift_x or shift_y + drop:
        moves.append(f"translate({shapes.number(shift_x)} {shapes.number(shift_y + drop)})")
    transform = f' transform="{" ".join(moves)}"' if moves else ""
    return f'<g id="{figure_id}"{transform}>{body}</g>'


def wrap_svg(inner: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS_W} {CANVAS_H}">{inner}</svg>'
    )


def figure_group(
    spec: Spec,
    pose: dict | None = None,
    expression: str = "neutral",
    view: str = "front",
    held: tuple[str, ...] = (),
) -> str:
    from .views import build_view_parts  # views imports this module, so import it late

    return compose(build_view_parts(spec, view, held), pose, expression, spec.id)


def figure_svg(
    spec: Spec,
    pose: dict | None = None,
    expression: str = "neutral",
    view: str = "front",
    held: tuple[str, ...] = (),
) -> str:
    return wrap_svg(figure_group(spec, pose, expression, view, held))


def world_pivot(parts: dict[str, Part], turns: dict[str, float], name: str) -> tuple[float, float]:
    """Where a part's pivot lands after a pose's turns: each ancestor moves it, nearest first.
    Scenes use it to put a chair under the hips and a desk under the hands."""
    x, y = parts[name].pivot
    node = parts[name].parent
    while node:
        angle = math.radians(turns.get(node, 0.0))
        pivot_x, pivot_y = parts[node].pivot
        dx, dy = x - pivot_x, y - pivot_y
        x = pivot_x + dx * math.cos(angle) - dy * math.sin(angle)
        y = pivot_y + dx * math.sin(angle) + dy * math.cos(angle)
        node = parts[node].parent
    return x, y
