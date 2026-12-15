"""Decodes one voice stem with ffmpeg (ADR 0025). The file is untrusted: a size limit, a length
limit and an audio-stream check run before the clip reaches the mix. ffmpeg gets an argument list
and no shell, reads no network address and needs no input from stdin."""

import subprocess
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import decode_args
from kdp_longform.application.voice_stems import StemError
from kdp_longform.domain.settings import StemSettings
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW
from kdp_longform.infrastructure.wav_files import wav_seconds

DECODE_TIMEOUT_S = 120


def stem_decode_args(source: Path, out: Path, settings: StemSettings) -> list[str]:
    """The shared decode, with an output length cap. The cap stops a huge file early, and the
    length check after it still refuses a stem that is too long."""
    args = decode_args(source, out, settings.sample_rate)
    # `-nostdin` and `-protocol_whitelist file` keep a crafted playlist from reading elsewhere.
    return [
        args[0], "-nostdin", "-protocol_whitelist", "file", *args[1:-1],
        "-t", f"{settings.max_seconds + 1:g}", args[-1],
    ]  # fmt: skip


def decode_stem(source: Path, out: Path, settings: StemSettings) -> None:
    if source.suffix.lower() not in settings.suffixes:
        raise StemError(f"{source.name}: only {list(settings.suffixes)} files are read")
    size = source.stat().st_size
    if size == 0 or size > settings.max_bytes:
        raise StemError(f"{source.name}: size {size} bytes is outside 1 to {settings.max_bytes}")
    try:
        done = subprocess.run(
            stem_decode_args(source, out, settings),
            capture_output=True,
            stdin=subprocess.DEVNULL,
            timeout=DECODE_TIMEOUT_S,
            creationflags=NO_WINDOW,
        )
    except subprocess.TimeoutExpired as error:
        raise StemError(f"{source.name}: decoding took more than {DECODE_TIMEOUT_S} s") from error
    if done.returncode != 0 or not out.is_file():
        reason = done.stderr.decode("utf-8", "replace").strip()[-200:]
        raise StemError(f"{source.name}: not readable audio ({reason})")
    seconds = wav_seconds(out)
    if not 0 < seconds <= settings.max_seconds:
        out.unlink(missing_ok=True)
        raise StemError(
            f"{source.name}: {seconds:.1f} s is outside 0 to {settings.max_seconds:g} s"
        )
