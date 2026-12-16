"""The speech port (ADR 0003). The planner needs only a duration per line; the mixer needs files."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from kdp_longform.domain.narration import marked_pause_s, speed_of
from kdp_longform.domain.settings import (
    QWEN_NARRATION_DEFAULTS,
    CustomVoiceSettings,
    QwenVoiceSettings,
    VoiceSettings,
)


@dataclass(frozen=True)
class SpeechClip:
    path: Path  # a mono 16-bit WAV
    duration_s: float


class SpeechSynth(Protocol):
    def clip(self, text: str) -> SpeechClip: ...


def speech_cache_key(text: str, voice: VoiceSettings, engine_version: str) -> str:
    """Anything that changes the sound changes the key, so a stale clip is never reused."""
    # A line's own speed replaces the voice's, so a plain line keeps the key it always had. A
    # pause is silence in the timeline, not in the clip, so it is not part of the key.
    parts = [
        str(text),
        voice.voice,
        speed_of(text) or voice.speed,
        voice.lang,
        engine_version,
        voice.model_sha256,
        voice.voices_sha256,
    ]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()


def custom_cache_key(
    text: str, voice: CustomVoiceSettings, input_sha256: dict[str, str], engine_version: str
) -> str:
    """The recipe of the custom voice is part of the key: the model's file hashes, the hash of
    each reference clip, the blend weight, the generation values, the seed and the package
    version. A new recipe never reuses an old clip. A line's own speed is not part of it, because
    the custom voice does not change speed."""
    parts = [
        str(text),
        engine_version,
        sorted(voice.model_sha256.items()),
        sorted(input_sha256.items()),
        voice.friend_weight,
        voice.exaggeration,
        voice.cfg_weight,
        voice.temperature,
        voice.seed,
    ]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()


def estimated_speech_s(text: str, words_per_minute: float, voice_speed: float = 1.0) -> float:
    """For `plan`, which runs before any line is synthesized. `words_per_minute` holds at
    `voice_speed`, so a line with its own speed scales from there."""
    speed = speed_of(text) or voice_speed
    spoken = len(text.split()) * 60 / words_per_minute * voice_speed / speed
    return spoken + marked_pause_s(text)


def qwen_cache_key(
    text: str, voice: QwenVoiceSettings, reference_sha256: str, engine_version: str
) -> str:
    """The recipe of the designed voice is part of the key: the narration model's file hashes, the
    hash of the profile's reference WAV, the language, the seed, the token limit and the package
    version. A new recipe never reuses an old clip. The profile id is not part of it, because the
    reference hash already names the voice. A line's own speed is not part of it, because the
    voice does not change speed."""
    parts = [
        str(text),
        engine_version,
        sorted(voice.narrate_model_sha256.items()),
        reference_sha256,
        voice.narrate_dtype,
        voice.attention,
        voice.language,
        voice.seed,
        voice.max_new_tokens,
    ]
    changed = {
        name: getattr(voice, name)
        for name, default in QWEN_NARRATION_DEFAULTS.items()
        if getattr(voice, name) != default
    }
    if changed:
        parts.append(sorted(changed.items()))
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode("utf-8")).hexdigest()
