"""Original foley and a bed, synthesized from code (owner answer 4, Q5 plan). No samples or
third-party material go in, so the licence entry can say so. The same seed gives the same files."""

import datetime
import tomllib
from pathlib import Path

import numpy as np

from kdp_longform.domain.narration import CHIME, CLOCK, PAGE, THUD, TICK
from kdp_longform.domain.settings import MixSettings
from kdp_longform.infrastructure.audio_import import MARKER as IMPORT_MARKER
from kdp_longform.infrastructure.audio_import import licence_text
from kdp_longform.infrastructure.wav_files import write_wav

MARKER = "# Written by `kdp_longform make-sounds`."
# `import-audio` keeps the entries it did not write, so make-sounds may add its own to that file.
THUD_SEED = 20261210  # its own seed, so adding it changed no file made before
SOURCE = "src/kdp_longform/infrastructure/sound_maker.py"
LICENCE = "original work, synthesized by this repository's code, no third-party material"
PEAK = 0.9
BED_FILE = "study_noise.wav"  # the generated bed keeps this name, apart from the config
BED_S = 60.0


def _times(seconds: float, rate: int) -> np.ndarray:
    return np.arange(int(seconds * rate)) / rate


def _normalized(samples: np.ndarray) -> np.ndarray:
    return samples * (PEAK / np.max(np.abs(samples)))


def _lowpass(samples: np.ndarray, width: int) -> np.ndarray:
    return np.convolve(samples, np.ones(width) / width, mode="same")


def tick(rate: int, rng: np.random.Generator) -> np.ndarray:
    """A pencil tap: a short noise burst over a fast-decaying tone."""
    t = _times(0.07, rate)
    noise = _lowpass(rng.standard_normal(t.size), 3) * np.exp(-t / 0.012)
    return _normalized(noise + 0.4 * np.sin(2 * np.pi * 2400 * t) * np.exp(-t / 0.02))


def chime(rate: int, rng: np.random.Generator) -> np.ndarray:
    """A soft bell: A5, E6 and A6 partials with a slow decay."""
    t = _times(1.8, rate)
    partials = sum(
        level * np.sin(2 * np.pi * pitch * t)
        for pitch, level in ((880.0, 1.0), (1318.5, 0.5), (1760.0, 0.3))
    )
    attack = np.minimum(1.0, t / 0.005)
    return _normalized(partials * attack * np.exp(-t / 0.6))


def page(rate: int, rng: np.random.Generator) -> np.ndarray:
    """A page turn: filtered noise that swells and fades."""
    t = _times(0.45, rate)
    envelope = np.sin(np.pi * t / t[-1]) ** 2 * np.exp(-t / 0.25)
    return _normalized(_lowpass(rng.standard_normal(t.size), 8) * envelope)


def clock(rate: int, rng: np.random.Generator) -> np.ndarray:
    """A wooden clock tick."""
    t = _times(0.06, rate)
    body = np.sin(2 * np.pi * 1500 * t) * np.exp(-t / 0.008)
    return _normalized(body + 0.5 * np.sin(2 * np.pi * 3000 * t) * np.exp(-t / 0.004))


def thud(rate: int, rng: np.random.Generator) -> np.ndarray:
    """A soft, dull knock of something falling over: a low tone that drops in pitch, under a
    short muffled noise. `rng` is not used, so the other files stay as they were."""
    t = _times(0.6, rate)
    own = np.random.default_rng(THUD_SEED)
    pitch = 70.0 + 50.0 * np.exp(-t / 0.05)
    tone = np.sin(2 * np.pi * np.cumsum(pitch) / rate) * np.exp(-t / 0.16)
    knock = _lowpass(own.standard_normal(t.size), 24) * np.exp(-t / 0.03)
    return _normalized(tone + 0.6 * knock)


def study_noise(rate: int, rng: np.random.Generator, crossfade_s: float) -> np.ndarray:
    """A quiet room bed: brown noise with a slow swell, crossfaded end to start so it loops."""
    fade = int(crossfade_s * rate)
    count = int(BED_S * rate) + fade
    brown = np.empty(count)
    level = 0.0
    white = rng.standard_normal(count)
    for i in range(count):  # a leaky integrator keeps the brown noise from drifting
        level = 0.997 * level + white[i]
        brown[i] = level
    t = np.arange(count) / rate
    swell = 0.8 + 0.2 * np.sin(2 * np.pi * t / 20.0)  # 20 s period: 3 swells per loop
    bed = _lowpass(brown - brown.mean(), 4) * swell
    ramp = np.linspace(0.0, 1.0, fade)
    head = bed[:fade] * ramp + bed[-fade:] * (1 - ramp)
    return _normalized(np.concatenate([head, bed[fade:-fade]]))


