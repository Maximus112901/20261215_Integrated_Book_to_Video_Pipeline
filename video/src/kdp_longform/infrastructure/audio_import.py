"""`import-audio`: turns the owner's downloaded library files into mono WAVs that the mix reads,
and writes their `LICENCES.toml` entries from the owner's `sources.toml` (licence gate).

The command never downloads. It writes an entry only for a file the owner's record lists, with
`commercial_use = true`. A record that says anything else is refused.
"""

import json
import subprocess
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from kdp_longform.adapters.ffmpeg_commands import decode_args
from kdp_longform.domain.settings import ImportSettings, MixSettings
from kdp_longform.infrastructure.config import FILE_NAME
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW
from kdp_longform.infrastructure.wav_files import AudioFileError, read_wav, write_wav

MARKER = "# Written by `kdp_longform import-audio`."
HEAD_KEYS = {"licence", "commercial_use", "terms_url", "terms_accessed", "terms_note", "file"}
FILE_KEYS = {"path", "original", "track", "artist", "link", "attribution", "downloaded"}
REQUIRED_FILE_KEYS = FILE_KEYS - {"link", "attribution"}
LEAD_IN_S = 0.005  # a few ms before the first hit are kept, so the attack is not cut


class SourcesError(ValueError):
    pass


@dataclass(frozen=True)
class AudioSource:
    path: str  # the WAV the mix reads, a plain name
    original: str  # the downloaded file next to it
    track: str
    artist: str
    link: str  # page where the owner found it, "" if not recorded
    attribution: str  # the credit text for description.md, "" if none
    downloaded: str


@dataclass(frozen=True)
class SourcesRecord:
    licence: str
    terms_url: str
    terms_accessed: str
    terms_note: str
    files: tuple[AudioSource, ...]


def _text(table: dict, key: str, where: str) -> str:
    value = table[key]
    if not isinstance(value, str):
        raise SourcesError(f"{where}: {key} must be text")
    return value


def parse_sources(text: str) -> SourcesRecord:
    """Strict: a missing field, an unknown key or an empty required field is refused."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise SourcesError(f"sources.toml is not valid TOML: {error}") from error
    if missing := sorted(HEAD_KEYS - set(data)):
        raise SourcesError(f"sources.toml: missing {missing}")
    if extra := sorted(set(data) - HEAD_KEYS):
        raise SourcesError(f"sources.toml: unknown {extra}")
    if data["commercial_use"] is not True:
        raise SourcesError("sources.toml: commercial_use must be true, or the files are not usable")
    heads = {}
    for key in ("licence", "terms_url", "terms_accessed", "terms_note"):
        heads[key] = _text(data, key, "sources.toml")
        if not heads[key].strip():
            raise SourcesError(f"sources.toml: {key} is empty")
    entries = data["file"]
    if not isinstance(entries, list) or not entries:
        raise SourcesError("sources.toml: at least one [[file]] table is required")
    files = []
    for entry in entries:
        where = f"[[file]] {entry.get('path')!r}"
        if missing := sorted(REQUIRED_FILE_KEYS - set(entry)):
            raise SourcesError(f"{where}: missing {missing}")
        if extra := sorted(set(entry) - FILE_KEYS):
            raise SourcesError(f"{where}: unknown {extra}")
        values = {key: _text(entry, key, where) for key in entry}
        for key in REQUIRED_FILE_KEYS:
            if not values[key].strip():
                raise SourcesError(f"{where}: {key} is empty")
        if not FILE_NAME.fullmatch(values["path"]) or not values["path"].endswith(".wav"):
            raise SourcesError(f"{where}: path must be a plain name ending in .wav")
        files.append(AudioSource(**{"link": "", "attribution": "", **values}))
    names = [source.path for source in files]
    if len(set(names)) != len(names):
        raise SourcesError("sources.toml: a path is listed twice")
    return SourcesRecord(**heads, files=tuple(files))


def prepared(samples: np.ndarray, rate: int, level: str, tuning: ImportSettings) -> np.ndarray:
    """Cut leading silence, then scale: music to an RMS, an effect to a peak. Music is scaled
    down further if that would clip."""
    threshold = 10 ** (tuning.silence_db / 20)
    loud = np.flatnonzero(np.abs(samples) > threshold)
    if loud.size == 0:
        raise AudioFileError("the file is silent")
    # A silent tail would repeat with every bed loop and leave a hole in the mix (case-002, 940 s).
    samples = samples[max(0, int(loud[0]) - round(LEAD_IN_S * rate)) : int(loud[-1]) + 1]
    peak = float(np.max(np.abs(samples)))
    if level == "effect":
        return samples * (tuning.effect_peak / peak)
    rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    return samples * min(tuning.bed_rms / rms, tuning.effect_peak / peak)


def decode_with_ffmpeg(source: Path, out: Path, rate: int) -> None:
    subprocess.run(
        decode_args(source, out, rate),
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
    )


def _toml_value(value: object) -> str:
    # A JSON string is a valid TOML basic string, and it escapes quotes and control characters.
    return "true" if value is True else json.dumps(value, ensure_ascii=False)


def licence_text(entries: list[dict]) -> str:
    lines = [MARKER, "# Rerun the command after editing sources.toml. Hand edits are lost.", ""]
    for entry in entries:
        lines.append("[[file]]")
        lines += [f"{key} = {_toml_value(value)}" for key, value in entry.items()]
        lines.append("")
    return "\n".join(lines)


def import_audio(
    folder: Path,
    mix: MixSettings,
    tuning: ImportSettings,
    level: str,
    decode: Callable[[Path, Path, int], None] = decode_with_ffmpeg,
) -> list[Path]:
    """Convert each listed file, then write the folder's `LICENCES.toml`. Entries for files that
    `sources.toml` does not list stay as they were. `level` is "bed" or "effect"."""
    record = parse_sources((folder / "sources.toml").read_text(encoding="utf-8"))
    rate = mix.sample_rate
    entries = []
    for source in record.files:
        original = folder / source.original
        if not original.is_file():
            raise SourcesError(f"{original} is missing: download it, or fix sources.toml")
        temp = folder / f".{source.path}.decode.wav"
        try:
            decode(original, temp, rate)
            samples = prepared(read_wav(temp, rate), rate, level, tuning)
        finally:
            temp.unlink(missing_ok=True)
        write_wav(folder / source.path, samples, rate)
        entries.append(
            {
                "path": source.path,
                "licence": record.licence,
                "source": source.link or f"{source.track} by {source.artist} ({record.terms_url})",
                "commercial_use": True,
                "accessed": record.terms_accessed,
                "original": source.original,
                "track": source.track,
                "artist": source.artist,
                "attribution": source.attribution,
                "downloaded": source.downloaded,
                "terms_url": record.terms_url,
                "terms_note": record.terms_note,
            }
        )
    listed = {entry["path"] for entry in entries}
    kept = []
    licences = folder / "LICENCES.toml"
    if licences.is_file():
        with licences.open("rb") as handle:
            kept = [
                item for item in tomllib.load(handle).get("file", []) if item["path"] not in listed
            ]
    licences.write_text(licence_text(kept + entries), encoding="utf-8")
    return [folder / source.path for source in record.files]
