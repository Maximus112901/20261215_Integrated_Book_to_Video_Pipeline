"""Reads and writes a voice profile folder (ADR 0025): `reference.wav`, `transcript.txt` and
`profile.toml`. The folder is in `input/voices/profiles/`, which git ignores."""

import tomllib
from pathlib import Path

from kdp_longform.domain.voice_profile import (
    VoiceProfile,
    VoiceProfileError,
    check_profile_files,
    check_profile_id,
    parse_profile,
)
from kdp_longform.infrastructure.kokoro_synth import file_sha256

REFERENCE = "reference.wav"
TRANSCRIPT = "transcript.txt"
METADATA = "profile.toml"


def profile_folder(root: Path, profile_id: str) -> Path:
    """Where a profile lives. The id is checked, so it cannot climb out of the folder."""
    return root / "input" / "voices" / "profiles" / check_profile_id(profile_id)


def load_profile(folder: Path) -> VoiceProfile:
    try:
        with (folder / METADATA).open("rb") as handle:
            data = tomllib.load(handle)
        transcript = (folder / TRANSCRIPT).read_text(encoding="utf-8")
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise VoiceProfileError(f"cannot read the profile in {folder}: {error}") from error
    profile = parse_profile(data)
    if profile.profile_id != folder.name:
        raise VoiceProfileError(f"profile id {profile.profile_id!r} differs from {folder.name!r}")
    reference = folder / REFERENCE
    if not reference.is_file():
        raise VoiceProfileError(f"{reference} is missing")
    check_profile_files(profile, file_sha256(reference), transcript)
    return profile


def _quoted(value: str) -> str:
    # TOML basic string: escape the backslash and the quote. Control characters are refused
    # by the parser, so a profile written here always reads back.
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def profile_toml(profile: VoiceProfile) -> str:
    design, reference = profile.design, profile.reference
    return (
        f"format_version = 1\nkind = {_quoted(profile.kind)}\nid = {_quoted(profile.profile_id)}\n"
        f"created = {_quoted(profile.created)}\n\n[design]\nmodel = {_quoted(design.model)}\n"
        f"prompt = {_quoted(design.prompt)}\nsample_line = {_quoted(design.sample_line)}\n"
        f"seed = {design.seed}\nlanguage = {_quoted(design.language)}\n\n[reference]\n"
        f"sha256 = {_quoted(reference.sha256)}\nseconds = {reference.seconds:.3f}\n"
        f"sample_rate = {reference.sample_rate}\n"
    )


def write_profile(folder: Path, profile: VoiceProfile, transcript: str) -> None:
    """The reference WAV is already in `folder`. Refuses to replace a profile: a new voice gets
    a new id, because old cached lines and videos name the old one."""
    if (folder / METADATA).exists():
        raise VoiceProfileError(f"{folder} already holds a profile: choose a new id")
    # Parsed before anything is written, so a bad prompt never leaves a half-written profile.
    try:
        parse_profile(tomllib.loads(profile_toml(profile)))
    except tomllib.TOMLDecodeError as error:
        raise VoiceProfileError(f"the profile cannot be stored as TOML: {error}") from error
    (folder / TRANSCRIPT).write_text(transcript.strip() + "\n", encoding="utf-8")
    (folder / METADATA).write_text(profile_toml(profile), encoding="utf-8")
    load_profile(folder)  # reads it back, so a profile that was written is a profile that loads
