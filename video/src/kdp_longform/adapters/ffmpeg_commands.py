"""ffmpeg argument lists as pure functions, so tests can compare them to golden lists.

Every segment is encoded with the same settings. The concat demuxer then joins them with
`-c copy`, which needs identical streams in every file (ADR 0001).
"""

import re
from collections.abc import Sequence
from pathlib import Path

from kdp_longform.domain.narration import db_to_linear
from kdp_longform.domain.settings import (
    AudioOutputSettings,
    LoudnessSettings,
    RenderSettings,
    StageSettings,
)

# The matrix and range are set explicitly so both engines can later match (ADR 0007, rule 4).
COLOR_FILTER = "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"


def _encode_tail(stage: StageSettings, render: RenderSettings, output: Path) -> list[str]:
    """The video options every clip shares, so the concat demuxer can copy them."""
    return [
        "-an",
        "-vf", COLOR_FILTER,
        "-c:v", "libx264", "-preset", render.x264_preset, "-crf", str(render.x264_crf),
        "-g", str(stage.fps * 2), "-bf", "2",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-color_range", "tv",
        "-movflags", "+faststart",
        str(output),
    ]  # fmt: skip


def encode_segment_args(
    stage: StageSettings, render: RenderSettings, output: Path, ffmpeg: str = "ffmpeg"
) -> list[str]:
    """Read raw RGB frames from stdin and write one H.264 clip with no audio."""
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{stage.width}x{stage.height}", "-r", str(stage.fps), "-i", "-",
        *_encode_tail(stage, render, output),
    ]  # fmt: skip


def transcode_clip_args(
    stage: StageSettings,
    render: RenderSettings,
    source: Path,
    output: Path,
    frames: int,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    """Re-encode a clip from the other engine with the settings of every Pillow clip.

    `-frames:v` cuts the clip to the planned frame count, so the join never drifts.
    """
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source), "-r", str(stage.fps), "-frames:v", str(frames),
        *_encode_tail(stage, render, output),
    ]  # fmt: skip


def first_frame_png_args(source: Path, output: Path, ffmpeg: str = "ffmpeg") -> list[str]:
    """Save the first frame of a clip as a PNG."""
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(source), "-frames:v", "1", str(output),
    ]  # fmt: skip


def cut_scene_args(
    stage: StageSettings,
    render: RenderSettings,
    video: Path,
    output: Path,
    first_frame: int,
    frames: int,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    """Cut a span of the finished video, picture and sound. It encodes again, because a stream
    copy can only start on a keyframe. The seek is half a frame early, so no rounding can drop
    the first frame."""
    start = max(0.0, (first_frame - 0.5) / stage.fps)
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.6f}", "-i", str(video),
        "-t", f"{frames / stage.fps:.6f}", "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", render.x264_preset, "-crf", str(render.x264_crf),
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart",
        str(output),
    ]  # fmt: skip


def concat_list_text(clips: Sequence[Path]) -> str:
    """The concat demuxer list. Forward slashes and escaped quotes keep Windows paths safe."""
    lines = []
    for clip in clips:
        path = clip.resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{path}'")
    return "\n".join(lines) + "\n"


def concat_args(list_file: Path, output: Path, ffmpeg: str = "ffmpeg") -> list[str]:
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_file),
        "-c", "copy", "-movflags", "+faststart",
        str(output),
    ]  # fmt: skip


def voice_chain(loudness: LoudnessSettings, voice_lufs: float, makeup_db: float) -> str:
    """A peak compressor on the voice stem, then make-up gain so the voice keeps its level
    against the bed and foley. The threshold follows the voice's measured loudness."""
    threshold = round(db_to_linear(voice_lufs + loudness.voice_threshold_lu), 6)
    return (
        f"acompressor=threshold={threshold}:ratio={loudness.voice_ratio}"
        f":attack={loudness.voice_attack_ms}:release={loudness.voice_release_ms}"
        f":knee=2:detection=peak,volume={makeup_db:.2f}dB"
    )


