"""Story JSON (from claude.ai) -> a toon2d project folder: Kokoro voice, exact word timings, storyboard.

Spike code (ADR 0029): it is not part of `kdp_longform` and reads no video pack. Run from `video/`:

    uv run python scripts/spikes/toon2d/tidewater/make_project.py \
        scripts/spikes/toon2d/tidewater/story.json /tmp/tidewater

Then, in `scripts/spikes/toon2d/engine/` with the toon2d virtualenv: `t2d.py words PROJECT --from
timings.json`, `plan`, `render` (repeat until DONE), `join`, `check`.
"""

import json
import re
import sys
import tomllib
import wave
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro
from puzzle import check as check_grid
from puzzle import make_grid
import story_v2

AUDIO_CONFIG = Path("config/audio.toml")
MODEL_FOLDER = Path("input/models/kokoro")
LINE_GAP_S = 0.35
VOTE_PAUSE_S = 10.0  # the channel's guess pause (AGENTS.md: reveal after a ten second pause)
VOTE_LINE_ID = "n22"
REVEAL_BEFORE_ID = "n26"  # the story's reveal_line is spoken just before the closing line
SILENCE_FLOOR = 0.01
EDGE_KEEP_S = 0.02
WORD_FILL = 0.92  # a word's caption ends a little before the next begins
PEAK_CEILING = 0.7

# scene id -> (set, mood, first narration id, last narration id)
SCENES = [
    ("open", "shop_counter", "dawn", "n01", "n04"),
    ("suspects", "kitchen", "interior", "n05", "n08"),
    ("clue1", "shop_counter", "day", "n09", "n13"),
    ("clue2", "kitchen", "interior", "n14", "n16"),
    ("clue3", "street", "night", "n17", "n19"),
    ("lineup", "shop_counter", "golden", "n20", "n21"),
    ("vote", "kitchen", "interior", "n22", "n22"),
    ("reveal", "ship_deck", "golden", "n23", "reveal"),
    ("finale", "shop_counter", "golden", "n26", "n26"),
]


def trimmed(samples: np.ndarray, rate: int) -> np.ndarray:
    loud = np.flatnonzero(np.abs(samples) > SILENCE_FLOOR)
    if loud.size == 0:
        return samples
    keep = int(EDGE_KEEP_S * rate)
    return samples[max(0, loud[0] - keep) : loud[-1] + keep]


def word_slots(text: str, start: float, duration: float) -> list[dict]:
    words = text.split()
    weights = [len(re.sub(r"\W", "", word)) + 2 for word in words]
    unit = duration / sum(weights)
    slots, cursor = [], start
    for word, weight in zip(words, weights, strict=True):
        slots.append(
            {"word": word, "start": round(cursor, 3), "end": round(cursor + weight * unit * WORD_FILL, 3)}
        )
        cursor += weight * unit
    return slots


def cast_entry(role: str, **fields) -> dict:
    # The project's own approved art: the purple detective rig and the modern suspect kit
    # (assets/rigs/kit, one head and body group per suspect, Delia recoloured blue).
    rigs = {
        "detective": {"folder": "auburn-curls"},
        "marla": {"kit": "kit", "body": "kit-b", "head": "kit-b"},
        "oscar": {"kit": "kit", "body": "kit-a", "head": "kit-a"},
        "delia": {"kit": "kit", "body": "kit-d", "head": "kit-d", "colour": "blue"},
    }
    entry = {"id": role, "type": "rig", "rig": rigs[role], "scale": 1.0, "expr": "neutral", "pose": "stand"}
    entry.update(fields)
    return entry


