"""One frame of a character scene as numbers (ADR 0011): which parts show and where they sit.

Pure function of time. The same input gives the same frame, so a clip is repeatable and a cache
key can hold the inputs.
"""

from dataclasses import dataclass

from kdp_longform.domain.acting import face_picks
from kdp_longform.domain.art_motion import wave
from kdp_longform.domain.character import Character
from kdp_longform.domain.character_pose import Matrix, PartPose, chosen_swaps, part_transforms
from kdp_longform.domain.settings import CharacterSettings, Rect


@dataclass(frozen=True)
class CharacterScenePlan:
    """One scene as a segment: how long it lasts and when the narrator speaks (start, end)."""

    duration_s: float
    speaking: tuple[float, float] | None = None
    side: str = ""  # "left" or "right" of the stage, "" for the middle
    enters: bool = False  # the detective walks in from that side
    card: str = ""  # the case title card of a themed opening


def scene_placement(
    viewbox: tuple[float, float, float, float], area: Rect, share: float
) -> tuple[float, float, float]:
    """Scale and top-left corner (in stage pixels) of the rig box, centred in the safe area.

    The whole viewbox stays inside `area`, so a limb that swings inside it never leaves the
    safe zone by much more than the rig's own padding.
    """
    view_x, view_y, view_w, view_h = viewbox
    scale = min(area.w / view_w, area.h / view_h) * share
    left = area.x + (area.w - view_w * scale) / 2 - view_x * scale
    top = area.y + (area.h - view_h * scale) / 2 - view_y * scale
    return scale, left, top


def foreground_placement(
    viewbox: tuple[float, float, float, float], area: Rect, height_px: float, top_px: float
) -> tuple[float, float, float]:
    """Scale and top-left corner of a rig box that stands `height_px` tall from `top_px`,
    centred across `area`. It runs off the bottom of the stage, so no floor is needed."""
    view_x, view_y, view_w, view_h = viewbox
    scale = height_px / view_h
    left = area.x + (area.w - view_w * scale) / 2 - view_x * scale
    return scale, left, top_px - view_y * scale


ENTRANCE_S = 1.2


def entrance_offset(plan: CharacterScenePlan, seconds: float, stage_width: float) -> float:
    """How far from the standing place the detective is, in pixels. It eases to 0."""
    if not plan.enters or seconds >= ENTRANCE_S:
        return 0.0
    left_to_go = (1 - seconds / ENTRANCE_S) ** 3
    away = -stage_width / 2 if plan.side == "left" else stage_width / 2
    return away * left_to_go


@dataclass(frozen=True)
class SceneFrame:
    shown: frozenset[str]  # names of the parts to draw
    transforms: dict[str, Matrix]  # one matrix per part of the character


def scene_frame(
    character: Character, seconds: float, speaking: bool, settings: CharacterSettings
) -> SceneFrame:
    """Idle sway, breathing, arm swing, blink and (while `speaking`) a repeating mouth."""
    names = {part.name for part in character.parts}
    swing = wave(seconds, 1.0, settings.arm_period_s)
    # The torso is the root of the rig and the legs hang from it, so breathing moves only the
    # head and the arms. The feet stay on the floor.
    lift = settings.breathe_px * wave(seconds, 1.0, settings.breathe_period_s)
    head_angle = settings.sway_deg * wave(seconds, 1.0, settings.sway_period_s)
    elbow = settings.forearm_deg * wave(seconds, 1.0, settings.arm_period_s, 1.0)
    wanted = {
        "head": PartPose(angle=head_angle, dy=lift),
        "arm_left": PartPose(angle=settings.arm_deg * swing, dy=lift),
        "arm_right": PartPose(angle=-settings.arm_deg * swing, dy=lift),
        "forearm_left": PartPose(angle=elbow),
        "forearm_right": PartPose(angle=-elbow),
    }
    poses = {name: pose for name, pose in wanted.items() if name in names}
    picks = {
        group: name
        for group, name in face_picks(seconds, speaking, settings).items()
        if name in names
    }
    return SceneFrame(
        shown=frozenset(chosen_swaps(character, picks)),
        transforms=part_transforms(character, poses),
    )
