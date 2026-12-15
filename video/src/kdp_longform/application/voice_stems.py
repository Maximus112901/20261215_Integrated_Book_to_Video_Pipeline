"""Recorded voice stems (ADR 0025, Run F item 2).

A stem is the owner's own recording of one narration line. It is found by the line's ID. A line
with no stem goes to the generated voice, so one recorded line renders beside generated lines.
The clip keeps its real measured length, as every other source does."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from kdp_longform.application.speech import SpeechClip, SpeechSynth
from kdp_longform.domain.line_id import line_id
from kdp_longform.domain.settings import StemSettings

# source file, output WAV. Raises StemError for a file that the limits refuse.
Decode = Callable[[Path, Path], None]
Hash = Callable[[Path], str]
Measure = Callable[[Path], float]


class StemError(ValueError):
    pass


@dataclass(frozen=True)
class StemStatus:
    line: str
    text: str
    file: Path | None


def find_stem(folder: Path, text: str, suffixes: tuple[str, ...]) -> Path | None:
    """The file named for the line's ID. Two files for one line are refused, because the owner
    would not know which one plays."""
    name = line_id(text)
    found = [
        folder / f"{name}{suffix}" for suffix in suffixes if (folder / f"{name}{suffix}").is_file()
    ]
    if len(found) > 1:
        raise StemError(f"line {name} has more than one stem: {[path.name for path in found]}")
    return found[0] if found else None


def stem_report(folder: Path, texts: list[str], suffixes: tuple[str, ...]) -> list[StemStatus]:
    return [StemStatus(line_id(text), text, find_stem(folder, text, suffixes)) for text in texts]


def unused_stems(folder: Path, texts: list[str], suffixes: tuple[str, ...]) -> list[Path]:
    """Files in the folder that no line of the episode names. A line that changed after the owner
    recorded it has a new ID, so its old stem shows up here."""
    wanted = {line_id(text) for text in texts}
    if not folder.is_dir():
        return []
    return sorted(
        path
        for path in folder.iterdir()
        if path.suffix.lower() in suffixes and path.stem not in wanted
    )


def stem_cache_key(text: str, file_sha256: str, sample_rate: int) -> str:
    """The file's bytes are part of the key, so a re-recorded stem never reuses an old clip."""
    parts = [line_id(text), file_sha256, sample_rate]
    return hashlib.sha256(json.dumps(parts).encode("utf-8")).hexdigest()


class StemSpeechSynth:
    """Reads a stem when there is one, and asks `fallback` for every other line."""

    def __init__(
        self,
        folder: Path,
        cache: Path,
        settings: StemSettings,
        fallback: SpeechSynth,
        decode: Decode,
        file_hash: Hash,
        measure: Measure,
    ) -> None:
        self._folder, self._cache, self._settings = folder, cache, settings
        self._fallback, self._decode, self._hash, self._measure = (
            fallback,
            decode,
            file_hash,
            measure,
        )

    @property
    def new_clips(self) -> int:
        """New generated clips only. A stem is decoded once and is not counted as generated."""
        return getattr(self._fallback, "new_clips", 0)

    def clip(self, text: str) -> SpeechClip:
        source = find_stem(self._folder, text, self._settings.suffixes)
        if source is None:
            return self._fallback.clip(text)
        key = stem_cache_key(text, self._hash(source), self._settings.sample_rate)
        path = self._cache / f"{key}.wav"
        if not path.is_file():
            self._cache.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp.wav")
            try:
                self._decode(source, temp)
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
        return SpeechClip(path, self._measure(path))

    def close(self) -> None:
        getattr(self._fallback, "close", lambda: None)()
