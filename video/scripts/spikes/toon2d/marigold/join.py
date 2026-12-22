"""Join the cold open to the main video, and shift its captions and chapters to match (spike).

Run from `video/`:  uv run python scripts/spikes/toon2d/marigold/join.py PROJECT COLD.mp4 OUT
"""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

TIMESTAMP = re.compile(r"(\d\d):(\d\d):(\d\d),(\d\d\d)")


def length_s(path: Path) -> float:
    """ffmpeg prints the length of its input; ffprobe is not needed for one number."""
    ffmpeg = os.environ.get("TOON2D_FFMPEG", "ffmpeg")
    report = subprocess.run([ffmpeg, "-i", str(path)], capture_output=True, text=True).stderr
    found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", report)
    if not found:
        raise SystemExit(f"cannot read the length of {path}")
    hours, minutes, seconds = found.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def shifted(srt: str, offset: float) -> str:
    def move(found: re.Match) -> str:
        hours, minutes, seconds, millis = map(int, found.groups())
        total = round((hours * 3600 + minutes * 60 + seconds + offset) * 1000) + millis
        return (
            f"{total // 3600000:02d}:{total // 60000 % 60:02d}:"
            f"{total // 1000 % 60:02d},{total % 1000:03d}"
        )

    return TIMESTAMP.sub(move, srt)


def renumbered(*parts: str) -> str:
    """Several SRT texts as one, its entries numbered from 1."""
    entries = [block for part in parts for block in part.strip().split("\n\n")]
    return "".join(
        f"{number}\n{block.split(chr(10), 1)[1]}\n\n" for number, block in enumerate(entries, 1)
    )


def main(project: str, cold: str, out: str) -> None:
    source, target = Path(project), Path(out)
    target.mkdir(parents=True, exist_ok=True)
    video = target / "marigold.mp4"
    subprocess.run(
        [
            os.environ.get("TOON2D_FFMPEG", "ffmpeg"), "-v", "error", "-y",
            "-i", cold, "-i", str(source / "final.mp4"),
            "-filter_complex",
            "[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];"
            "[1:a]aresample=48000,aformat=channel_layouts=stereo[a1];"
            "[0:v][a0][1:v][a1]concat=n=2:v=1:a=1[v][a]",
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", str(video),
        ],
        check=True,
    )  # fmt: skip
    offset = length_s(Path(cold))
    captions = (source / "captions.en.srt").read_text(encoding="utf-8")
    opening = Path(cold).with_suffix(".en.srt").read_text(encoding="utf-8")
    (target / "marigold.en.srt").write_text(
        renumbered(opening, shifted(captions, offset)), encoding="utf-8"
    )
    chapters = [[0.0, "A watch stops"]]
    chapters += [
        [at + offset, title]
        for at, title in json.loads((source / "chapters.json").read_text(encoding="utf-8"))
    ]
    lines = [f"{int(at) // 60}:{int(at) % 60:02d} {title}" for at, title in chapters]
    (target / "chapters.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{length_s(video):.1f} s -> {video}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