def build_storyboard(lines: list[dict], first_word: dict[str, int], story: dict, puzzle: dict) -> dict:
    def at(line_id: str, offset: int = 0) -> int:
        return first_word[line_id] + offset

    clues = {clue["answer_word"]: clue["text"] for clue in story["clues"]}

    def grid(clue_word: str, found_at: str) -> dict:
        """The grid card for a clue scene; earlier clues stay lit, this one lights at the answer line."""
        order = [clue["answer_word"] for clue in story["clues"]]
        found = [{"word": word, "w": 0} for word in order[: order.index(clue_word)]]
        found.append({"word": clue_word, "w": at(found_at)})
        return {"clue": clues[clue_word], "found": found}

    detective = cast_entry("detective", x=560, y=1760, z=0.9, scale=1.1, face=-0.2)
    three = [
        cast_entry("marla", x=300, y=1620, face=0.3, expr="scared"),
        cast_entry("oscar", x=560, y=1620, expr="laughing"),
        cast_entry("delia", x=820, y=1620, face=-0.3, expr="angry"),
    ]
    scenes = {
        "open": {
            "cast": [detective, cast_entry("marla", x=930, y=1300, z=1.6, scale=1.05, face=-0.4, shadow=False, expr="scared")],
            "keys": [
                {"w": at("n01"), "frame": [540, 1000, 1000]},
                {"w": at("n02"), "frame": "detective"},
                {"w": at("n03"), "frame": [540, 1000, 900]},
                {"w": at("n04"), "frame": "detective:face"},
            ],
            "acts": [{"w": at("n02", 4), "who": "detective", "expr": "shocked"}, {"w": at("n04"), "who": "detective", "pose": "hips", "expr": "smug"}],
        },
        "suspects": {
            "cast": three,
            "keys": [
                {"w": at("n05"), "frame": "all"},
                {"w": at("n06"), "frame": "marla:face"},
                {"w": at("n07"), "frame": "oscar:face"},
                {"w": at("n08"), "frame": "delia:face"},
            ],
            "acts": [],
        },
        "clue1": {
            "cast": [dict(detective, x=520)],
            "shift": 0.24,
            "grid": grid("FLOUR", "n12"),
            "keys": [
                {"w": at("n09"), "frame": [540, 1000, 1000]},
                {"w": at("n10"), "frame": [540, 1050, 800]},
                {"w": at("n11"), "frame": "detective"},
                {"w": at("n12"), "frame": "detective:face"},
                {"w": at("n13"), "frame": [540, 1000, 1000]},
            ],
            "acts": [{"w": at("n10"), "who": "detective", "pose": "point"}, {"w": at("n12"), "who": "detective", "pose": "shrug", "expr": "smug"}],
        },
        "clue2": {
            "cast": [dict(detective, x=520, y=1620, z=1.0)],
            "shift": 0.24,
            "grid": grid("ANCHOR", "n16"),
            "keys": [
                {"w": at("n14"), "frame": [540, 1000, 1000]},
                {"w": at("n15"), "frame": "detective"},
                {"w": at("n16"), "frame": "detective:face"},
            ],
            "acts": [{"w": at("n15"), "who": "detective", "pose": "point"}, {"w": at("n16"), "who": "detective", "pose": "stand", "expr": "shocked"}],
        },
        "clue3": {
            "cast": [dict(detective, x=520, y=1700, z=1.0)],
            "shift": 0.24,
            "grid": grid("LANTERN", "n19"),
            "keys": [
                {"w": at("n17"), "frame": [540, 1150, 1400]},
                {"w": at("n18"), "frame": "detective"},
                {"w": at("n19"), "frame": "detective:face"},
            ],
            "acts": [{"w": at("n19"), "who": "detective", "expr": "shocked"}],
        },
        "lineup": {
            "calm": True,
            "bloom": 0.7,
            "cast": [dict(entry, y=1760, z=0.9) for entry in three],
            "keys": [{"w": at("n20"), "frame": "all"}, {"w": at("n21"), "frame": "marla"}, {"w": at("n21", 8), "frame": "delia"}],
            "acts": [],
        },
        "vote": {
            "cast": three,
            "keys": [{"w": at("n22"), "frame": "all"}, {"w": at("n22", 6), "frame": [560, 1380, 1000]}],
            "acts": [],
        },
        "reveal": {
            "calm": True,
            "cast": [
                cast_entry("oscar", x=720, y=1700, z=1.0, face=-0.3, expr="smug"),
                cast_entry("detective", x=330, y=1700, z=1.0, face=0.3),
            ],
            "keys": [
                {"w": at("n23"), "frame": "all"},
                {"w": at("n24"), "frame": "oscar"},
                {"w": at("n25"), "frame": [540, 1200, 1000]},
                {"w": at("reveal"), "frame": "oscar:face"},
            ],
            "acts": [{"w": at("reveal", 5), "who": "oscar", "pose": "shrug", "expr": "laughing"}],
        },
        "finale": {
            "calm": True,
            "bloom": 0.8,
            "cast": [dict(detective, x=500, y=1760), cast_entry("marla", x=930, y=1300, z=1.6, scale=1.05, face=-0.4, shadow=False, expr="laughing")],
            "keys": [{"w": at("n26"), "frame": [540, 1000, 1000]}, {"w": at("n26", 6), "frame": "detective:face"}],
            "acts": [{"w": at("n26"), "who": "detective", "pose": "cheer", "expr": "laughing"}],
        },
    }
    board = []
    for scene_id, set_name, mood, first_id, _last_id in SCENES:
        board.append({"id": scene_id, "start_word": at(first_id), "set": set_name, "mood": mood, **scenes[scene_id]})
    return {"title": "Tidewater Crumb", "fps": 30, "end_pad": 1.0, "lowercase": False, "puzzle": puzzle, "scenes": board}


