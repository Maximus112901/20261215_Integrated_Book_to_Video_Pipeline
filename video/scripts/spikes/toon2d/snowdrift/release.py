"""Put the Snowdrift release kit together: cold open + main video, captions, chapters, texts and a
thumbnail draft (spike, ADR 0029). It uploads nothing and clears nothing: upload.md lists what
only the owner can do.

Run from `video/` with the toon2d virtualenv, after `toon2d.scenes`:
    work/t2d-venv/bin/python scripts/spikes/toon2d/snowdrift/release.py PROJECT COLD.mp4 OUT
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "engine"))
import coldopen  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from toon2d import render  # noqa: E402
from toon2d.text import FONT_PATH  # noqa: E402

NAME = "snowdrift-case-001"
# Loudness of the main video, so the quiet cold open does not jump into it.
COLD_LOUDNESS = "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
TITLES = (
    "Can You Solve This Murder? | Tricky Night Train Mystery",
    "Five Suspects, One Night Train | Tricky Murder Puzzle",
    "Snowed In With a Killer | Tricky Word Search Mystery",
)
MUSIC = (
    "Silent Partner - Calm",
    "Musics For everyday - Calm ambient music",
    "Yung Logos - Mysterious Strange Things",
)


def join(cold: Path, main: Path, out: Path) -> None:
    graph = (
        f"[0:a]{COLD_LOUDNESS}[a0];[1:a]aresample=48000[a1];"
        "[0:v]setsar=1[v0];[1:v]setsar=1[v1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][joined];"
        "[joined]alimiter=limit=0.7:level=disabled[a]"
    )
    command = [
        os.environ.get("TOON2D_FFMPEG", "ffmpeg"), "-v", "error", "-y", "-i", str(cold),
        "-i", str(main), "-filter_complex", graph, "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    subprocess.run(command, check=True)


def stamp(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def seconds_of(text: str) -> float:
    hours, minutes, rest = text.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest.replace(",", "."))


def captions(main_srt: str, block: dict, offset: float) -> str:
    """The cold open's typed lines, then the narration moved later by the cold open's length."""
    cues = []
    starts = list(coldopen.LINE_AT)
    ends = [*starts[1:], coldopen.QUESTION]
    for start, end, line in zip(starts, ends, block["lines"], strict=True):
        cues.append((start, min(end, start + 3.4), line["text"]))
    cues.append((coldopen.QUESTION, offset, block["detective_line"]))
    for part in main_srt.strip().split("\n\n"):
        _number, times, *text = part.split("\n")
        start, end = (seconds_of(value) + offset for value in times.split(" --> "))
        cues.append((start, end, "\n".join(text)))
    return "".join(
        f"{i}\n{stamp(start)} --> {stamp(end)}\n{text}\n\n"
        for i, (start, end, text) in enumerate(cues, 1)
    )


def chapters(plan: dict, offset: float, length: float) -> list[str]:
    """YouTube's rules: the first at 0:00, at least three, none shorter than 10 s."""
    marks = [(0.0, "Cold open"), (offset, "The case")]
    for scene in plan["scenes"]:
        name = scene["id"]
        start = scene["t0"] + offset
        if re.fullmatch(r"puzzle\d+", name):
            marks.append((start, f"Puzzle {name.removeprefix('puzzle')}"))
        elif name == "vote":
            marks.append((start, "Your vote"))
        elif name == "solve":
            marks.append((start, "The solution"))
    ends = [start for start, _ in marks[1:]] + [length]
    short = [label for (start, label), end in zip(marks, ends, strict=True) if end - start < 10]
    if short:
        raise ValueError(f"chapters shorter than 10 s: {short}")
    return [f"{int(start) // 60}:{int(start) % 60:02} {label}" for start, label in marks]


def thumbnail(project: Path, plan: dict, out: Path) -> None:
    """The five suspects with no caption, and a question. It points at nobody."""
    bare = out / "thumbnail-project"
    shutil.copytree(
        project,
        bare,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("scenes", "*stills", "*.mp4", "*.wav"),
    )
    (bare / "plan.json").write_text(json.dumps({**plan, "captions": []}), encoding="utf-8")
    scene = next(item for item in plan["scenes"] if item["id"] == "suspects")
    still = render.stills(str(bare), [scene["t1"] - 0.2], str(out / "thumbnail-stills"))[0]
    # Cropped so that no object at the edge of the set can point at a weapon.
    full = Image.open(still).convert("RGB").resize((1280, 720))
    picture = full.crop((60, 34, 1220, 686)).resize((1280, 720))
    draw = ImageDraw.Draw(picture)
    for text, size, y in (("WHO DID IT?", 124, 600), ("5 suspects. 1 night train.", 46, 684)):
        draw.text(
            (640, y), text, font=ImageFont.truetype(FONT_PATH, size), anchor="mm",
            fill="#fff3d6", stroke_width=10, stroke_fill="#2b1d2f",
        )  # fmt: skip
    picture.save(out / f"{NAME}-thumbnail.png")


def upload_notes(marks: list[str]) -> str:
    titles = "\n".join(f"{letter}. {title}" for letter, title in zip("ABC", TITLES, strict=True))
    lines = "\n".join(marks)
    music = "\n".join(MUSIC)
    return f"""# Snowdrift case 1: upload kit

**NOT CLEARED FOR UPLOAD.** Do every step under "Before you upload" first.

## Titles (pick one)

{titles}

Borrowed pieces (packaging procedure): swipe row 9, title shape; row 1, detective framing.

## Description

A passenger is dead. The train is stuck.

Five suspects, five train cars and five things they carried. Solve ten word searches, collect the
hidden clue in each, and name the killer before Auburn Curls does.

{lines}

Narration uses a synthetic voice. Object art was made with an AI image tool.

Music:
{music}

## Pinned comment

Who did you name before the solution? No spoilers in replies, please.

## Before you upload

1. Watch and listen to the whole video.
2. Approve or change: the narration spec (`data/episode-spec.json`, including the solving and cold
   open lines) and the cold open sheet (`book/designs/snowdrift-two/cold_open/case-1.md`).
3. Approve the likeness of the cast used here. It has no record.
4. Add the real-names list for the book and check the names against it.
5. Check that the thumbnail draft is what you want.
6. Answer YouTube's altered or synthetic content question.
7. Audience: not made for kids.
"""


def main(project: str, cold: str, out: str) -> None:
    project_dir, out_dir = Path(project), Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = json.loads((project_dir / "plan.json").read_text(encoding="utf-8"))
    spec = json.loads((HERE / "data" / "episode-spec.json").read_text(encoding="utf-8"))
    offset = coldopen.LENGTH_S
    join(Path(cold), project_dir / "final.mp4", out_dir / f"{NAME}.mp4")
    srt = (project_dir / "captions.en.srt").read_text(encoding="utf-8")
    text = captions(srt, spec["pov_cold_open"], offset)
    (out_dir / f"{NAME}.en.srt").write_text(text, encoding="utf-8")
    marks = chapters(plan, offset, offset + plan["scenes"][-1]["t1"])
    (out_dir / "upload.md").write_text(upload_notes(marks), encoding="utf-8")
    thumbnail(project_dir, plan, out_dir)


if __name__ == "__main__":
    main(*sys.argv[1:4])
