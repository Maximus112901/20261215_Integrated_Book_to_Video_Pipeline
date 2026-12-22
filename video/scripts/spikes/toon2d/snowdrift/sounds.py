"""Music and sound effects, mixed under the narration.

The music bed, the opening cue and the chime, tick, page and clock effects are the repository's
library files, with the levels and ducking of `config/audio.toml`. They go through the licence gate
and are decoded into the project folder, never into `assets/`. The other effects are synthesized
by code here and in `sound_maker.py`.
"""

import shutil
import tomllib
from pathlib import Path

import numpy as np

from kdp_longform.domain.duck import duck_breakpoints
from kdp_longform.domain.narration import db_to_linear
from kdp_longform.domain.settings import AudioSettings
from kdp_longform.infrastructure import audio_import
from kdp_longform.infrastructure import sound_maker as maker
from kdp_longform.infrastructure.audio_mixer import faded_out, joined, looped
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.wav_files import read_wav, write_wav

SEED = 20261221
AUDIO_ROOT = Path(__file__).resolve().parents[5] / "assets" / "audio"
LIBRARY = ("chime", "tick", "page", "clock")  # names in the config's foley_files
OPENING_CHAPTER = "Opening"  # the config's name for the music cue before the first puzzle


def _times(seconds: float, rate: int) -> np.ndarray:
    return np.arange(int(seconds * rate)) / rate


def _noise(size: int, width: int, seed: int) -> np.ndarray:
    white = np.random.default_rng(SEED + seed).standard_normal(size)
    return np.convolve(white, np.ones(width) / width, mode="same")


def _level(samples: np.ndarray) -> np.ndarray:
    return samples * (0.9 / np.max(np.abs(samples)))


def pop(rate: int) -> np.ndarray:
    """A cork-like pop: a short tone that jumps up in pitch."""
    t = _times(0.12, rate)
    pitch = 320 + 900 * (t / t[-1])
    return _level(np.sin(2 * np.pi * np.cumsum(pitch) / rate) * np.exp(-t / 0.03))


def whoosh(rate: int) -> np.ndarray:
    t = _times(0.5, rate)
    return _level(_noise(t.size, 14, 1) * np.sin(np.pi * t / t[-1]) ** 2)


def clink(rate: int) -> np.ndarray:
    """Glass or metal touched once."""
    t = _times(0.6, rate)
    parts = ((2100, 1.0, 0.12), (3370, 0.6, 0.08), (5230, 0.35, 0.05))
    return _level(sum(k * np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, k, d in parts))


def flump(rate: int) -> np.ndarray:
    """A lump of snow landing, or a bag of flour."""
    t = _times(0.45, rate)
    return _level(_noise(t.size, 40, 2) * np.exp(-t / 0.09) * np.minimum(1, t / 0.006))


def squeak(rate: int) -> np.ndarray:
    """A mitten rubbing on a window pane."""
    t = _times(0.32, rate)
    pitch = 900 + 500 * np.sin(np.pi * t / t[-1])
    return _level(np.sin(2 * np.pi * np.cumsum(pitch) / rate) * np.sin(np.pi * t / t[-1]))


def wind(rate: int) -> np.ndarray:
    t = _times(6.0, rate)
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * t / 3.1)
    return _level(_noise(t.size, 50, 3) * swell * np.minimum(1, np.minimum(t, t[-1] - t) / 0.8))


def _seeded(make):
    return lambda rate: make(rate, np.random.default_rng(SEED))


SOUNDS = {
    "pop": pop,
    "whoosh": whoosh,
    "clink": clink,
    "flump": flump,
    "squeak": squeak,
    "wind": wind,
    "thud": _seeded(maker.thud),
    "hit": maker.hit,
    "creak": maker.creak,
}
# Level against the voice, in dB. The narration peaks near 0.7.
GAIN_DB = {
    "pop": -15.0,
    "whoosh": -17.0,
    "clink": -20.0,
    "flump": -10.0,
    "squeak": -24.0,
    "wind": -20.0,
    "thud": -11.0,
    "hit": -7.0,
    "creak": -23.0,
}


def _library(kind: str, name: str, out: Path, settings: AudioSettings, level: str) -> np.ndarray:
    """One library file at the mix rate, decoded from its download into `out`."""
    folder = out / kind
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(AUDIO_ROOT / kind / "LICENCES.toml", folder / "LICENCES.toml")
    record = LicensedFolder(folder)  # refuses a folder with an entry not cleared for commerce
    with (folder / "LICENCES.toml").open("rb") as handle:
        originals = {entry["path"]: entry.get("original") for entry in tomllib.load(handle)["file"]}
    if not originals.get(name):
        raise AssetLicenceError(f"{name} has no library entry in assets/audio/{kind}/LICENCES.toml")
    original = AUDIO_ROOT / kind / originals[name]
    rate = settings.mix.sample_rate
    decoded = folder / f"decoded_{name}"
    audio_import.decode_with_ffmpeg(original, decoded, rate)
    samples = audio_import.prepared(read_wav(decoded, rate), rate, level, settings.audio_import)
    write_wav(folder / name, samples, rate)
    return read_wav(record.path(name), rate)


def _ducked(track: np.ndarray, rate: int, spoken: list, settings: AudioSettings) -> np.ndarray:
    points = duck_breakpoints(
        spoken,
        track.size / rate,
        settings.mix.duck_db,
        settings.mix.attack_s,
        settings.mix.release_s,
    )
    times, gains = zip(*points, strict=True)
    return track * db_to_linear(np.interp(np.arange(track.size) / rate, times, gains))


def mix(
    voice: np.ndarray,
    rate: int,
    cues: list[tuple[float, str]],
    spoken: list[tuple[float, float]],
    opening_end: float,
    out: Path,
    settings: AudioSettings,
    foley_boost_db: float = 0.0,
) -> np.ndarray:
    """The voice with the music and every cue (time in seconds, sound name) added to it.

    `spoken` is the start and end of each line, where the music ducks.
    """
    levels = settings.mix
    if rate != levels.sample_rate:
        raise ValueError(f"the voice is {rate} Hz, the mix runs at {levels.sample_rate} Hz")
    result = np.array(voice, dtype=np.float64) * db_to_linear(levels.voice_db)

    beds = [_library("beds", name, out, settings, "bed") for name in levels.bed_files]
    crossfade = round(levels.bed_crossfade_s * rate)
    bed = looped(joined(beds, crossfade), result.size, crossfade)
    result += _ducked(bed * db_to_linear(levels.bed_db), rate, spoken, settings)

    opening = _library("beds", levels.stinger_files[OPENING_CHAPTER], out, settings, "bed")
    opening = faded_out(opening[: int(opening_end * rate)], round(levels.stinger_fade_s * rate))
    result[: opening.size] += _ducked(
        opening * db_to_linear(levels.stinger_db), rate, spoken, settings
    )

    made = {}
    for name in {name for _, name in cues}:
        if name in LIBRARY:
            clip = _library("foley", levels.foley_files[name], out, settings, "effect")
            first = round(levels.foley_start_s[name] * rate)
            clip = clip[first : first + round(levels.foley_max_s[name] * rate)]
            clip = faded_out(clip, round(levels.foley_fade_s * rate))
            made[name] = clip * db_to_linear(levels.foley_db[name] + foley_boost_db)
        else:
            made[name] = SOUNDS[name](rate) * 10 ** (GAIN_DB[name] / 20)
    for at, name in cues:
        start = int(at * rate)
        part = made[name][: max(0, result.size - start)]
        result[start : start + part.size] += part
    return result
