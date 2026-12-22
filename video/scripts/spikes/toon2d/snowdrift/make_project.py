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
from stage_rounds import closing_scenes, evidence_scene, search_scene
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

from kdp_longform.application.captions import srt_text  # noqa: E402
from kdp_longform.domain.narration import Cue  # noqa: E402
from kdp_longform.infrastructure.config import load_audio_settings  # noqa: E402

HERE = Path(__file__).parent
SPEC = HERE / "data" / "episode-spec.json"
PACK = HERE / "data" / "video-pack.json"
DARK_S = 0.7  # a beat of darkness after the opening question, before anyone answers it
FOLEY_BOOST_DB = 5.0  # the config's effect levels are set for the main engine's quieter mix
FPS = 30
LETTER_S, LEFTOVER_LEAD_S = 0.09, 0.6  # keep equal to engine/toon2d/packcard.py
PAUSE_S = 0.18  # a gap this long inside a line closes the mouth
LOUD_ENOUGH = 0.02


def speech_parts(samples: np.ndarray, rate: int) -> list[tuple[float, float]]:
    """The stretches of a line that have sound, so a mouth moves only then."""
    loud = np.flatnonzero(np.abs(samples) > LOUD_ENOUGH)
    if loud.size == 0:
        return []
    breaks = np.flatnonzero(np.diff(loud) > int(PAUSE_S * rate))
    starts = np.concatenate(([loud[0]], loud[breaks + 1]))
    ends = np.concatenate((loud[breaks], [loud[-1]]))
    return [(float(a) / rate, float(b) / rate) for a, b in zip(starts, ends, strict=True)]


def lip_sync(board: list[dict], timings: list[dict], mouth: list[tuple[float, float]]) -> None:
    """Replace every scene's talk marks with the detective's true speech."""

    def mark(at: float, talking: bool) -> dict:
        word = max((i for i, slot in enumerate(timings) if slot["start"] <= at), default=0)
        delay = round(max(0.0, at - timings[word]["start"]), 3)
        return {"w": word, "delay": delay, "who": "detective", "talk": talking}

    marks = [
        mark(at, talking) for start, end in mouth for at, talking in ((start, True), (end, False))
    ]
    for scene in board:
        acts = [
            {key: value for key, value in act.items() if key != "talk"} for act in scene["acts"]
        ]
        scene["acts"] = acts + marks


REVEAL_LEAD_S = 1.0  # after the last word is found, before the hidden letters light
REVEAL_S = 3.6  # other words, then the clue letters one by one
BOARD_S = 2.6  # the new mark stays on screen before the next puzzle
SOLVE_PAUSE_S = 0.9
WHO_PAUSE_S = 3.0
VOTE_PAUSE_S = 10.0

# The board rows that each solving step changes. Every place and item comes from the pack's clues;
# only what follows from them (the rows cleared, the items left) is listed here.
SOLVE_MARKS = [
    [],
    [],
    [("Conductor", "clear", "")],
    [("Cook", "clear", "")],
    [
        ("Violinist", "item", "Scarf / Tray"),
        ("Porter", "item", "Scarf / Tray"),
        ("Violinist", "clear", ""),
        ("Porter", "clear", ""),
    ],
    [],
    [("Colonel", "culprit", "")],
]


def talk_scene(name: str, lines: list[Line], poses: list[str], card: dict) -> dict:
    # The detective beside the board while she speaks.
    acts, keys = [], []
    for index, (line, pose) in enumerate(zip(lines, poses, strict=True)):
        keys.append({"w": line.first, "frame": [540, 1350, 1000 if index % 2 else 920]})
        acts.append(
            {"w": line.first, "who": "detective", "pose": pose, "expr": "sly", "talk": True}
        )
    return {
        "id": name,
        "start_word": lines[0].first,
        "set": "train_car",
        "set_args": {"room": "lounge"},
        "mood": "interior",
        "cast": [actor("detective", 520, face=-0.2)],
        "shift": 0.24,
        "keys": keys,
        "acts": acts,
        "grid": {"board": card},
    }


def clue_marks(fact: str, names: list[str], at: float) -> list[dict]:
    # One pack clue as board marks.
    if fact in ("at", "carried"):
        kind = "car" if fact == "at" else "item"
        return [{"at": at, "who": names[0], "kind": kind, "text": names[1]}]
    return [{"at": at, "kind": fact, "text": names[0]}]


