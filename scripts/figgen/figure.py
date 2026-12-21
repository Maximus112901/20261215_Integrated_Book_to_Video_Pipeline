"""Compose one figure, as one SVG group, from a spec, a pose and an expression."""

import math
import random

from . import shapes
from .skeleton import CANVAS_H, CANVAS_W, CENTRE_X, FEET_Y, Layout, layout_for, solve
from .spec import Spec

# Each expression names an eye, a brow and a mouth drawing, with the names that
# assets/rigs/expressions.toml uses.
EXPRESSIONS = {
    "neutral": ("open", "flat", "closed"),
    "happy": ("open", "raised", "smile"),
    "surprised": ("wide", "raised", "open"),
    "sad": ("open", "sad", "frown"),
    "angry": ("narrow", "angry", "frown"),
}


def _face(spec: Spec, layout: Layout, expression: str) -> list[str]:
    eyes, brows, mouth = EXPRESSIONS[expression]
    ink = spec.palette["ink"]
    centre_x, centre_y = layout.head_centre
    parts = []
    for sign in (-1, 1):
        eye_x = centre_x + sign * 24
        eye_y = centre_y + 6
        if eyes == "wide":
            parts.append(shapes.ellipse((eye_x, eye_y), 10, 12, "#ffffff"))
            parts.append(shapes.ellipse((eye_x, eye_y), 5.5, 6.5, ink))
        elif eyes == "narrow":
            parts.append(shapes.ellipse((eye_x, eye_y + 2), 9, 3, ink))
        else:
            parts.append(shapes.ellipse((eye_x, eye_y), 6.5, 8.5, ink))
        lift = {"flat": 0, "raised": -7, "sad": -2, "angry": 2}[brows]
        tilt = {"flat": 0, "raised": 0, "sad": -7, "angry": 8}[brows] * -sign
        brow_y = centre_y - 20 + lift
        parts.append(
            shapes.path(
                f"M{shapes.number(eye_x - 13)} {shapes.number(brow_y - tilt)} "
                f"L{shapes.number(eye_x + 13)} {shapes.number(brow_y + tilt)} "
                f"L{shapes.number(eye_x + 13)} {shapes.number(brow_y + tilt + 5)} "
                f"L{shapes.number(eye_x - 13)} {shapes.number(brow_y - tilt + 5)} Z",
                spec.palette["hair"] if spec.hair_style == "short" else ink,
            )
        )
    mouth_y = centre_y + 46
    mouth_data = {
        "closed": f"M{centre_x - 14} {mouth_y} L{centre_x + 14} {mouth_y} L{centre_x + 14} "
        f"{mouth_y + 4} L{centre_x - 14} {mouth_y + 4} Z",
        "smile": f"M{centre_x - 20} {mouth_y - 2} Q{centre_x} {mouth_y + 26} {centre_x + 20} "
        f"{mouth_y - 2} Q{centre_x} {mouth_y + 8} {centre_x - 20} {mouth_y - 2} Z",
        "frown": f"M{centre_x - 16} {mouth_y + 8} Q{centre_x} {mouth_y - 8} {centre_x + 16} "
        f"{mouth_y + 8} L{centre_x + 16} {mouth_y + 12} Q{centre_x} {mouth_y - 2} "
        f"{centre_x - 16} {mouth_y + 12} Z",
        "open": f"M{centre_x - 8} {mouth_y} A8 11 0 1 0 {centre_x + 8} {mouth_y} "
        f"A8 11 0 1 0 {centre_x - 8} {mouth_y} Z",
    }[mouth]
    parts.append(shapes.path(mouth_data, "#7a1020" if mouth in {"open", "smile"} else "#c97b61"))
    if "moustache" in spec.features:
        parts.append(
            shapes.path(
                f"M{centre_x} {centre_y + 34} Q{centre_x - 30} {centre_y + 24} {centre_x - 40} "
                f"{centre_y + 42} Q{centre_x - 18} {centre_y + 36} {centre_x} {centre_y + 40} "
                f"Q{centre_x + 18} {centre_y + 36} {centre_x + 40} {centre_y + 42} "
                f"Q{centre_x + 30} {centre_y + 24} {centre_x} {centre_y + 34} Z",
                spec.palette["hair"],
            )
        )
    if "glasses" in spec.features:
        for sign in (-1, 1):
            parts.append(
                f'<ellipse cx="{shapes.number(centre_x + sign * 24)}" '
                f'cy="{shapes.number(centre_y + 6)}" '
                f'rx="17" ry="15" fill="none" stroke="{ink}" stroke-width="3"/>'
            )
    return parts


def _hair(spec: Spec, layout: Layout) -> tuple[list[str], list[str]]:
    """(behind the head, over the head)."""
    centre_x, centre_y = layout.head_centre
    radius_x, radius_y = 58.0, layout.chin_y - centre_y
    colour = spec.palette["hair"]
    if spec.hair_style == "short":
        cap = (
            f"M{centre_x - radius_x - 5} {centre_y - 4} "
            f"A{radius_x + 5} {radius_y + 7} 0 0 1 {centre_x + radius_x + 5} {centre_y - 4} "
            f"Q{centre_x + radius_x - 4} {centre_y - 34} {centre_x} {centre_y - 36} "
            f"Q{centre_x - radius_x + 4} {centre_y - 34} {centre_x - radius_x - 5} {centre_y - 4} Z"
        )
        return [], [shapes.path(cap, colour)]
    rng = random.Random(spec.seed)
    curls = []
    for index in range(15):
        angle = math.radians(200 + index * (140 / 14))
        curls.append(
            shapes.ellipse(
                (
                    centre_x + math.cos(angle) * (radius_x + 6) + rng.uniform(-3, 3),
                    centre_y - 10 + math.sin(angle) * (radius_y - 2) + rng.uniform(-3, 3),
                ),
                rng.uniform(19, 25),
                rng.uniform(19, 25),
                colour,
            )
        )
    crown = shapes.path(
        f"M{centre_x - radius_x} {centre_y - 14} A{radius_x} {radius_y - 8} 0 0 1 "
        f"{centre_x + radius_x} {centre_y - 14} Q{centre_x} {centre_y - 40} {centre_x - radius_x} "
        f"{centre_y - 14} Z",
        colour,
    )
    return curls, [crown]


