"""Speaks the same test lines with each variant of config/voice_ab.toml, so the owner can compare
them by ear (ADR 0025, amendment 5). The clips are the model's own: no speed or pitch processing
and no mix. Output: work/voice_ab/<time>-round<n>/<variant>/ and report.md, which are git-ignored.
Run from video/: uv run python scripts/voice_ab.py --round 1
"""

import argparse
import datetime
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kdp_longform.domain.narration import db_to_linear  # noqa: E402
from kdp_longform.domain.settings import (  # noqa: E402
    QWEN_NARRATION_DEFAULTS,
    QwenDesignSettings,
    QwenVoiceSettings,
)
from kdp_longform.domain.voice_profile import (  # noqa: E402
    check_design_texts,
    check_profile_id,
)
from kdp_longform.infrastructure.config import (  # noqa: E402
    ConfigError,
    _read_toml,
    check_qwen_voice,
    load_audio_settings,
    load_qwen_settings,
)
from kdp_longform.infrastructure.profile_files import (  # noqa: E402
    METADATA,
    load_profile,
    profile_folder,
)
from kdp_longform.infrastructure.qwen_synth import local_qwen_synth  # noqa: E402
from kdp_longform.infrastructure.voice_audition import read_lines  # noqa: E402
from kdp_longform.infrastructure.voice_design import design_voice  # noqa: E402
from kdp_longform.infrastructure.voice_narrate import narrate  # noqa: E402
from kdp_longform.infrastructure.wav_files import read_wav  # noqa: E402

CONFIG = ROOT / "config" / "voice_ab.toml"
OVERRIDES = (*QWEN_NARRATION_DEFAULTS, "seed")


def load_variants(path: Path, voice: QwenVoiceSettings) -> tuple[str, dict[str, dict]]:
    """The default lines file and the variants. An unknown key is refused, so a mistyped name
    cannot pass for a test of that value."""
    data = _read_toml(path)
    lines, variants = data.pop("lines"), data.pop("variant")
    if data:
        raise ConfigError(f"{path}: unknown key(s) {sorted(data)}")
    for name, variant in variants.items():
        check_profile_id(name.lower())  # the name becomes a folder
        unknown = sorted(set(variant) - {"round", "profile", "design", "lines", *OVERRIDES})
        if unknown or variant.get("round") not in (1, 2):
            raise ConfigError(f"{path}: [variant.{name}] unknown {unknown}, or round is not 1 or 2")
        if design := variant.get("design"):
            keys = set(design) == {"seed", "prompt", "sample_line"}
            if not keys or type(design["seed"]) is not int:
                raise ConfigError(
                    f"{path}: [variant.{name}.design] needs seed, prompt, sample_line"
                )
            check_design_texts(design["prompt"], design["sample_line"])
        check_qwen_voice(with_overrides(voice, variant), path)
    return lines, variants


def with_overrides(voice: QwenVoiceSettings, variant: dict) -> QwenVoiceSettings:
    return replace(voice, **{key: variant[key] for key in OVERRIDES if key in variant})


def ensure_reference(voice: QwenVoiceSettings, variant: dict, audio) -> None:
    """Design the variant's reference once. An existing profile must hold the same design."""
    design = variant.get("design")
    if design is None:
        return
    folder = profile_folder(ROOT, variant["profile"])
    if not (folder / METADATA).exists():
        print(f"designing {variant['profile']}")
        wanted = QwenDesignSettings(profile_id=variant["profile"], **design)
        design_voice(ROOT, voice, wanted, audio.audio_import, ROOT / "work" / "voice")
        return
    made = load_profile(folder).design
    if {"seed": made.seed, "prompt": made.prompt, "sample_line": made.sample_line} != design:
        raise ConfigError(f"{folder.name} was made from another design: choose a new profile id")


def spoken_seconds(path: Path, rate: int, silence_db: float) -> float:
    """The clip without the silence at both ends, so a long tail does not read as slow speech."""
    loud = np.flatnonzero(np.abs(read_wav(path, rate)) > db_to_linear(silence_db))
    return 0.0 if loud.size == 0 else (int(loud[-1]) - int(loud[0]) + 1) / rate


def run_variant(voice: QwenVoiceSettings, lines: list[str], out: Path, audio) -> str:
    """One report row."""
    rate = audio.mix.sample_rate
    synth = local_qwen_synth(ROOT, voice)
    try:
        files = narrate(synth, lines, out, rate, audio.narration)
    finally:
        synth.close()
    spoken = sum(
        spoken_seconds(path, rate, audio.delivery.trim_silence_db) for path in files[: len(lines)]
    )
    words = sum(len(line.split()) for line in lines)
    reference = load_profile(profile_folder(ROOT, voice.profile)).reference
    vram = f"{synth.peak_vram_mb} MB" if synth.peak_vram_mb else "cached"
    return f"{words * 60 / spoken:.0f} | {spoken:.1f} s | {reference.seconds:.1f} s | {vram}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare narrator variants by ear")
    parser.add_argument("--round", type=int, choices=(1, 2), required=True)
    parser.add_argument("--profile", help="the reference for round 2")
    parser.add_argument("--only", nargs="+", help="variant names, when not the whole round")
    args = parser.parse_args()
    if (args.round == 2) != bool(args.profile):
        parser.error("--profile is needed for round 2, and only there")
    voice, _ = load_qwen_settings(ROOT / "config" / "voice_qwen.toml")
    audio = load_audio_settings(ROOT / "config" / "audio.toml")
    default_lines, variants = load_variants(CONFIG, voice)
    chosen = {name: one for name, one in variants.items() if one["round"] == args.round}
    if args.only:
        if unknown := sorted(set(args.only) - set(chosen)):
            parser.error(f"not in round {args.round}: {', '.join(unknown)}")
        chosen = {name: chosen[name] for name in args.only}
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run = ROOT / "work" / "voice_ab" / f"{stamp}-round{args.round}"
    run.mkdir(parents=True)  # an earlier run is never replaced
    rows = [
        "| Variant | Words per minute | Speech | Reference | Peak VRAM |",
        "|---|---|---|---|---|",
    ]
    failed = 0
    for name, variant in chosen.items():
        print(f"variant {name}")
        profile = args.profile or variant["profile"]
        narrator = replace(with_overrides(voice, variant), profile=profile)
        lines = read_lines((ROOT / variant.get("lines", default_lines)).read_text("utf-8"))
        try:
            ensure_reference(voice, variant, audio)
            rows.append(f"| {name} | {run_variant(narrator, lines, run / name, audio)} |")
        except (RuntimeError, ValueError, OSError) as error:  # the other variants still run
            failed += 1
            print(f"{name} failed: {error}", file=sys.stderr)
            rows.append(f"| {name} | failed: {error} | | | |")
        # Written after each variant, so a stopped run keeps what it measured.
        (run / "report.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print(f"wrote {run / 'report.md'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
