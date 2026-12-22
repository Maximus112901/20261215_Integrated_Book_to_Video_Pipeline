"""Each spoken line is made once and kept, under `video/cache/`.

Kokoro does not give the same audio twice for the same words, and sometimes not the same length. A
line made again would move every later word, so scene clips could never be reused.
"""

import hashlib
import json
from pathlib import Path

import numpy as np

CACHE = Path(__file__).parents[3] / "cache" / "toon2d-voice"


def spoken(kokoro, text: str, model: str, style: dict) -> tuple[np.ndarray, int]:
    """The samples and rate of a line. `style` holds voice, speed and lang."""
    key = hashlib.sha256(json.dumps([model, text, style], sort_keys=True).encode()).hexdigest()
    path = CACHE / f"{key}.npz"
    if path.is_file():
        with np.load(path) as kept:
            return kept["samples"], int(kept["rate"])
    samples, rate = kokoro.create(text, **style)
    CACHE.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part.npz")
    np.savez(part, samples=samples, rate=rate)
    part.replace(path)
    return samples, rate