FOLEY = {TICK: tick, CHIME: chime, PAGE: page, CLOCK: clock, THUD: thud}

# The killer's POV cold open (ADR 0023). Each sound has its own seed, so adding one changes no
# file made before. Names match `cold_open_timeline.sound_cues`.
COLD_OPEN_SEED = 20261211
DRONE_S = 40.0  # longer than the cold open, so one file covers it


def _rng(offset: int) -> np.random.Generator:
    return np.random.default_rng(COLD_OPEN_SEED + offset)


def drone(rate: int) -> np.ndarray:
    """A low, uneasy bed: two close low tones that beat against each other, under dark noise."""
    t = _times(DRONE_S, rate)
    tones = np.sin(2 * np.pi * 55.0 * t) + 0.7 * np.sin(2 * np.pi * 55.7 * t)
    tones += 0.25 * np.sin(2 * np.pi * 82.4 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * t / 7.0))
    noise = _lowpass(_rng(1).standard_normal(t.size), 60)
    fade = np.minimum(1.0, t / 1.5)
    return _normalized((tones + 2.0 * noise / np.max(np.abs(noise))) * fade) * 0.5


def heartbeat(rate: int) -> np.ndarray:
    """Lub-dub: two soft, low knocks 0.16 s apart."""
    t = _times(0.5, rate)

    def knock(at: float, pitch: float, level: float) -> np.ndarray:
        local = np.clip(t - at, 0.0, None)
        shape = np.where(t >= at, np.exp(-local / 0.045), 0.0)
        return level * np.sin(2 * np.pi * pitch * local) * shape

    return _normalized(knock(0.0, 52.0, 1.0) + knock(0.16, 46.0, 0.7))


def creak(rate: int) -> np.ndarray:
    """A door hinge: a rough tone that slides up and down, with a stick-slip buzz."""
    t = _times(1.1, rate)
    pitch = 310.0 + 120.0 * np.sin(np.pi * t / t[-1]) + 25.0 * np.sin(2 * np.pi * 3.0 * t)
    phase = np.cumsum(pitch) / rate
    buzz = np.sign(np.sin(2 * np.pi * phase)) * (0.5 + 0.5 * np.sin(2 * np.pi * 23.0 * t))
    envelope = np.sin(np.pi * t / t[-1]) ** 0.7
    return _normalized(_lowpass(buzz, 6) * envelope)


def sting(rate: int) -> np.ndarray:
    """A sharp orchestral-style stab: a bright, dissonant chord with a fast attack."""
    t = _times(1.6, rate)
    chord = sum(
        np.sin(2 * np.pi * pitch * t) + 0.3 * np.sin(4 * np.pi * pitch * t)
        for pitch in (233.1, 246.9, 349.2, 493.9)
    )
    hiss = _lowpass(_rng(2).standard_normal(t.size), 2) * np.exp(-t / 0.05)
    return _normalized((chord * np.exp(-t / 0.5) + hiss) * np.minimum(1.0, t / 0.004))


def fall(rate: int) -> np.ndarray:
    """A glass bottle that tips and rolls: a few hollow knocks, then a fading rattle."""
    t = _times(1.4, rate)
    out = np.zeros(t.size)
    for at, level in ((0.0, 1.0), (0.18, 0.55), (0.31, 0.35), (0.42, 0.2)):
        local = np.clip(t - at, 0.0, None)
        shape = np.where(t >= at, np.exp(-local / 0.03), 0.0)
        out += level * np.sin(2 * np.pi * 900.0 * local) * shape
    roll = _lowpass(_rng(3).standard_normal(t.size), 12) * np.exp(-np.abs(t - 0.8) / 0.25) * 0.25
    return _normalized(out + roll * (t > 0.45))


