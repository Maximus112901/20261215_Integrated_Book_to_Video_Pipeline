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
from cut_sprites import cut  # noqa: E402
from make_project import (  # noqa: E402
    AUDIO_CONFIG,
    LINE_GAP_S,
    MODEL_FOLDER,
    PEAK_CEILING,
    trimmed,
    word_slots,
)
from sounds import mix  # noqa: E402
from staging import (  # noqa: E402
    FOUND_S,
    SEARCH_S,
    Line,
    actor,
    dining_evidence,
    dining_search,
    opening,
    suspects,
)

from kdp_longform.infrastructure.config import load_audio_settings  # noqa: E402

HERE = Path(__file__).parent
SPEC = HERE / "data" / "episode-spec.json"
PACK = HERE / "data" / "video-pack.json"
DARK_S = 0.7  # a beat of darkness after the opening question, before anyone answers it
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


def unstaged_round(number, title, intro, prompts, evidence) -> dict:
    """Puzzles 2 to 10: the detective beside the grid, no action yet."""
    keys = [{"w": intro.first, "frame": [540, 1350, 1000]}]
    acts, found = [], []
    for index, (word, line) in enumerate(prompts):
        keys.append({"w": line.first, "frame": [540, 1350, 1000] if index % 2 else "detective"})
        found.append({"word": word, "at": round(line.end + SEARCH_S, 3)})
        idle = ("think", "hips", "shrug")[index % 3]
        acts.append({"w": line.first, "who": "detective", "pose": idle, "expr": "neutral"})
    keys.append({"w": evidence.first, "frame": "detective:face"})
    acts.append({"w": evidence.first, "who": "detective", "pose": "point", "expr": "smug"})
    return {
        "id": f"puzzle{number}",
        "start_word": intro.first,
        "set": "train_car",
        "set_args": {"room": ROOMS[number - 1]},
        "mood": "interior",
        "cast": [actor("detective", 520, face=-0.2)],
        "shift": 0.24,
        "keys": keys,
        "acts": acts,
        "grid": {"puzzle": str(number), "title": title, "found": found},
    }


def main(project: str, puzzle_limit: int = 1) -> None:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    voice = tomllib.loads(AUDIO_CONFIG.read_text(encoding="utf-8"))["voice"]
    kokoro = Kokoro(
        str(MODEL_FOLDER / voice["model_file"]), str(MODEL_FOLDER / voice["voices_file"])
    )
    out = Path(project)
    out.mkdir(parents=True, exist_ok=True)
    for message in cut(out / "sprites"):
        print(f"REFUSED, the code drawing is used: {message}")

    pieces, timings, script = [], [], []
    state = {"cursor": 0.0, "rate": 24000}

    def say(text: str, pause: float = 0.0) -> Line:
        """Voice one line, then keep `pause` seconds of silence after the usual gap."""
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
        spoken_spans.append((start, start + duration))
        script.append(text)
        return Line(first, timings[first:])

    board, puzzles, cues, spoken_spans = [], {}, [], []

    def stage(scene, **extra) -> None:
        board.append(scene.data(**extra))
        cues.extend(scene.cues)

    spoken = [say(text, DARK_S if i == 0 else 0.0) for i, text in enumerate(OPENING)]
    introduced = [say(text) for text in SUSPECT_LINES]
    for scene in opening(spoken, timings) + suspects(introduced, timings):
        stage(scene)

    for number, round_ in enumerate(spec["rounds"][:puzzle_limit], start=1):
        data = pack["puzzles"][number - 1]
        grid = next(item for item in data["grids"] if item["grid_id"] == round_["grid_id"])
        puzzles[str(number)] = grid
        title = f"Puzzle {number} of 10"
        intro = say(round_["lines"]["intro"])
        cues.append((intro.start, "page"))
        if number == 1:
            opening_end = intro.start
        prompts = [
            (spot["word"], say(spot["lines"]["prompt"], SEARCH_S + FOUND_S))
            for spot in round_["spotlights"]
        ]
        evidence = say(" ".join(round_["evidence"]), 0.8)
        for _, line in prompts:  # a clock tick for each second of the timer
            cues.extend((line.end + second, "clock") for second in range(int(SEARCH_S)))
        if number == 1:
            scene, found = dining_search(intro, prompts, timings)
            stage(scene, shift=0.24, grid={"puzzle": "1", "title": title, "found": found})
            stage(dining_evidence(evidence, timings))
        else:
            board.append(unstaged_round(number, title, intro, prompts, evidence))

    audio = mix(
        np.concatenate(pieces),
        state["rate"],
        cues,
        spoken_spans,
        opening_end,
        out / "audio",
        load_audio_settings(AUDIO_CONFIG),
    )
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
