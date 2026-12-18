"""One still figure as numbers (ADR 0018): which parts show, in what order, turned how far.

The rules are the factory's: a swap group shows the part the pose or the expression names, else
its rest part. A part turns about its own pivot and then follows each parent. Parts draw by
(z, name), and the pose's `front` parts with their children draw above all others.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace

from pack_contract.character import Character, CharacterPart

from kdp_longform.domain.character_pose import Matrix, PartPose, chosen_swaps, part_transforms

# An outstretched arm can pass the viewbox, so each side gets this share of its width as margin.
SIDE_MARGIN = 0.125


@dataclass(frozen=True)
class DrawnPart:
    part: CharacterPart
    matrix: Matrix


# The parts that breathe. They are not roots, so the feet never move.
LIFTED = ("head", "arm_left", "arm_right")


def figure_parts(
    character: Character,
    pose: str,
    expression: str | None = None,
    *,
    blend: float = 1.0,
    from_pose: str = "stand",
    picks: Mapping[str, str] | None = None,
    lift: float = 0.0,
    extra_turns: Mapping[str, float] | None = None,
) -> tuple[DrawnPart, ...]:
    """The parts of one pose and face, lowest first. An unknown name raises `ValueError`.

    The dog has no expressions, so it is drawn with `expression` None.

    `blend` below 1 stands between `from_pose` and `pose`, and a little above 1 overshoots.
    `picks` swaps parts on top of the face, such as a talking mouth. A pick the figure does not
    have is left out. `lift` moves the head and the arms down by that many viewbox units.
    `extra_turns` adds degrees to single parts, such as the tail of a sitting dog.
    """
    target = character.pose(pose)
    base = character.pose(from_pose) if blend != 1 else target
    # Hands and draw order change halfway through a gesture.
    chosen = target if blend >= 0.5 else base
    swaps = dict(chosen.swaps)
    if expression is not None:
        swaps |= dict(character.expression(expression).swaps)
    for group, name in (picks or {}).items():
        if any(part.name == name and part.swap == group for part in character.parts):
            swaps[group] = name
    shown = chosen_swaps(character, swaps)
    start, goal = dict(base.turns), dict(target.turns)
    turns = {
        name: PartPose(
            angle=start.get(name, 0.0) + (goal.get(name, 0.0) - start.get(name, 0.0)) * blend
        )
        for name in start.keys() | goal.keys()
    }
    for name, angle in (extra_turns or {}).items():
        turns[name] = PartPose(angle=turns.get(name, PartPose()).angle + angle)
    for part in character.parts:
        if lift and part.name in LIFTED and part.parent is not None:
            turns[part.name] = replace(turns.get(part.name, PartPose()), dy=lift)
    matrices = part_transforms(character, turns)
    raised = _with_children(character, chosen.front)
    order = sorted(
        (part for part in character.parts if part.name in shown),
        key=lambda part: (part.name in raised, part.z, part.name),
    )
    return tuple(DrawnPart(part, matrices[part.name]) for part in order)


def framed_viewbox(character: Character) -> tuple[float, float, float, float]:
    """The viewbox with the side margins, as (x, y, width, height)."""
    x, y, width, height = character.viewbox
    margin = width * SIDE_MARGIN
    return x - margin, y, width + 2 * margin, height


def _with_children(character: Character, roots: tuple[str, ...]) -> set[str]:
    found = set(roots)
    while True:
        more = {
            part.name for part in character.parts if part.parent in found and part.name not in found
        }
        if not more:
            return found
        found |= more