def hit(rate: int) -> np.ndarray:
    """A deep, short boom for the fist and for the cut to black."""
    t = _times(1.2, rate)
    pitch = 45.0 + 60.0 * np.exp(-t / 0.04)
    body = np.sin(2 * np.pi * np.cumsum(pitch) / rate) * np.exp(-t / 0.35)
    crack = _lowpass(_rng(4).standard_normal(t.size), 4) * np.exp(-t / 0.015)
    return _normalized(body + 0.5 * crack)


def blip(rate: int) -> np.ndarray:
    """A soft typewriter tick: shorter and lower than the pencil tap."""
    t = _times(0.04, rate)
    noise = _lowpass(_rng(5).standard_normal(t.size), 4) * np.exp(-t / 0.006)
    return _normalized(noise + 0.5 * np.sin(2 * np.pi * 1700 * t) * np.exp(-t / 0.01))


def motif(rate: int) -> np.ndarray:
    """A low, sly three-note figure on a muted pluck: D3, F3, then a slow fall to C#3."""
    t = _times(4.5, rate)
    out = np.zeros(t.size)
    for at, pitch, length in ((0.0, 146.8, 0.6), (0.65, 174.6, 0.6), (1.35, 138.6, 2.4)):
        local = np.clip(t - at, 0.0, None)
        shape = np.where(t >= at, np.exp(-local / (length / 2)), 0.0)
        tone = np.sin(2 * np.pi * pitch * local) + 0.35 * np.sin(4 * np.pi * pitch * local)
        out += tone * shape * np.minimum(1.0, local / 0.01)
    return _normalized(out)


def title_sting(rate: int) -> np.ndarray:
    """The channel's title sting: a bright rising arpeggio with a bell on top."""
    t = _times(1.6, rate)
    out = np.zeros(t.size)
    for at, pitch in ((0.0, 392.0), (0.09, 493.9), (0.18, 587.3), (0.27, 784.0)):
        local = np.clip(t - at, 0.0, None)
        shape = np.where(t >= at, np.exp(-local / 0.45), 0.0)
        out += np.sin(2 * np.pi * pitch * local) * shape * np.minimum(1.0, local / 0.005)
    return _normalized(out)


COLD_OPEN_SOUNDS = {
    "drone": drone,
    "heartbeat": heartbeat,
    "creak": creak,
    "sting": sting,
    "thud": lambda rate: thud(rate, _rng(0)),
    "fall": fall,
    "hit": hit,
    "blip": blip,
    "motif": motif,
    "title_sting": title_sting,
}


def make_sounds(audio: Path, mix: MixSettings, seed: int = 20261205) -> list[Path]:
    """Write the foley and the bed with their LICENCES.toml entries. Never overwrites a folder
    whose LICENCES.toml was written by hand. In a folder that `import-audio` wrote, the entries
    for other files stay, and only those of the files made here are replaced."""
    rng = np.random.default_rng(seed)
    rate = mix.sample_rate
    made = {
        audio / "foley": {f"{name}.wav": make(rate, rng) for name, make in FOLEY.items()},
        audio / "beds": {BED_FILE: study_noise(rate, rng, mix.bed_crossfade_s)},
        audio / "cold_open": {f"{name}.wav": make(rate) for name, make in COLD_OPEN_SOUNDS.items()},
    }
    kept: dict[Path, list[dict]] = {}
    for folder, files in made.items():
        record = folder / "LICENCES.toml"
        if not record.is_file():
            continue
        text = record.read_text(encoding="utf-8")
        if text.startswith(IMPORT_MARKER):
            entries = tomllib.loads(text).get("file", [])
            kept[folder] = [entry for entry in entries if entry["path"] not in files]
        elif not text.startswith(MARKER):
            raise FileExistsError(f"{record} was not written by make-sounds: not touching it")
    today = datetime.date.today().isoformat()
    written = []
    for folder, files in made.items():
        folder.mkdir(parents=True, exist_ok=True)
        entries = []
        for name, samples in files.items():
            write_wav(folder / name, samples, rate)
            written.append(folder / name)
            entries.append(
                {
                    "path": name,
                    "licence": LICENCE,
                    "source": SOURCE,
                    "commercial_use": True,
                    "accessed": today,
                }
            )
        if folder in kept:
            text = licence_text(kept[folder] + entries)
        else:
            head = [MARKER, "# Rerun the command to remake them. Hand edits are lost.", ""]
            text = "\n".join(head) + "\n" + licence_text(entries).split("\n", 3)[3]
        (folder / "LICENCES.toml").write_text(text, encoding="utf-8")
    return written
