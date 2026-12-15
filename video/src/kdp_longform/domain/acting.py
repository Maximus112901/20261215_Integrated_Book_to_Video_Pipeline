"""How a figure moves in a themed scene (ADR 0020). Pure functions of time.

Every value comes in a few steps, so a renderer draws each state once and keeps it. Nothing here
moves a root part, so the feet stay on the floor, and nothing here knows the solution.
"""

from kdp_longform.domain.art_motion import wave
from kdp_longform.domain.settings import CharacterSettings

# The mouth shapes in the order they repeat while a line plays. There is no lip-sync (ADR 0007).
MOUTH_CYCLE = ("mouth_open", "mouth_wide", "mouth_open", "mouth_closed")
EYES_CLOSED = {"eyes": "eyes_closed"}


def blinking(seconds: float, settings: CharacterSettings) -> bool:
    # The first blink comes after one full interval, so frame 0 has open eyes.
    return seconds >= settings.blink_every_s and seconds % settings.blink_every_s < settings.blink_s


def face_picks(seconds: float, speaking: bool, settings: CharacterSettings) -> dict[str, str]:
    """The swapped eyes and mouth at time `seconds`. A rig that lacks one ignores it."""
    picks = dict(EYES_CLOSED) if blinking(seconds, settings) else {}
    if speaking:
        picks["mouth"] = MOUTH_CYCLE[int(seconds / settings.mouth_step_s) % len(MOUTH_CYCLE)]
    return picks


def breath_lift(seconds: float, settings: CharacterSettings) -> float:
    """How far the head and the arms are below their rest place, in viewbox units."""
    return round(2 * wave(seconds, 1.0, settings.breathe_period_s)) / 2 * settings.breathe_px


def gesture_blend(seconds: float, start_s: float, length_s: float, steps: int) -> float:
    """0 is the standing pose and 1 the gesture, reached `length_s` after `start_s`."""
    progress = min(1.0, max(0.0, (seconds - start_s) / length_s))
    return round(progress * steps) / steps


def wag_step(seconds: float, period_s: float, steps: int) -> int:
    """The tail's place between the standing pose (0) and the wag pose (`steps`)."""
    return round((wave(seconds, 1.0, period_s) + 1) / 2 * steps)


def dog_key(step: int, blink: bool) -> str:
    return f"{step}-{int(blink)}"


def dog_state(seconds: float, period_s: float, steps: int, settings: CharacterSettings) -> str:
    return dog_key(wag_step(seconds, period_s, steps), blinking(seconds, settings))


def card_key(relieved: bool, blink: bool, raised: bool) -> str:
    return f"{int(relieved)}{int(blink)}{int(raised)}"


def card_state(
    seconds: float, place: int, stagger_s: float, relieved: bool, settings: CharacterSettings
) -> str:
    """The state of one suspect card. The offset comes from the card's place in the list only,
    so no suspect moves differently because of who they are."""
    shifted = seconds + place * stagger_s
    raised = wave(shifted, 1.0, settings.breathe_period_s) > 0
    return card_key(relieved, blinking(shifted, settings), raised)
