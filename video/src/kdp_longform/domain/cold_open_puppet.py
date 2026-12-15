"""The hidden figure's acting in the black void triptych, beats 5 to 7 (ADR 0023).

One pose per frame, as numbers the rig maths turns into part matrices. The brief's acting:
shock (fast shallow breaths, trembling hands, a gasp), cursing luck (the head turns away and
back, gritted teeth, a fist on the hit, slower breaths), and the grin (stillness, then the mouth
reaches a grin in 3 steps).
"""

import math
from dataclasses import dataclass, field

from kdp_longform.domain.cold_open_timeline import VOID_BEATS, fist_s, grin_start_s, pov_beats
from kdp_longform.domain.settings import PovColdOpenSettings, Rect

# Mouth shapes of the pack rigs for the brief's four: neutral, gasp, gritted teeth, grin.
NEUTRAL, GASP, GRITTED, GRIN = "mouth_closed", "mouth_open", "mouth_sneer", "mouth_smile"
# The 3 steps from neutral to the grin in beat 7.
GRIN_STEPS = ("mouth_side", GRITTED, GRIN)
FIST_ARM_DEG, FIST_FOREARM_DEG = 40.0, 120.0  # the right arm brings the fist up beside the head
FIST_RISE_S = 0.12  # the fist slams up fast, on the hit


@dataclass(frozen=True)
class VoidPose:
    pose: str  # a pose of the pack rig
    picks: dict[str, str] = field(default_factory=dict)  # swap group -> part
    lift: float = 0.0  # rig units: the breath lifts the head and arms
    turns: dict[str, float] = field(default_factory=dict)  # extra degrees per part


def void_pose(seconds: float, settings: PovColdOpenSettings) -> VoidPose:
    """The figure's pose at `seconds` from the start of the cold open, in beats 5 to 7."""
    beats = pov_beats(settings)
    # Past the end of beat 7 the figure holds its last pose (the frame after the hard cut).
    beat = next((item for item in beats if item.start_s <= seconds < item.end_s), beats[-1])
    if beat.number not in VOID_BEATS or seconds < beats[VOID_BEATS[0]].start_s:
        raise ValueError(f"the void figure shows only in beats 5 to 7, not beat {beat.number}")
    local = seconds - beat.start_s
    if beat.number == 5:
        shake = settings.tremble_deg * math.sin(2 * math.pi * settings.tremble_hz * local)
        return VoidPose(
            "startled",
            {"mouth": GASP},
            -settings.breath_units * abs(math.sin(math.pi * settings.shock_breath_hz * local)),
            {"forearm_left": shake, "forearm_right": -shake},
        )
    calm = -0.6 * settings.breath_units * _breath(local, settings.calm_breath_hz)
    if beat.number == 6:
        turn_share = min(local / (0.45 * beat.length_s), 1.0)
        turns = {"head": -settings.head_turn_deg * math.sin(math.pi * turn_share)}
        picks = {"mouth": GRITTED}
        rise = (seconds - fist_s(settings)) / FIST_RISE_S
        if rise >= 0:
            share = _ease_out(min(rise, 1.0))
            turns |= {"arm_right": FIST_ARM_DEG * share, "forearm_right": FIST_FOREARM_DEG * share}
            picks["hand_right"] = "hand_right_fist"
        return VoidPose("stand", picks, calm, turns)
    # Beat 7: a still figure first, then one mouth step every grin_step_s.
    if seconds < grin_start_s(settings):
        return VoidPose("stand", {"mouth": NEUTRAL})
    step = min(int((seconds - grin_start_s(settings)) / settings.grin_step_s), len(GRIN_STEPS) - 1)
    after = seconds - grin_start_s(settings)
    return VoidPose(
        "stand", {"mouth": GRIN_STEPS[step]}, -0.6 * settings.breath_units * _breath(after, 0.8)
    )


def void_box(
    viewbox: tuple[float, float, float, float],
    stage_width: int,
    stage_height: int,
    settings: PovColdOpenSettings,
) -> Rect:
    """Where the rig's viewbox sits on the stage in beats 5, 6 and 7: one box for all three, so
    only the expression and the light change between them (the brief's triptych)."""
    _x, _y, width, height = viewbox
    shown_height = stage_height * settings.void_height
    shown_width = shown_height * width / height
    return Rect(
        (stage_width - shown_width) / 2,
        stage_height * settings.void_top,
        shown_width,
        shown_height,
    )


def _breath(seconds: float, hertz: float) -> float:
    """0 to 1 and back, once per breath."""
    return (1 - math.cos(2 * math.pi * hertz * seconds)) / 2


def _ease_out(share: float) -> float:
    return 1 - (1 - share) ** 3
