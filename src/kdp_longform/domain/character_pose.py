"""Pose maths for a rigged character (ADR 0011). Pure functions: no files, no clock.

A part turns around its own pivot and then follows its parent. The result is one 2D matrix per part,
so the page that draws the frame only plays numbers and repeats no maths (ADR 0007 rule 7).
"""

import math
from dataclasses import dataclass

from kdp_longform.domain.character import Character, CharacterPart

# SVG matrix(a b c d e f): x' = a*x + c*y + e and y' = b*x + d*y + f.
Matrix = tuple[float, float, float, float, float, float]

IDENTITY: Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


@dataclass(frozen=True)
class PartPose:
    """How far one part moves from its rest position. Angles are degrees, clockwise on screen."""

    angle: float = 0.0
    dx: float = 0.0
    dy: float = 0.0


def multiply(outer: Matrix, inner: Matrix) -> Matrix:
    """Matrix that applies `inner` first and then `outer`."""
    outer_a, outer_b, outer_c, outer_d, outer_e, outer_f = outer
    inner_a, inner_b, inner_c, inner_d, inner_e, inner_f = inner
    return (
        outer_a * inner_a + outer_c * inner_b,
        outer_b * inner_a + outer_d * inner_b,
        outer_a * inner_c + outer_c * inner_d,
        outer_b * inner_c + outer_d * inner_d,
        outer_a * inner_e + outer_c * inner_f + outer_e,
        outer_b * inner_e + outer_d * inner_f + outer_f,
    )


def local_matrix(pose: PartPose, pivot: tuple[float, float]) -> Matrix:
    """Turn around the pivot, then move by (dx, dy)."""
    radians = math.radians(pose.angle)
    cosine, sine = math.cos(radians), math.sin(radians)
    pivot_x, pivot_y = pivot
    return (
        cosine,
        sine,
        -sine,
        cosine,
        pivot_x - cosine * pivot_x + sine * pivot_y + pose.dx,
        pivot_y - sine * pivot_x - cosine * pivot_y + pose.dy,
    )


def part_transforms(character: Character, poses: dict[str, PartPose]) -> dict[str, Matrix]:
    """One matrix per part of the character, parents applied first.

    A name in `poses` that no part has is an error, because a typo would otherwise leave a part
    still without a sign.
    """
    by_name = {part.name: part for part in character.parts}
    unknown = sorted(set(poses) - set(by_name))
    if unknown:
        raise ValueError(f"pose names no part of {character.character_id}: {', '.join(unknown)}")
    cache: dict[str, Matrix] = {}

    def total(part: CharacterPart) -> Matrix:
        if part.name in cache:
            return cache[part.name]
        own = local_matrix(poses.get(part.name, PartPose()), part.pivot)
        result = own if part.parent is None else multiply(total(by_name[part.parent]), own)
        cache[part.name] = result
        return result

    return {part.name: total(part) for part in character.parts}


def chosen_swaps(character: Character, picks: dict[str, str]) -> set[str]:
    """Names of the parts to draw: every part with no swap group, and one part per group.

    `picks` maps a group such as "eyes" to a part name. A group with no pick shows its rest part.
    """
    groups: dict[str, list[CharacterPart]] = {}
    for part in character.parts:
        if part.swap is not None:
            groups.setdefault(part.swap, []).append(part)
    unknown = sorted(set(picks) - set(groups))
    if unknown:
        raise ValueError(f"no swap group named: {', '.join(unknown)}")
    shown = {part.name for part in character.parts if part.swap is None}
    for group, members in groups.items():
        names = {member.name for member in members}
        pick = picks.get(group)
        if pick is not None and pick not in names:
            raise ValueError(f"swap group {group} has no part {pick}")
        shown.add(pick or next(member.name for member in members if member.rest))
    return shown