def main(story_path: str, project: str) -> None:
    story = json.loads(Path(story_path).read_text(encoding="utf-8"))
    lines = list(story["narration"])
    tagged = all("scene" in line for line in lines)  # the ChatGPT layout (story_v2); else the first draft
    if tagged:
        problems = story_v2.validate(story)
        if problems:
            raise SystemExit("story rejected:\n  " + "\n  ".join(problems))
    else:
        reveal = {"id": "reveal", "text": story["reveal_line"]}
        lines.insert(next(i for i, line in enumerate(lines) if line["id"] == REVEAL_BEFORE_ID), reveal)

    voice = tomllib.loads(AUDIO_CONFIG.read_text(encoding="utf-8"))["voice"]
    kokoro = Kokoro(str(MODEL_FOLDER / voice["model_file"]), str(MODEL_FOLDER / voice["voices_file"]))

    out_dir = Path(project)
    out_dir.mkdir(parents=True, exist_ok=True)
    pieces, timings, first_word, cursor, word_count, rate = [], [], {}, 0.0, 0, 24000
    line_words, line_end = {}, {}
    for line in lines:
        samples, rate = kokoro.create(line["text"], voice=voice["voice"], speed=voice["speed"], lang=voice["lang"])
        samples = trimmed(np.asarray(samples, dtype=np.float32), rate)
        duration = len(samples) / rate
        first_word[line["id"]] = word_count
        slots = word_slots(line["text"], cursor, duration)
        line_words[line["id"]] = len(slots)
        line_end[line["id"]] = cursor + duration
        timings += slots
        word_count += len(slots)
        pieces.append(samples)
        cursor += duration
        if tagged:
            pause = line.get("pause_after_s", story_v2.SEARCH_SECONDS if line.get("timer") else 0.0)
        else:
            pause = VOTE_PAUSE_S if line["id"] == VOTE_LINE_ID else 0.0
        gap = LINE_GAP_S + pause
        pieces.append(np.zeros(int(gap * rate), dtype=np.float32))
        cursor += gap

    audio = np.concatenate(pieces)
    peak = float(np.max(np.abs(audio)))
    if peak > PEAK_CEILING:  # scale, never clip: a clipped voice has a true peak above 0 dBTP after the mix
        audio *= PEAK_CEILING / peak
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(out_dir / "voice.wav"), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(pcm.tobytes())

    (out_dir / "script.txt").write_text("\n".join(line["text"] for line in lines) + "\n", encoding="utf-8")
    (out_dir / "timings.json").write_text(json.dumps(timings, indent=1), encoding="utf-8")
    puzzle = make_grid(story["words"])
    check_grid(puzzle)
    board = story_v2.build(story, first_word, line_words, line_end, puzzle) if tagged else build_storyboard(lines, first_word, story, puzzle)
    (out_dir / "storyboard.json").write_text(json.dumps(board, indent=1), encoding="utf-8")
    print(f"{len(lines)} lines, {word_count} words, {len(audio) / rate:.1f} s of audio -> {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