def master_graph(
    loudness: LoudnessSettings,
    output: AudioOutputSettings,
    voice: str,
    gain_db: float,
    *,
    limit: bool = True,
) -> str:
    """Input 0 is the voice stem, input 1 the bed with foley. `voice` is `voice_chain(...)`,
    or "anull" when nobody speaks. The limiter runs at `limiter_rate`, so peaks between
    samples are caught before the output rate."""
    tail = ""
    if limit:
        ceiling = round(db_to_linear(loudness.true_peak_db - loudness.limiter_margin_db), 6)
        tail = (
            f",aresample={loudness.limiter_rate}"
            f",alimiter=limit={ceiling}:attack=1:release=60:level=disabled"
        )
    return (
        f"[0:a]{voice}[voice];[voice][1:a]amix=inputs=2:normalize=0"
        f",volume={gain_db:.2f}dB{tail},aresample={output.sample_rate}"
    )


def measure_args(inputs: Sequence[Path], graph: str, ffmpeg: str = "ffmpeg") -> list[str]:
    """Run `graph` and measure the result with ebur128 (BS.1770 loudness and true peak)."""
    sources = [arg for path in inputs for arg in ("-i", str(path))]
    flag = "-filter_complex" if len(inputs) > 1 else "-af"
    return [
        ffmpeg, "-hide_banner", "-nostats", *sources,
        flag, f"{graph},ebur128=peak=true", "-f", "null", "-",
    ]  # fmt: skip


def master_args(
    voice: Path,
    rest: Path,
    graph: str,
    output: AudioOutputSettings,
    out: Path,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    """Write the master WAV and measure it in the same pass: ebur128 passes audio through."""
    return [
        ffmpeg, "-y", "-hide_banner", "-nostats", "-i", str(voice), "-i", str(rest),
        "-filter_complex", f"{graph},ebur128=peak=true",
        "-ac", str(output.channels), "-c:a", "pcm_s16le", str(out),
    ]  # fmt: skip


def mux_args(
    video: Path, master: Path, output: AudioOutputSettings, out: Path, ffmpeg: str = "ffmpeg"
) -> list[str]:
    """Encode AAC-LC [45] and copy the video stream unchanged."""
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i", str(master),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
        "-c:a", "aac", "-aac_coder", output.aac_coder, "-b:a", output.bitrate,
        "-ar", str(output.sample_rate),
        "-movflags", "+faststart", str(out),
    ]  # fmt: skip


def ebur128_args(media: Path, ffmpeg: str = "ffmpeg") -> list[str]:
    return [
        ffmpeg, "-hide_banner", "-nostats", "-i", str(media),
        "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-",
    ]  # fmt: skip


def parse_ebur128(stderr: str) -> tuple[str, float, float]:
    """The summary block, integrated loudness (LUFS) and true peak (dBFS)."""
    at = stderr.rfind("Summary:")
    if at < 0:
        raise ValueError("ebur128 printed no summary")
    summary = stderr[at:]
    integrated = re.search(r"I:\s+(-?\d+(?:\.\d+)?) LUFS", summary)
    peak = re.search(r"Peak:\s+(-?(?:\d+(?:\.\d+)?|inf)) dBFS", summary)
    if integrated is None or peak is None:
        raise ValueError("ebur128 summary lacks I or Peak")
    lines = []
    for line in summary.splitlines():
        if line.startswith(("[", "size=")):  # ffmpeg's own status lines after the summary
            break
        lines.append(line.strip())
    return "\n".join(lines).strip() + "\n", float(integrated.group(1)), float(peak.group(1))


def stretch_args(
    source: Path,
    out: Path,
    tempo: float,
    pitch_semitones: float,
    sample_rate: int,
    ffmpeg: str = "ffmpeg",
) -> list[str]:
    """Change the speed and the pitch of a mono WAV apart from each other (rubberband)."""
    ratio = 2 ** (pitch_semitones / 12)
    return [
        ffmpeg, "-y", "-nostdin", "-hide_banner", "-loglevel", "error", "-i", str(source),
        "-af", f"rubberband=tempo={tempo:.4f}:pitch={ratio:.6f}",
        "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(out),
    ]  # fmt: skip


def decode_args(source: Path, out: Path, sample_rate: int, ffmpeg: str = "ffmpeg") -> list[str]:
    """Decode any audio file to mono 16-bit PCM WAV at the mix rate (`import-audio`)."""
    return [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
        "-vn", "-ac", "1", "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(out),
    ]  # fmt: skip
