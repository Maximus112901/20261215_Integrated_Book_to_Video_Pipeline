"""A voice profile: the stored form of a designed narrator voice (ADR 0025).

The folder holds `reference.wav`, `transcript.txt` and `profile.toml`. The parser is strict
because a profile file is input from outside the program: an unknown key, a missing key or a wrong
type is an error, and nothing is repaired. `kind` leaves room for a later clone profile. Only
`designed` is built, and `cloned` is refused with its own message."""

import re
from dataclasses import dataclass

FORMAT_VERSION = 1
KINDS_BUILT = ("designed",)
KINDS_RESERVED = ("cloned",)
PROFILE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
SHA256 = re.compile(r"[0-9a-f]{64}")
MAX_PROMPT_CHARS = 1000
MAX_SAMPLE_LINE_CHARS = 400  # about 25 s of speech, under MAX_REFERENCE_S
MAX_REFERENCE_S = 30.0

TOP_KEYS = {"format_version", "kind", "id", "created", "design", "reference"}
DESIGN_KEYS = {"model", "prompt", "sample_line", "seed", "language"}
REFERENCE_KEYS = {"sha256", "seconds", "sample_rate"}


class VoiceProfileError(ValueError):
    pass


def check_profile_id(profile_id: object) -> str:
    """A profile id becomes a folder name, so it may hold no separator and no dot."""
    if not isinstance(profile_id, str) or not PROFILE_ID.fullmatch(profile_id):
        raise VoiceProfileError("profile: id must be lower-case letters, digits and hyphens")
    return profile_id


@dataclass(frozen=True)
class DesignRecord:
    model: str
    prompt: str
    sample_line: str
    seed: int
    language: str


@dataclass(frozen=True)
class ReferenceRecord:
    sha256: str
    seconds: float
    sample_rate: int


@dataclass(frozen=True)
class VoiceProfile:
    kind: str
    profile_id: str
    created: str
    design: DesignRecord
    reference: ReferenceRecord


def _table(data: object, name: str, keys: set[str]) -> dict:
    if not isinstance(data, dict):
        raise VoiceProfileError(f"profile: {name} must be a table")
    if set(data) != keys:
        missing = sorted(keys - set(data))
        extra = sorted(set(data) - keys)
        raise VoiceProfileError(f"profile: {name} missing {missing}, unknown {extra}")
    return data


def check_design_texts(prompt: str, sample_line: str) -> None:
    """The profile's rules for the two design texts. Also used before the design model runs, so a
    refused text never leaves a WAV with no profile."""
    design = {"prompt": prompt, "sample_line": sample_line}
    _text(design, "prompt", MAX_PROMPT_CHARS)
    _text(design, "sample_line", MAX_SAMPLE_LINE_CHARS)


def _text(table: dict, key: str, limit: int) -> str:
    value = table[key]
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise VoiceProfileError(f"profile: {key} must be text of 1 to {limit} characters")
    if any(ord(char) < 32 for char in value):
        raise VoiceProfileError(f"profile: {key} must not hold control characters")
    return value


def parse_profile(data: object) -> VoiceProfile:
    top = _table(data, "the file", TOP_KEYS)
    if type(top["format_version"]) is not int or top["format_version"] != FORMAT_VERSION:
        raise VoiceProfileError(f"profile: format_version must be {FORMAT_VERSION}")
    kind = top["kind"]
    if kind in KINDS_RESERVED:
        raise VoiceProfileError(f"profile: kind {kind!r} is not built (ADR 0025)")
    if kind not in KINDS_BUILT:
        raise VoiceProfileError(f"profile: kind must be one of {list(KINDS_BUILT)}")
    profile_id = check_profile_id(top["id"])
    created = top["created"]
    if not isinstance(created, str) or not DATE.fullmatch(created):
        raise VoiceProfileError("profile: created must be a date as YYYY-MM-DD, in quotes")
    design = _table(top["design"], "[design]", DESIGN_KEYS)
    if type(design["seed"]) is not int:
        raise VoiceProfileError("profile: seed must be a whole number")
    reference = _table(top["reference"], "[reference]", REFERENCE_KEYS)
    digest, seconds, rate = (reference[key] for key in ("sha256", "seconds", "sample_rate"))
    if not isinstance(digest, str) or not SHA256.fullmatch(digest):
        raise VoiceProfileError("profile: reference sha256 must be 64 lower-case hex characters")
    if isinstance(seconds, bool) or not isinstance(seconds, int | float):
        raise VoiceProfileError("profile: reference seconds must be a number")
    if not 0 < seconds <= MAX_REFERENCE_S:
        raise VoiceProfileError(
            f"profile: reference seconds must be above 0 and at most {MAX_REFERENCE_S:g}"
        )
    if type(rate) is not int or rate <= 0:
        raise VoiceProfileError("profile: reference sample_rate must be a positive whole number")
    return VoiceProfile(
        kind=kind,
        profile_id=profile_id,
        created=created,
        design=DesignRecord(
            model=_text(design, "model", 120),
            prompt=_text(design, "prompt", MAX_PROMPT_CHARS),
            sample_line=_text(design, "sample_line", MAX_SAMPLE_LINE_CHARS),
            seed=design["seed"],
            language=_text(design, "language", 40),
        ),
        reference=ReferenceRecord(digest, float(seconds), rate),
    )


def check_profile_files(profile: VoiceProfile, wav_sha256: str, transcript: str) -> None:
    """The WAV and the transcript must be the ones the profile describes. A changed WAV gives a
    different voice, so it is an error and the profile is never silently rebuilt."""
    if wav_sha256 != profile.reference.sha256:
        raise VoiceProfileError("profile: reference.wav does not match the sha256 in profile.toml")
    if transcript.strip() != profile.design.sample_line.strip():
        raise VoiceProfileError("profile: transcript.txt differs from the sample_line")
