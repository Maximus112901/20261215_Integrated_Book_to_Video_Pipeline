"""Mixes voice, foley and the ducked bed into one mono WAV at the mix rate.

The mix runs in numpy rather than in one ffmpeg graph: a video has hundreds of foley events, and
one ffmpeg input per event would make a very long command. The duck gain comes from the pure
breakpoints in `domain/duck.py`.
"""

from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

from kdp_longform.domain.cold_open_plan import FLASH
from kdp_longform.domain.duck import duck_breakpoints
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.narration import db_to_linear
from kdp_longform.domain.settings import MixSettings
from kdp_longform.infrastructure.wav_files import AudioFileError, read_wav, write_wav

BLOCK_S = 10.0  # the gain envelope is built in blocks, so a 30 min video needs little memory
HEADROOM = 0.99


def looped(bed: np.ndarray, count: int, crossfade: int) -> np.ndarray:
    """The bed repeated to `count` samples, each seam crossfaded. Allocated once."""
    crossfade = min(crossfade, bed.size // 2)
    step = bed.size - crossfade
    out = np.zeros(count + bed.size, dtype=np.float32)
    ramp = np.linspace(0.0, 1.0, crossfade, dtype=np.float32)
    fade_in = bed.astype(np.float32)
    fade_in[:crossfade] *= ramp
    out[: bed.size] = bed
    at = step
    while at < count:
        out[at : at + crossfade] *= 1 - ramp
        out[at : at + bed.size] += fade_in
        at += step
    return out[:count]


def joined(beds: list[np.ndarray], crossfade: int) -> np.ndarray:
    """The beds one after another, each crossfaded into the next. One bed is returned as is."""
    result = beds[0].astype(np.float32)
    for bed in beds[1:]:
        fade = min(crossfade, result.size // 2, bed.size // 2)
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        head = result[result.size - fade :] * (1 - ramp) + bed[:fade] * ramp
        result = np.concatenate([result[: result.size - fade], head, bed[fade:]])
    return result


def faded_out(samples: np.ndarray, fade: int) -> np.ndarray:
    """The clip with its last `fade` samples ramped to silence."""
    fade = min(fade, samples.size)
    out = samples.astype(np.float32)
    if fade:
        out[out.size - fade :] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    return out


def _place(track: np.ndarray, samples: np.ndarray, start_s: float, gain: float, rate: int) -> None:
    first = round(start_s * rate)
    last = min(track.size, first + samples.size)
    if first < last:
        track[first:last] += samples[: last - first] * gain


def apply_duck(track: np.ndarray, plan: EpisodePlan, mix: MixSettings, offset_db: float) -> None:
    """Multiplies `track` in place by the duck curve plus `offset_db`. The bed and the music cues
    share one curve, so no music plays at full level under a line."""
    rate = mix.sample_rate
    points = duck_breakpoints(
        [(cue.start_s, cue.end_s) for cue in plan.cues],
        plan.duration_s,
        mix.duck_db,
        mix.attack_s,
        mix.release_s,
    )
    times = np.array([time for time, _ in points])
    gains = np.array([gain for _, gain in points]) + offset_db
    block = round(BLOCK_S * rate)
    for first in range(0, track.size, block):
        moments = np.arange(first, min(track.size, first + block)) / rate
        gain = db_to_linear(np.interp(moments, times, gains))
        track[first : first + moments.size] *= gain.astype(np.float32)


def ducked_bed(plan: EpisodePlan, beds: list[np.ndarray], mix: MixSettings) -> np.ndarray:
    rate = mix.sample_rate
    count = round(plan.duration_s * rate)
    crossfade = round(mix.bed_crossfade_s * rate)
    track = looped(joined(beds, crossfade), count, crossfade)
    apply_duck(track, plan, mix, mix.bed_db)
    return track


def chapter_spans(plan: EpisodePlan) -> dict[str, tuple[float, float]]:
    """Each chapter's title with its start and end. A title that repeats keeps its first span."""
    spans: dict[str, tuple[float, float]] = {}
    for chapter, following in zip(plan.chapters, (*plan.chapters[1:], None), strict=False):
        end = plan.duration_s if following is None else following.start_s
        spans.setdefault(chapter.title, (chapter.start_s, end))
    return spans


def shaped_breath(clip: np.ndarray, mix: MixSettings) -> np.ndarray:
    """The breath cut to its burst, with the highs rounded off and a soft fade at both ends.
    Raw recordings are 2 to 4 s of room hiss around 0.4 s of breath, and brighter than the voice,
    which is what made them sound pasted on."""
    rate = mix.sample_rate
    window = max(1, round(0.02 * rate))
    usable = clip.size // window * window
    if usable == 0:
        return clip.astype(np.float32)
    energy = np.sqrt((clip[:usable].reshape(-1, window).astype(np.float64) ** 2).mean(axis=1))
    loud = np.flatnonzero(energy >= energy.max() * db_to_linear(-mix.breath_trim_db))
    pad = round(mix.breath_pad_s * rate)
    first = max(0, int(loud[0]) * window - pad)
    last = min(clip.size, (int(loud[-1]) + 1) * window + pad)
    out = clip[first:last].astype(np.float32)
    if mix.breath_lowpass_hz > 0:
        spectrum = np.fft.rfft(out)
        pitch = np.fft.rfftfreq(out.size, 1 / rate)
        roll = min(1000.0, mix.breath_lowpass_hz / 4)  # a soft edge, so the filter does not ring
        spectrum *= np.clip((mix.breath_lowpass_hz + roll - pitch) / roll, 0.0, 1.0)
        out = np.fft.irfft(spectrum, out.size).astype(np.float32)
    fade = min(round(mix.breath_fade_s * rate), out.size // 2)
    if fade:
        ramp = (0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade))).astype(np.float32)
        out[:fade] *= ramp
        out[out.size - fade :] *= ramp[::-1]
    return out


def breath_placements(
    plan: EpisodePlan, breaths: list[np.ndarray], mix: MixSettings
) -> list[tuple[float, np.ndarray]]:
    """(start, clip) for each breath. A line of at least `breath_min_line_s` gets one just before
    it, if the silence before the line holds the breath. The files are used in turn."""
    placed: list[tuple[float, np.ndarray]] = []
    if not breaths:
        return placed
    rate = mix.sample_rate
    previous_end = 0.0
    for cue in plan.cues:
        if cue.duration_s >= mix.breath_min_line_s:
            clip = breaths[len(placed) % len(breaths)]
            start_s = cue.start_s - mix.breath_gap_s - clip.size / rate
            if start_s >= previous_end:
                placed.append((start_s, clip))
        previous_end = max(previous_end, cue.end_s)
    return placed


def pov_spans(plan: EpisodePlan) -> list[tuple[float, float]]:
    """(start, end) of every masked or unmasked POV cold open segment. The flash has no track
    of its own, so it is not one: the ducked bed simply carries on under it."""
    spans = []
    at = 0.0
    for segment in plan.segments:
        end = at + segment.frames / plan.fps
        if (
            segment.kind == "pov_cold_open"
            and segment.pov_cold_open is not None
            and segment.pov_cold_open.mode != FLASH
        ):
            spans.append((at, end))
        at = end
    return spans


def mix_stems(
    plan: EpisodePlan,
    speech: Mapping[str, Path],
    foley: Mapping[str, Path],
    beds: Sequence[Path],
    mix: MixSettings,
    work: Path,
    stingers: Mapping[str, Path] | None = None,
    breaths: Sequence[Path] = (),
    room: Path | None = None,
    cold_open_wav: Path | None = None,
) -> tuple[Path, Path, Path]:
    """Write three mono stems: voice, bed with foley, and the ducked bed alone.

    The voice stays on its own stem so ffmpeg can compress speech peaks without touching the
    bed (`voice_chain` in adapters/ffmpeg_commands.py). The bed stem alone is kept so the duck
    depth can be measured (Q5 plan, criterion 10). It costs one extra WAV write.
    """
    rate = mix.sample_rate
    bed_track = ducked_bed(plan, [read_wav(bed, rate) for bed in beds], mix)
    rest = bed_track.copy()
    # A music cue is ducked by speech like the bed, so it never competes with a line. The cues go
    # on their own track first: `rest` already holds the ducked bed, and ducking it again would
    # lower the bed twice.
    cues = np.zeros_like(rest)
    for title, (start_s, end_s) in chapter_spans(plan).items():
        if stingers and title in stingers:
            music = read_wav(stingers[title], rate)[: round((end_s - start_s) * rate)]
            music = faded_out(music, round(mix.stinger_fade_s * rate))
            _place(cues, music, start_s, db_to_linear(mix.stinger_db), rate)
    if stingers:
        apply_duck(cues, plan, mix, 0.0)
        rest += cues
    sounds = {}
    for name, path in foley.items():
        first = round(mix.foley_start_s[name] * rate)
        clip = read_wav(path, rate)[first : first + round(mix.foley_max_s[name] * rate)]
        sounds[name] = faded_out(clip, round(mix.foley_fade_s * rate))
    for event in plan.sounds:
        _place(
            rest, sounds[event.sound], event.start_s, db_to_linear(mix.foley_db[event.sound]), rate
        )
    if room is not None:
        # The room tone is not ducked: it is the floor that makes the silences sound like a room.
        count = round(plan.duration_s * rate)
        floor = looped(read_wav(room, rate), count, round(mix.bed_crossfade_s * rate))
        rest[: floor.size] += floor * db_to_linear(mix.room_db)
    if cold_open_wav is not None:
        # The cold open's own pre-mixed track (ADR 0023) replaces everything under its spans:
        # the bed and the room tone stop, so its drone and heartbeats are the only sound.
        # The same track plays at the masked opening and the unmasked replay.
        track = read_wav(cold_open_wav, rate)
        for span_start_s, span_end_s in pov_spans(plan):
            first, last = round(span_start_s * rate), round(span_end_s * rate)
            rest[first:last] = 0.0
            _place(rest, track, span_start_s, 1.0, rate)
    voice = np.zeros_like(rest)
    for cue in plan.cues:
        _place(
            voice, read_wav(speech[cue.text], rate), cue.start_s, db_to_linear(mix.voice_db), rate
        )
    for start_s, clip in breath_placements(
        plan, [shaped_breath(read_wav(path, rate), mix) for path in breaths], mix
    ):
        _place(voice, clip, start_s, db_to_linear(mix.breath_level_db), rate)
    paths = (work / "voice.wav", work / "rest.wav", work / "bed_stem.wav")
    for path, track in zip(paths, (voice, rest, bed_track), strict=True):
        peak = float(np.max(np.abs(track))) if track.size else 0.0
        if peak > HEADROOM:
            raise AudioFileError(f"{path.name} would clip: lower the levels in config/audio.toml")
        write_wav(path, track, rate)
    return paths
