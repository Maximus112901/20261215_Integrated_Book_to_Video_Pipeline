"""Snowdrift case -> a toon2d project folder, in the Tidewater style (spike, ADR 0029).

Narration comes from the episode spec, words and grids from the imported video pack. Run from
`video/`:  uv run python scripts/spikes/toon2d/snowdrift/make_project.py /tmp/snowdrift [puzzles]
Then in `engine/`: `t2d.py words PROJECT --from timings.json`, `plan`, `render`, `join`, `check`.
"""

import json
import sys
import tomllib
import wave
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro

sys.path.insert(0, str(Path(__file__).parents[1] / "tidewater"))
from make_project import (  # noqa: E402
    AUDIO_CONFIG,
    LINE_GAP_S,
    MODEL_FOLDER,
    PEAK_CEILING,
    trimmed,
    word_slots,
)

HERE = Path(__file__).parent
SPEC = HERE / "data" / "episode-spec.json"
PACK = HERE / "data" / "video-pack.json"
SEARCH_S = 12.0
FOUND_S = 1.5
# toon2d cast made by the character generator: the detective's spec in scripts/figgen/specs/ and
# one spec per suspect beside this file. Set FIGGEN_SPEC_DIRS to ./specs for every t2d.py step.
CAST = {
    "detective": "fg-auburn-curls-gen",
    "Conductor": "fg-snowdrift-conductor",
    "Cook": "fg-snowdrift-cook",
    "Violinist": "fg-snowdrift-violinist",
    "Colonel": "fg-snowdrift-colonel",
    "Porter": "fg-snowdrift-porter",
}
# Which carriage each puzzle is searched in, after its sub-theme.
ROOMS = [
    "dining",
    "dining",
    "lounge",
    "sleeper",
    "lounge",
    "lounge",
    "engine",
    "dining",
    "baggage",
    "engine",
]


def actor(role, x, y=1740, **fields):
    entry = {
        "id": role.lower(),
        "type": CAST[role],
        "x": x,
        "y": y,
        "scale": 1.0,
        "expr": "neutral",
        "pose": "stand",
    }
    entry.update(fields)
    return entry


