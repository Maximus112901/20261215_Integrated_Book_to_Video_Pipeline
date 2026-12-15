"""Timed audio events of an episode: spoken lines and foley. Pure data."""

import hashlib
from dataclasses import dataclass

# The foley names a plan may ask for. `config/audio.toml` maps each to a file.
# THUD was the ADR 0022 cold open's moment. No planner emits it now (the POV cold open carries
# its own sounds); it stays a foley choice a spec's cues may still name.
TICK, CHIME, PAGE, CLOCK, THUD = "tick", "chime", "page", "clock", "thud"
FOLEY_SOUNDS = (TICK, CHIME, PAGE, CLOCK, THUD)


class Line(str):
    """A spoken line. It is the text, so every place that handles a line as text keeps working.

    `speed` replaces the voice's speed for this line, and `pause_after_ms` is silence after it.
    Two lines with the same text and different speeds are different lines: they sound different.
    The pause is not part of the sound, so it is not part of the identity.
    """

    speed: float | None
    pause_after_ms: int

    def __new__(cls, text: str, speed: float | None = None, pause_after_ms: int = 0) -> "Line":
        line = super().__new__(cls, text)
        line.speed = speed
        line.pause_after_ms = pause_after_ms
        return line

    def __eq__(self, other: object) -> bool:
        return str.__eq__(self, other) and speed_of(self) == speed_of(other)

    def __ne__(self, other: object) -> bool:
        return not self == other  # str has its own __ne__, which would ignore the speed

    def __hash__(self) -> int:
        # A line with no speed must hash as its text, because it equals that plain string.
        return str.__hash__(self) if self.speed is None else hash((str(self), self.speed))


def speed_of(text: str) -> float | None:
    """The line's own speed, or None for a plain string or a line with no marker."""
    return getattr(text, "speed", None)


def pause_after_s(text: str) -> float:
    return getattr(text, "pause_after_ms", 0) / 1000


def punctuation_pause_s(text: str, pauses: tuple[float, float, float]) -> float:
    """Extra silence after a line, from how it ends: `pauses` is (question, exclaim, ellipsis)."""
    ending = str(text).rstrip(" \"'”’)")
    if ending.endswith(("...", "…")):
        return pauses[2]
    if ending.endswith("?"):
        return pauses[0]
    return pauses[1] if ending.endswith("!") else 0.0


def gap_factor(text: str) -> float:
    """A repeatable number from -1 to 1 for a line, so the gap after it can vary like a person's
    pauses do. The same text always gives the same number, so a plan never changes between runs."""
    digest = hashlib.sha256(str(text).encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") / 0xFFFFFFFF * 2 - 1


def db_to_linear(db: float) -> float:
    return 10 ** (db / 20)


@dataclass(frozen=True)
class Cue:
    """One spoken line. `text` is the exact text the synth speaks."""

    start_s: float
    text: str
    duration_s: float

    @property
    def end_s(self) -> float:
        return self.start_s + self.duration_s


@dataclass(frozen=True)
class SoundEvent:
    start_s: float
    sound: str  # one of FOLEY_SOUNDS
