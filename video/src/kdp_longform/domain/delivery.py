"""How a line is spoken (ADR 0025, amendment 1): its markers and a small seeded variation become a
list of pieces with a speed, a pitch, a loudness and a pause. The narration models take no style
instruction, so all of this is done to the audio after it is made.

Every variation comes from the text of the line, so a plan never changes between runs.
"""

from dataclasses import dataclass

from kdp_longform.domain.narration import (
    FAST,
    SLOW,
    Chunk,
    Line,
    chunks_of,
    gap_factor,
    speed_of,
)
from kdp_longform.domain.settings import DeliverySettings


@dataclass(frozen=True)
class Piece:
    """`line` goes to the voice. The rest is done to the clip that comes back."""

    line: Line
    tempo: float  # 1 is the clip's own speed
    pitch_semitones: float
    gain_db: float
    pause_before_ms: int


def delivery_pieces(
    text: str, settings: DeliverySettings, *, native_speed: bool
) -> tuple[Piece, ...] | None:
    """The pieces of a line, or None when the plain clip of the voice is already right. With
    `native_speed` the voice reads `Line.speed` itself, so it is not stretched again."""
    speed = speed_of(text)
    marks = chunks_of(text)
    line_tempo = 1.0 if native_speed or speed is None else speed
    pitch = 0.0
    if settings.variation:
        line_tempo *= 1 + settings.speed_jitter * gap_factor(f"speed|{text}")
        pitch = settings.pitch_jitter_semitones * gap_factor(f"pitch|{text}")
    if not marks and line_tempo == 1.0 and pitch == 0.0:
        return None
    rates = {SLOW: settings.slow_rate, FAST: settings.fast_rate}
    pieces = []
    for number, chunk in enumerate(marks or (Chunk(str(text)),)):
        pause = chunk.pause_before_ms
        if pause and settings.variation:
            pause = round(pause * (1 + settings.pause_jitter * gap_factor(f"{number}|{text}")))
        pieces.append(
            Piece(
                Line(chunk.text, speed if native_speed else None),
                round(line_tempo * rates.get(chunk.rate, 1.0), 4),
                round(pitch, 4),
                settings.emphasis_gain_db if chunk.emphasis else 0.0,
                pause,
            )
        )
    return tuple(pieces)