def _legs(spec: Spec, layout: Layout) -> list[str]:
    palette, parts = spec.palette, []
    for sign in (-1, 1):
        hip = (CENTRE_X + sign * layout.hip_half * 0.5, layout.hip_y)
        knee = (hip[0] + sign * 3, layout.knee_y)
        ankle = (knee[0] + sign * 2, layout.ankle_y)
        parts.append(shapes.path(shapes.capsule(hip, knee, 40, 30), palette["bottom"]))
        parts.append(shapes.path(shapes.capsule(knee, ankle, 30, 23), palette["bottom"]))
        heel = (ankle[0] - sign * 4, FEET_Y - 17)
        toe = (ankle[0] + sign * 30, FEET_Y - 17)
        parts.append(shapes.path(shapes.capsule(heel, toe, 17, 17), palette["shoes"]))
    return parts


def _torso(spec: Spec, layout: Layout) -> list[str]:
    palette = spec.palette
    top, hem = layout.shoulder_y, layout.hem_y
    half, hem_half = layout.shoulder_half, layout.hip_half / 2 + 56
    outline = (
        f"M{CENTRE_X - half} {top + 22} Q{CENTRE_X - half} {top} {CENTRE_X - half + 30} {top - 2} "
        f"L{CENTRE_X + half - 30} {top - 2} Q{CENTRE_X + half} {top} {CENTRE_X + half} {top + 22} "
        f"L{CENTRE_X + hem_half} {hem} L{CENTRE_X - hem_half} {hem} Z"
    )
    parts = [shapes.path(outline, palette["top"])]
    if spec.outfit == "jacket":
        parts.append(
            shapes.polygon(
                [
                    (CENTRE_X - 30, top - 2),
                    (CENTRE_X + 30, top - 2),
                    (CENTRE_X + 22, hem - 40),
                    (CENTRE_X - 22, hem - 40),
                ],
                palette["shirt"],
            )
        )
        parts.append(
            shapes.polygon(
                [
                    (CENTRE_X - 30, top - 2),
                    (CENTRE_X - 4, top + 70),
                    (CENTRE_X - 22, hem - 40),
                    (CENTRE_X - hem_half + 20, hem),
                ],
                palette["top_shade"],
            )
        )
        parts.append(
            shapes.polygon(
                [
                    (CENTRE_X + 30, top - 2),
                    (CENTRE_X + 4, top + 70),
                    (CENTRE_X + 22, hem - 40),
                    (CENTRE_X + hem_half - 20, hem),
                ],
                palette["top_shade"],
            )
        )
    else:
        parts.append(shapes.ellipse((CENTRE_X, top + 2), 36, 12, palette["top_shade"]))
    return parts


def _arms(spec: Spec, turns: dict[str, float], layout: Layout) -> list[str]:
    joints = solve(layout, turns)
    palette, parts = spec.palette, []
    for side in ("right", "left"):
        parts.append(
            shapes.path(
                shapes.capsule(joints.shoulder[side], joints.elbow[side], 31, 26), palette["top"]
            )
        )
        parts.append(
            shapes.path(
                shapes.capsule(joints.elbow[side], joints.wrist[side], 26, 21), palette["top"]
            )
        )
        parts.append(shapes.ellipse(joints.hand[side], 22, 26, palette["skin"]))
    return parts


def figure_group(spec: Spec, turns: dict[str, float], expression: str = "neutral") -> str:
    """One figure as an SVG group in the 1024 x 1536 rig canvas."""
    if expression not in EXPRESSIONS:
        raise KeyError(f"unknown expression {expression!r}; known: {sorted(EXPRESSIONS)}")
    layout = layout_for(spec)
    joints = solve(layout, turns)
    centre_x, centre_y = layout.head_centre
    behind, over = _hair(spec, layout)
    skin = spec.palette["skin"]
    head = [
        shapes.ellipse((centre_x - 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x + 58, centre_y + 12), 13, 20, skin),
        shapes.ellipse((centre_x, centre_y), 58, layout.chin_y - centre_y, skin),
        *over,
        *_face(spec, layout, expression),
    ]
    pivot = joints.head_pivot
    head_group = (
        f'<g transform="rotate({shapes.number(joints.head_turn)} '
        f'{shapes.number(pivot[0])} {shapes.number(pivot[1])})">{"".join([*behind, *head])}</g>'
    )
    neck = shapes.path(
        shapes.capsule((CENTRE_X, layout.chin_y - 6), (CENTRE_X, layout.shoulder_y + 6), 26, 30),
        spec.palette["skin_shade"],
    )
    body = [
        *_legs(spec, layout),
        *_torso(spec, layout),
        neck,
        *_arms(spec, turns, layout),
        head_group,
    ]
    return f'<g id="{spec.id}">{"".join(body)}</g>'


def figure_svg(spec: Spec, turns: dict[str, float], expression: str = "neutral") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
        f"{figure_group(spec, turns, expression)}</svg>"
    )