def main(project: str, puzzle_limit: int = 1) -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    voice = tomllib.loads(AUDIO_CONFIG.read_text(encoding="utf-8"))["voice"]
    kokoro = Kokoro(
        str(MODEL_FOLDER / voice["model_file"]), str(MODEL_FOLDER / voice["voices_file"])
    )
    out = Path(project)
    out.mkdir(parents=True, exist_ok=True)

    pieces, timings, script = [], [], []
    state = {"cursor": 0.0, "rate": 24000}

    def say(text: str, pause: float = 0.0) -> tuple[int, float]:
        """Voice one line; returns its first word index and the time it ends."""
        samples, rate = kokoro.create(
            text, voice=voice["voice"], speed=voice["speed"], lang=voice["lang"]
        )
        samples = trimmed(np.asarray(samples, dtype=np.float32), rate)
        first, start = len(timings), state["cursor"]
        duration = len(samples) / rate
        timings.extend(word_slots(text, start, duration))
        gap = LINE_GAP_S + pause
        pieces.extend([samples, np.zeros(int(gap * rate), dtype=np.float32)])
        state.update(cursor=start + duration + gap, rate=rate)
        script.append(text)
        return first, start + duration

    board, puzzles = [], {}
    detective = actor("detective", 560, face=-0.2)

    opening = [say(text)[0] for text in OPENING]
    board.append(
        {
            "id": "open",
            "start_word": opening[0],
            "set": "train_car",
            "set_args": {"room": "lounge"},
            "mood": "interior",
            "cast": [detective],
            "keys": [
                {"w": opening[0], "frame": [540, 1300, 1000]},
                {"w": opening[1], "frame": "detective"},
                {"w": opening[2], "frame": "detective:face"},
            ],
            "acts": [{"w": opening[1], "who": "detective", "pose": "point"}],
        }
    )

    names = ["Conductor", "Cook", "Violinist", "Colonel", "Porter"]
    meet = [say(text)[0] for text in SUSPECT_LINES]
    board.append(
        {
            "id": "suspects",
            "start_word": meet[0],
            "set": "train_car",
            "set_args": {"room": "lounge"},
            "mood": "interior",
            "cast": [actor(name, 100 + 230 * i, 1700) for i, name in enumerate(names)],
            "keys": [{"w": meet[0], "frame": "all"}, {"w": meet[1], "frame": "all"}],
            "acts": [],
        }
    )

    for number, round_ in enumerate(spec["rounds"][:puzzle_limit], start=1):
        data = pack["puzzles"][number - 1]
        grid = next(item for item in data["grids"] if item["grid_id"] == round_["grid_id"])
        puzzles[str(number)] = grid
        intro, _ = say(round_["lines"]["intro"])
        keys, found, acts = [{"w": intro, "frame": [540, 1350, 1000]}], [], []
        for index, spot in enumerate(round_["spotlights"]):
            first, end = say(spot["lines"]["prompt"], SEARCH_S + FOUND_S)
            keys.append({"w": first, "frame": [540, 1350, 1000] if index % 2 else "detective"})
            found.append({"word": spot["word"], "at": round(end + SEARCH_S, 3)})
            idle = ("think", "hips", "shrug")[index % 3]
            acts.append({"w": first, "who": "detective", "pose": idle, "expr": "neutral"})
        evidence, _ = say(" ".join(round_["evidence"]), 0.8)
        keys.append({"w": evidence, "frame": "detective:face"})
        board.append(
            {
                "id": f"puzzle{number}",
                "start_word": intro,
                "set": "train_car",
                "set_args": {"room": ROOMS[number - 1]},
                "mood": "interior",
                "cast": [dict(detective, x=520)],
                "shift": 0.24,
                "keys": keys,
                "acts": [
                    *acts,
                    {"w": evidence, "who": "detective", "pose": "point", "expr": "smug"},
                ],
                "grid": {"puzzle": str(number), "title": f"Puzzle {number} of 10", "found": found},
            }
        )

    audio = np.concatenate(pieces)
    peak = float(np.max(np.abs(audio)))
    if peak > PEAK_CEILING:
        audio *= PEAK_CEILING / peak
    with wave.open(str(out / "voice.wav"), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(state["rate"])
        handle.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    (out / "script.txt").write_text("\n".join(script) + "\n", encoding="utf-8")
    (out / "timings.json").write_text(json.dumps(timings, indent=1), encoding="utf-8")
    (out / "storyboard.json").write_text(
        json.dumps(
            {
                "title": "Snowdrift Express",
                "fps": 30,
                "end_pad": 1.0,
                "lowercase": False,
                "puzzles": puzzles,
                "scenes": board,
            },
            indent=1,
        ),
        encoding="utf-8",
    )
    print(f"{len(script)} lines, {len(audio) / state['rate']:.1f} s of audio -> {out}")


# The approved-for-draft opening lines, word for word as the standard draft speaks them.
OPENING = [
    "Who's dead on the night train?",
    "Stay with me, and you'll name the killer before I do.",
    "I'm Auburn Curls, and snow I can forgive, but a fib, never.",
    "Ten puzzles, a few little games, two hints and then the answer.",
    "Every clue you need will be on this screen.",
]
SUSPECT_LINES = [
    (
        "Our suspects are the Conductor, the Cook, the Violinist, the Colonel and the Porter. "
        "Not one of them looks guilty."
    ),
    "We've got five cars: Engine Cab, Dining Car, Lounge Car, Sleeper Car and Baggage Car.",
    "Each person was in a different one, carrying a Lantern, Scarf, Poker, Cane or Tea Tray.",
]

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1)
