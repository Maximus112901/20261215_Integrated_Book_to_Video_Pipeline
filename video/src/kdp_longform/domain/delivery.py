"""How a line is spoken (ADR 0025, amendments 1 and 2). The voice speaks the whole line once. Its
markers and a small seeded variation then say where to lengthen a silence, how fast each part
plays and how high. The narration models take no style instruction, so all of it is done to audio.

Every variation comes from the text of the line, so a plan never changes between runs.
"""

from dataclasses import dataclass

from kdp_longform.domain.narration import (
    FAST,
    SLOW,
    Line,
    chunks_of,
    ending_of,
    gap_factor,
    speed_of,
)
from kdp_longform.domain.settings import DeliverySettings


@dataclass(frozen=True)
class Change:
    """Something that happens at a punctuation mark inside the line."""

    position: float  # where the mark is, as a share of the line's characters
    pause_ms: int  # 0 keeps the voice's own silence
    tempo: float  # the speed from here on


@dataclass(frozen=True)
class Delivery:
    line: Line  # the whole line, as the voice gets it
    tempo: float  # the speed up to the first change. 1 is the clip's own
    pitch_semitones: float
    changes: tuple[Change, ...] = ()


def delivery_of(text: str, settings: DeliverySettings, *, native_speed: bool) -> Delivery | None:
    """What to do to the clip of a line, or None when the voice's own clip is already right. With
    `native_speed` the voice reads `Line.speed` itself, so it is not stretched again, and the pace
    settings do not apply to it."""
    speed = speed_of(text)
    parts = chunks_of(text)
    line_tempo = 1.0 if native_speed or speed is None else speed
    pitch = 0.0
    if not native_speed:
        by_ending = {"!": settings.exclaim_tempo, "...": settings.ellipsis_tempo}
        line_tempo *= settings.pace * by_ending.get(ending_of(text), 1.0)
    if settings.variation:
        line_tempo *= 1 + settings.speed_jitter * gap_factor(f"speed|{text}")
        pitch = settings.pitch_jitter_semitones * gap_factor(f"pitch|{text}")
    if not parts and line_tempo == 1.0 and pitch == 0.0:
        return None
    rates = {SLOW: settings.slow_rate, FAST: settings.fast_rate}
    tempos = [round(line_tempo * rates.get(part.rate, 1.0), 4) for part in parts]
    changes, before = [], 0
    for number, part in enumerate(parts):
        if number:
            pause = part.pause_before_ms
            if pause and settings.variation:
                pause = round(pause * (1 + settings.pause_jitter * gap_factor(f"{number}|{text}")))
            changes.append(Change(before / len(str(text)), pause, tempos[number]))
        before += len(part.text) + 1
    return Delivery(
        Line(str(text), speed if native_speed else None),
        tempos[0] if tempos else round(line_tempo, 4),
        round(pitch, 4),
        tuple(changes),
    )
