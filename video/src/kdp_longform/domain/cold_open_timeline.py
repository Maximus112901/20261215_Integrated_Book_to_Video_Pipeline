"""When things happen in the killer's POV cold open (ADR 0023). Pure maths, no drawing.

The page plays these numbers. Motion curves live in the page's GSAP timeline, but every time that
a test should pin down (beats, typing, reading time, heartbeats, sound cues) is computed here.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import PovColdOpenSettings

BEATS = 8  # beats 0 to 7
VOID_BEATS = (5, 6, 7)  # the black void triptych: one framing for all three
# Every sound that `sound_cues` plays. `make-sounds` writes one file of each.
SOUNDS = (
    "drone",
    "heartbeat",
    "creak",
    "sting",
    "thud",
    "fall",
    "hit",
    "blip",
    "motif",
    "title_sting",
)


@dataclass(frozen=True)
class Beat:
    number: int
    start_s: float
    end_s: float

    @property
    def length_s(self) -> float:
        return self.end_s - self.start_s

    @property
    def middle_s(self) -> float:
        return (self.start_s + self.end_s) / 2


@dataclass(frozen=True)
class PlacedLine:
    beat: int
    text: str
    type_start_s: float
    type_end_s: float
    hold_end_s: float  # typing end plus the reading time. The line shows until its beat ends

    def char_times(self) -> tuple[float, ...]:
        """When each character appears: evenly over the typing time."""
        step = (self.type_end_s - self.type_start_s) / len(self.text)
        return tuple(self.type_start_s + i * step for i in range(len(self.text)))


@dataclass(frozen=True)
class SoundCue:
    sound: str  # a file name in `input/audio/cold_open/`, without `.wav`. Its level is config
    start_s: float


def pov_beats(settings: PovColdOpenSettings) -> tuple[Beat, ...]:
    beats, start = [], 0.0
    for number, length in enumerate(settings.beat_s):
        beats.append(Beat(number, start, start + length))
        start += length
    return tuple(beats)


def pov_length_s(settings: PovColdOpenSettings) -> float:
    """The whole cold open: the beats, the silence and the title sting."""
    return sum(settings.beat_s) + settings.silence_s + settings.sting_s


def sting_start_s(settings: PovColdOpenSettings) -> float:
    return sum(settings.beat_s) + settings.silence_s


def reading_s(text: str, settings: PovColdOpenSettings) -> float:
    """How long a typed line must stay: the brief's "long enough to read twice"."""
    return settings.read_base_s + settings.read_per_char_s * len(text)


def place_lines(
    lines: Sequence[tuple[int, str]], settings: PovColdOpenSettings
) -> tuple[PlacedLine, ...]:
    """Type each line from early in its beat. A line that cannot be typed and read before its
    beat ends is an error that names it: a longer beat would change the whole cold open."""
    beats = pov_beats(settings)
    placed = []
    for beat_number, text in lines:
        beat = beats[beat_number]
        start = beat.start_s + settings.line_lead_s
        typed = start + len(text) / settings.type_chars_per_s
        hold_end = typed + reading_s(text, settings)
        if hold_end > beat.end_s + 1e-9:
            raise PlanError(
                f"cold open line of beat {beat_number} needs {hold_end - beat.start_s:.2f} s to "
                f"type and read, but the beat has {beat.length_s:.2f} s: {text!r}"
            )
        placed.append(PlacedLine(beat_number, text, start, typed, hold_end))
    return tuple(placed)


def heartbeats(settings: PovColdOpenSettings) -> tuple[float, ...]:
    """The time of every heartbeat. Each beat of the cold open has its own rate, so the pulse
    speeds up from beat 2 to beat 5. A rate of 0 is silence."""
    times = []
    for beat in pov_beats(settings):
        rate = settings.heartbeat_bpm[beat.number]
        if not rate:
            continue
        period = 60.0 / rate
        at = beat.start_s + period / 2
        while at < beat.end_s - 1e-9:
            times.append(round(at, 4))
            at += period
    return tuple(times)


def snap_s(settings: PovColdOpenSettings) -> float:
    """Beat 2: the sting and the snap zoom land when the light has filled the doorway."""
    beat = pov_beats(settings)[2]
    return beat.start_s + 0.45 * beat.length_s


def fist_s(settings: PovColdOpenSettings) -> float:
    beat = pov_beats(settings)[6]
    return beat.start_s + settings.fist_at * beat.length_s


def grin_start_s(settings: PovColdOpenSettings) -> float:
    """Beat 7: the stillness ends and the mouth starts towards the grin."""
    return pov_beats(settings)[7].start_s + settings.stillness_s


def door_shut_s(settings: PovColdOpenSettings) -> float:
    """Beat 1: the far door shuts behind the figure who walks out."""
    beat = pov_beats(settings)[1]
    return beat.start_s + 0.62 * beat.length_s


def sound_cues(
    settings: PovColdOpenSettings, lines: Sequence[PlacedLine], location_card: str
) -> tuple[SoundCue, ...]:
    """Every sound of the cold open, in time order. The drone stops for beat 6 (the brief's
    drop to near silence) and the motif plays under the grin. One blip per typed letter."""
    beats = pov_beats(settings)
    cues = [
        SoundCue("drone", 0.0),
        SoundCue("creak", door_shut_s(settings) - 0.5),
        SoundCue("sting", snap_s(settings)),
        SoundCue("thud", beats[3].start_s),
        SoundCue("fall", beats[3].start_s + 0.12),
        SoundCue("hit", fist_s(settings)),
        SoundCue("motif", grin_start_s(settings)),
        SoundCue("hit", beats[7].end_s),
        SoundCue("title_sting", sting_start_s(settings)),
    ]
    cues += [SoundCue("heartbeat", at) for at in heartbeats(settings)]
    card = PlacedLine(0, location_card, settings.line_lead_s, *_card_times(location_card, settings))
    for line in (card, *lines):
        cues += [
            SoundCue("blip", at)
            for at, char in zip(line.char_times(), line.text, strict=True)
            if not char.isspace()
        ]
    return tuple(sorted(cues, key=lambda cue: (cue.start_s, cue.sound)))


def drone_gap(settings: PovColdOpenSettings) -> tuple[float, float]:
    """The drone's silence: beat 6, the drop to near silence."""
    beat = pov_beats(settings)[6]
    return beat.start_s, beat.end_s


def _card_times(text: str, settings: PovColdOpenSettings) -> tuple[float, float]:
    """Beat 0's location card types in like a line and stays to the end of the beat."""
    typed = settings.line_lead_s + len(text) / settings.type_chars_per_s
    return typed, settings.beat_s[0]


def location_card_line(text: str, settings: PovColdOpenSettings) -> PlacedLine:
    """The card of beat 0. It is short and fixed by the sheet, so it is not held to the reading
    rule of the monologue: it must only finish typing within its beat."""
    typed, end = _card_times(text, settings)
    if typed > end:
        raise PlanError(f"the location card is too long to type in beat 0: {text!r}")
    return PlacedLine(0, text, settings.line_lead_s, typed, end)
