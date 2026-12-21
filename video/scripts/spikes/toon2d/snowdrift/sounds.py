"""Sound effects for the staged scenes, mixed under the narration.

All of them are synthesized by code: the project's own foley (`sound_maker.py`) plus a few made here.
No audio file goes in, so there is no outside licence to record.
"""

import numpy as np
from kdp_longform.infrastructure import sound_maker as maker

SEED = 20261221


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
    "tick": _seeded(maker.tick),
    "chime": _seeded(maker.chime),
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
    "tick": -18.0,
    "chime": -17.0,
    "hit": -7.0,
    "creak": -23.0,
}


def mix(voice: np.ndarray, rate: int, cues: list[tuple[float, str]]) -> np.ndarray:
    """The voice with every cue (time in seconds, sound name) added to it."""
    out = np.array(voice, dtype=np.float64)
    made = {name: SOUNDS[name](rate) * 10 ** (GAIN_DB[name] / 20) for _, name in cues}
    for at, name in cues:
        start = int(at * rate)
        part = made[name][: max(0, out.size - start)]
        out[start : start + part.size] += part
    return out