def main(project: str, puzzle_limit: int = 10) -> None:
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
        # Whole frames for each line, so a scene keeps its timing wherever an edit moves it.
        frame = rate // FPS
        length = -(-(len(samples) + int((LINE_GAP_S + pause) * rate)) // frame) * frame
        pieces.extend([samples, np.zeros(length - len(samples), dtype=np.float32)])
        state.update(cursor=start + length / rate, rate=rate)
        spoken_spans.append((start, start + duration))
        mouth.extend((start + a, start + b) for a, b in speech_parts(samples, rate))
        script.append(text)
        return Line(first, timings[first:])

    board, puzzles, cues, spoken_spans, mouth = [], {}, [], [], []

    def stage(scene, **extra) -> None:
        board.append(scene.data(**extra))
        cues.extend(scene.cues)

    spoken = [say(text, DARK_S if i == 0 else 0.0) for i, text in enumerate(OPENING)]
    introduced = [say(text) for text in SUSPECT_LINES]
    for scene in opening(spoken, timings) + suspects(introduced, timings):
        stage(scene)

    case = pack["story"]["cases"][0]["value"]
    marks: list[dict] = []

    def board_card(at: float, title: str = "Auburn's board") -> dict:
        return {"from": at, "title": title, "suspects": case["suspects"], "marks": marks}

    for number, round_ in enumerate(spec["rounds"][:puzzle_limit], start=1):
        data = pack["puzzles"][number - 1]
        grid = next(item for item in data["grids"] if item["grid_id"] == round_["grid_id"])
        puzzles[str(number)] = grid
        title = f"Puzzle {number} of 10"
        intro = say(round_["lines"]["intro"])
        cues.append((intro.start, "page"))
        if number == 1:
            opening_end = intro.start
        prompts = []
        for index, spot in enumerate(round_["spotlights"]):
            last = index == len(round_["spotlights"]) - 1
            extra = REVEAL_LEAD_S + REVEAL_S if last else 0.0
            line = say(spot["lines"]["prompt"], SEARCH_S + FOUND_S + extra)
            prompts.append((spot["word"], line))
        reveal = {
            "at": round(prompts[-1][1].end + SEARCH_S + REVEAL_LEAD_S, 3),
            "text": data["clue"],
        }
        letters = sum(char.isalpha() for char in data["clue"])
        cues.extend(
            (reveal["at"] + LEFTOVER_LEAD_S + index * LETTER_S, "tick")
            for index in range(0, letters, 4)
        )
        reading = say(data["clue"], 0.3)
        evidence = say(" ".join(round_["evidence"]), BOARD_S)
        board_at = round(evidence.end + 0.2, 3)
        clue = case["clues"][number - 1]
        marks = marks + clue_marks(clue["fact"], clue["names"], board_at + 0.5)
        cues.extend([(evidence.start, "page"), (board_at, "page"), (board_at + 0.5, "tick")])
        for _, line in prompts:
            cues.extend([(line.end + SEARCH_S, "chime"), (line.end + SEARCH_S + 0.05, "tick")])
        for _, line in prompts:  # a clock tick for each second of the timer
            cues.extend((line.end + second, "clock") for second in range(int(SEARCH_S)))
        if number == 1:
            scene, found = dining_search(intro, prompts, timings)
            scene.says(reading)
            scene.act(reading.start, "detective", pose="think", expr="sly")
            card = {"puzzle": "1", "title": title, "found": found, "reveal": reveal}
            stage(scene, shift=0.24, grid=card)
            stage(dining_evidence(evidence, timings), grid={"board": board_card(board_at)})
        else:
            scene, found = search_scene(number, intro, prompts, reading, timings)
            card = {"puzzle": str(number), "title": title, "found": found, "reveal": reveal}
            stage(scene, shift=0.24, grid=card)
            stage(evidence_scene(number, evidence, timings), grid={"board": board_card(board_at)})
        if number == spec["hunch"]["after_puzzle"] and puzzle_limit == 10:
            check = [say(text) for text in spec["acts"]["checks"][0]["lines"]]
            board.append(talk_scene("hunch", check, ["think", "point"], board_card(check[0].start)))

    if puzzle_limit == 10:
        turn = [say(text, VOTE_PAUSE_S) for text in spec["acts"]["your_turn"]]
        cues.extend((turn[0].end + second, "clock") for second in range(int(VOTE_PAUSE_S)))
        board.append(talk_scene("vote", turn, ["point"], board_card(turn[0].start)))
        steps = []
        for index, text in enumerate(spec["acts"]["reveal"]):
            pause = WHO_PAUSE_S if index == len(SOLVE_MARKS) - 2 else SOLVE_PAUSE_S
            line = say(text, pause)
            steps.append(line)
            for who, kind, value in SOLVE_MARKS[index]:
                at = round(line.start + (line.end - line.start) * 0.7, 3)
                marks.append({"at": at, "who": who, "kind": kind, "text": value})
                cues.append((at, "thud" if kind == "culprit" else "tick"))
        poses = ["point", "think", "point", "point", "shrug", "think", "point"]
        board.append(
            talk_scene("solve", steps, poses, board_card(steps[0].start, "Let's solve it"))
        )
        verdict = say(spec["lines"]["verdict"], 1.6)
        teaser = say(spec["lines"]["teaser_close"], 0.5)
        outro = say(spec["lines"]["outro"], 2.5)
        cues.extend([(verdict.start, "page"), (teaser.start, "page")])
        for scene in closing_scenes(verdict, teaser, outro, timings):
            stage(scene)
    # paper for each new board screen, then every mouth follows the voice
    cues.extend(
        (entry["grid"]["board"]["from"], "page")
        for entry in board
        if entry["id"] in ("hunch", "vote", "solve")
    )
    lip_sync(board, timings, mouth)

    audio = mix(
        np.concatenate(pieces),
        state["rate"],
        cues,
        spoken_spans,
        opening_end,
        out / "audio",
        load_audio_settings(AUDIO_CONFIG),
        FOLEY_BOOST_DB,
    )
    peak = float(np.max(np.abs(audio)))
    if peak > PEAK_CEILING:
        audio *= PEAK_CEILING / peak
    with wave.open(str(out / "voice.wav"), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(state["rate"])
        handle.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    # The same line times that place the voice, so the file matches the burned-in words.
    spoken_cues = [
        Cue(start, text, end - start)
        for (start, end), text in zip(spoken_spans, script, strict=True)
    ]
    (out / "captions.en.srt").write_text(srt_text(spoken_cues), encoding="utf-8")
    (out / "script.txt").write_text("\n".join(script) + "\n", encoding="utf-8")
    (out / "timings.json").write_text(json.dumps(timings, indent=1), encoding="utf-8")
    (out / "storyboard.json").write_text(
        json.dumps(
            {
                "title": "Snowdrift Express",
                "fps": FPS,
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
