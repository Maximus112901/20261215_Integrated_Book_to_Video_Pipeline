"""`voice-design` (ADR 0025): `Qwen3-TTS-12Hz-1.7B-VoiceDesign` makes one sample line from the
owner's style prompt. The sample becomes the profile's `reference.wav`. The model is closed
before this function returns, so the narration model never shares VRAM with it."""

import datetime
from pathlib import Path

from kdp_longform.domain.settings import ImportSettings, QwenDesignSettings, QwenVoiceSettings
from kdp_longform.domain.voice_profile import (
    DesignRecord,
    ReferenceRecord,
    VoiceProfile,
    VoiceProfileError,
    check_design_texts,
)
from kdp_longform.infrastructure.audio_import import prepared
from kdp_longform.infrastructure.kokoro_synth import file_sha256
from kdp_longform.infrastructure.profile_files import (
    METADATA,
    REFERENCE,
    profile_folder,
    write_profile,
)
from kdp_longform.infrastructure.qwen_child import QwenChild, checked_qwen_folder
from kdp_longform.infrastructure.wav_files import read_wav, wav_seconds, write_wav

RATE = 24000
DESIGN_MODEL = "Qwen3-TTS-12Hz-1.7B-VoiceDesign"


def design_voice(
    root: Path,
    voice: QwenVoiceSettings,
    design: QwenDesignSettings,
    tuning: ImportSettings,
    work: Path,
) -> Path:
    """Returns the new profile folder. A profile id that exists is refused, so no voice that a
    video used is ever replaced."""
    folder = profile_folder(root, design.profile_id)
    if (folder / METADATA).exists():
        raise VoiceProfileError(f"{folder} already holds a profile: choose a new profile_id")
    check_design_texts(design.prompt, design.sample_line)  # before the model loads
    model = checked_qwen_folder(
        root / "input" / "models", voice.design_model_folder, voice.design_model_sha256
    )
    folder.mkdir(parents=True, exist_ok=True)
    raw = work / "design_sample.wav"
    child = QwenChild(root, voice, work, {"mode": "design"}, model)
    try:
        child.ask(
            {
                "text": design.sample_line,
                "instruct": design.prompt,
                "language": voice.language,
                "out": str(raw),
                "seed": design.seed,
                "max_new_tokens": voice.max_new_tokens,
            }
        )
    finally:
        child.close()  # the exit frees the VRAM before the narration model loads
    # The helper that `import-audio` uses: it cuts the silence at both ends and sets the peak.
    samples = prepared(read_wav(raw, RATE), RATE, "effect", tuning)
    reference = folder / REFERENCE
    write_wav(reference, samples, RATE)
    profile = VoiceProfile(
        kind="designed",
        profile_id=design.profile_id,
        created=datetime.date.today().isoformat(),
        design=DesignRecord(
            DESIGN_MODEL, design.prompt, design.sample_line, design.seed, voice.language
        ),
        reference=ReferenceRecord(file_sha256(reference), wav_seconds(reference), RATE),
    )
    write_profile(folder, profile, design.sample_line)
    return folder
