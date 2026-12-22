"""One Marigold round -> a toon2d project folder (spike, ADR 0029). Stage 1: the round 6 test clip.

Run from `video/`:  uv run python scripts/spikes/toon2d/marigold/make_clip.py PROJECT
Then see README.md beside this file. The words come from `data/round6.json`; the story has no book
(the owner's exception of 2026-12-22, recorded in the README).
"""

import importlib.util
import json
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from round_file import PAUSE_S, Round, hint_schedule, parse_round, plain, scheduled

HERE = Path(__file__).parent
SNOWDRIFT = HERE.parent / "snowdrift"


def _snowdrift_builder():
    """Snowdrift's builder, for its voice, lip and sound helpers. Two builders share the module
    name `make_project`, so this one is loaded by path."""
    sys.path.insert(0, str(SNOWDRIFT))
    spec = importlib.util.spec_from_file_location(
        "snowdrift_builder", SNOWDRIFT / "make_project.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


shared = _snowdrift_builder()

FPS = 30
STRIP_S = 2.8  # the suspects alone on screen, after the lead-in
CLUE_GAP_S = 0.75  # after an acted clue, so that its last cross can be read
LIST_S = 6.5  # the full list of clues on screen, before "Pause, and work it out."
LEAD_S = 0.45  # a figure enters a room this long before the room is named
PAUSE_LEAD_S = 0.15  # from the last spoken word to the start of the pause
CLOSE_S = 0.3  # the bubble closes after the full pause, before anyone speaks
TECHNIQUE_S = 4.0
END_S = 2.5
# The camera stands still for the whole clip: the panels are fixed on screen and must not slide
# against the detective. World units; she stands left of the panel.
FRAME = [874, 1399, 800]
DETECTIVE = {"id": "detective", "type": "fg-auburn-curls-gen", "x": 400, "y": 1740, "scale": 1.0,
             "face": 0.35, "pose": "stand", "expr": "neutral"}  # fmt: skip
PLATE_W, PLATE_FLOOR = 2600, 0.82


class Voice:
    """Speaks lines one after another and remembers where every word, pause and mouth move is."""

    def __init__(self) -> None:
        config = shared.tomllib.loads(shared.AUDIO_CONFIG.read_text(encoding="utf-8"))["voice"]
        folder = shared.MODEL_FOLDER
        self.kokoro = shared.Kokoro(
            str(folder / config["model_file"]), str(folder / config["voices_file"])
        )
        self.style = {"voice": config["voice"], "speed": config["speed"], "lang": config["lang"]}
        self.pieces, self.timings, self.script = [], [], []
        self.spoken, self.mouth = [], []
        self.cursor, self.rate = 0.0, 24000

    def say(self, text: str, pause: float = shared.LINE_GAP_S):
        samples, self.rate = self.kokoro.create(text, **self.style)
        samples = shared.trimmed(np.asarray(samples, dtype=np.float32), self.rate)
        first, start, duration = len(self.timings), self.cursor, len(samples) / self.rate
        self.timings.extend(shared.word_slots(text, start, duration))
        frame = self.rate // FPS  # whole frames for each line, as in the Snowdrift builder
        length = -(-(len(samples) + int(pause * self.rate)) // frame) * frame
        self.pieces.extend([samples, np.zeros(length - len(samples), dtype=np.float32)])
        self.cursor = start + length / self.rate
        self.spoken.append((start, start + duration))
        parts = shared.speech_parts(samples, self.rate)
        self.mouth.extend((start + a, start + b) for a, b in parts)
        self.script.append(text)
        return shared.Line(first, self.timings[first:])


def placeholder_plate(path: Path) -> None:
    """A dark blue river at night, until the owner supplies the steamer picture."""
    image = Image.new("RGB", (1920, 1080))
    draw = ImageDraw.Draw(image)
    bands = ((0, 520, (16, 22, 58), (44, 66, 120)), (520, 830, (30, 52, 100), (18, 30, 70)),
             (830, 1080, (62, 48, 66), (40, 30, 48)))  # fmt: skip
    for top, bottom, first, last in bands:
        for y in range(top, bottom):
            share = (y - top) / (bottom - top)
            colour = tuple(round(a + (b - a) * share) for a, b in zip(first, last, strict=True))
            draw.line([(0, y), (1920, y)], fill=colour)
    image.save(path)


def with_colours(items: list[dict], suspects: list[dict]) -> list[dict]:
    colours = {who["letter"]: who["colour"] for who in suspects}
    return [
        {**item, "colour": colours[item["badge"]]} if "badge" in item else item for item in items
    ]


def scene(name: str, first_word: int, start: float, end: float, plate: Path, **parts) -> dict:
    tall = PLATE_W * 1080 / 1920
    top = DETECTIVE["y"] - PLATE_FLOOR * tall
    left = FRAME[0] - PLATE_W / 2
    return {
        "id": name,
        "start_word": first_word,
        "set": "plate",
        "set_args": {"image": str(plate.resolve()), "w": PLATE_W, "cx": FRAME[0],
                     "floor": PLATE_FLOOR, "floor_y": DETECTIVE["y"]},
        "bounds": [left, top, left + PLATE_W, top + tall],
        "mood": "interior",
        "bloom": 0.15,
        "keys": [{"w": first_word, "frame": FRAME}],
        "holds": [{"from": start, "until": end}],
        **parts,
    }  # fmt: skip


def acted_out(round_: Round, premise: list, end: float, suspects: list[dict]) -> dict:
    """The clues as scenes in the cutaway steamer. Every action hangs on a spoken word."""
    start = round(premise[0].start - 0.3, 3)
    views, events = [{"room": "all", "at": start}], []
    for i, (line, step) in enumerate(zip(premise, round_.premise, strict=True)):
        line_end = premise[i + 1].start - 0.1 if i + 1 < len(premise) else end
        clue = []
        for action in step.acted:
            word = next(slot for slot in line.slots if plain(slot["word"]) == action["on"])
            lead = 0.0 if action["do"] in ("light", "ask") else LEAD_S
            clue.append({**action, "at": round(word["start"] - lead, 3)})
            if lead:
                clue[-1]["cross"] = round(word["start"] + 0.3, 3)
        do = clue[0]["do"]
        if do == "light":
            events.append({"do": "crew", "at": start + 0.2, "until": clue[0]["at"]})
        elif do != "ask":  # the first figure is there for the whole line
            clue[0]["at"] = round(line.start - 0.05, 3)
        # One room: go close. Several rooms in one sentence: stay wide, so every cross can be read.
        room = clue[0]["room"] if len(clue) == 1 and do != "ask" else "all"
        if room != views[-1]["room"]:
            views.append({"room": room, "at": round(line.start - 0.4, 3)})
        for event in clue:
            event["until"] = line_end
        events.extend(clue)
    return {"kind": "ship", "at": start, "until": end, "suspects": suspects,
            "views": views, "events": events}  # fmt: skip


def act(line, delay: float = 0.0, **change) -> dict:
    return {"w": line.first, "delay": delay, "who": "detective", **change}


def build(round_: Round, suspects: list[dict], voice: Voice, plate: Path):
    lead = voice.say(round_.lead_in, STRIP_S)
    premise = [voice.say(step.say, CLUE_GAP_S) for step in round_.premise[:-1]]
    premise.append(voice.say(round_.premise[-1].say, LIST_S))
    send_off = voice.say(round_.send_off, PAUSE_LEAD_S + PAUSE_S + CLOSE_S + 0.1)
    pause_at = round(send_off.end + PAUSE_LEAD_S, 3)
    pause_end = pause_at + PAUSE_S
    reveal = [voice.say(step.say) for step in round_.reveal[:-1]]
    reveal.append(voice.say(round_.reveal[-1].say, TECHNIQUE_S + 1.4))
    ask = voice.say(round_.ask, END_S)
    drawing = with_colours(hint_schedule(round_, pause_at), suspects)

    card_at = round(premise[-1].end + 0.5, 3)
    ship = acted_out(round_, premise, card_at + 0.3, suspects)
    lines = [[card_at + 0.3 + i * 0.3, step.card] for i, step in enumerate(round_.premise)]
    first = scene(
        f"round{round_.number}-premise", lead.first, 0.0, reveal[0].start, plate,
        cast=[DETECTIVE],
        acts=[
            act(lead, pose="wave", expr="happy"),
            act(premise[-1], pose="point", expr="neutral", look=[0.8, -0.1]),
            # she thinks through the whole pause and looks up at her own bubble
            act(send_off, pose="think", expr="sly", look=[0.8, -0.6]),
        ],
        overlay=[
            {"kind": "strip", "at": 0.1, "until": ship["at"] + 0.3, "suspects": suspects},
            ship,
            {"kind": "card", "at": card_at, "until": pause_at, "lines": lines},
            {"kind": "bubble", "at": pause_at, "until": round(pause_end + CLOSE_S, 3),
             "ring": {"at": pause_at, "dur": PAUSE_S}, "draw": drawing,
             "note": {"until": round(pause_at + 8.0, 3), "text": round_.note}},
        ],
    )  # fmt: skip

    answer = [{**item, "at": 0.0, "dur": 0.0} for item in drawing]
    for line, step in zip(reveal, round_.reveal, strict=True):
        began = line.start + (line.end - line.start) * 0.35
        answer.extend(scheduled(step.draw, began, line.end))
    technique_at = round(reveal[-1].end + 0.9, 3)
    technique_end = round(technique_at + TECHNIQUE_S, 3)
    end = voice.cursor + 1.0
    settle = round(technique_at - reveal[-1].start, 3)
    second = scene(
        f"round{round_.number}-reveal", reveal[0].first, reveal[0].start, end, plate,
        cast=[{**DETECTIVE, "pose": "point", "expr": "happy"}],
        acts=[
            act(reveal[1], pose="point", expr="neutral", look=[0.8, 0]),
            act(reveal[2], pose="hips", expr="neutral", look=[0.8, 0]),
            act(reveal[-1], pose="cheer", expr="happy", hop=30, look=[0, 0]),
            act(reveal[-1], delay=settle, pose="hips", expr="smug"),
            act(ask, pose="point", expr="smug", look=[0.8, 0]),
        ],
        overlay=[
            {"kind": "paper", "at": reveal[0].start, "until": technique_at - 0.1, "draw": answer},
            {"kind": "card", "at": technique_at, "until": technique_end,
             "headline": round_.technique, "small": round_.formal},
            {"kind": "strip", "at": round(ask.start - 0.2, 3), "until": end + 5,
             "suspects": suspects},
        ],
    )  # fmt: skip
    cues = [
        (ship["at"], "page"),
        (card_at, "page"),
        (reveal[0].start - 0.1, "page"),
        (technique_at, "chime"),
    ]
    return [first, second], cues, (pause_at, pause_end)


def main(project: str) -> None:
    round_ = parse_round((HERE / "data" / "round6.json").read_text(encoding="utf-8"))
    suspects = json.loads((HERE / "data" / "suspects.json").read_text(encoding="utf-8"))
    out = Path(project)
    out.mkdir(parents=True, exist_ok=True)
    plate = out / "plate.png"
    placeholder_plate(plate)
    voice = Voice()
    scenes, cues, pause = build(round_, suspects, voice, plate)
    shared.lip_sync(scenes, voice.timings, voice.mouth)
    audio = shared.mix(
        np.concatenate(voice.pieces), voice.rate, cues, voice.spoken, 0.0, out / "audio",
        shared.load_audio_settings(shared.AUDIO_CONFIG), shared.FOLEY_BOOST_DB,
    )  # fmt: skip
    audio *= min(1.0, shared.PEAK_CEILING / float(np.max(np.abs(audio))))
    with wave.open(str(out / "voice.wav"), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(voice.rate)
        handle.writeframes((audio * 32767).astype(np.int16).tobytes())
    spoken = [
        shared.Cue(start, text, end - start)
        for (start, end), text in zip(voice.spoken, voice.script, strict=True)
    ]
    story = {"title": f"Marigold round {round_.number}", "fps": FPS, "end_pad": END_S,
             "lowercase": False, "scenes": scenes}  # fmt: skip
    files = {
        "captions.en.srt": shared.srt_text(spoken),
        "script.txt": "\n".join(voice.script) + "\n",
        "timings.json": json.dumps(voice.timings, indent=1),
        "storyboard.json": json.dumps(story, indent=1),
        "pause.json": json.dumps(pause),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8")
    print(f"{voice.cursor:.1f} s, pause {pause[0]:.2f} to {pause[1]:.2f} s -> {out}")


if __name__ == "__main__":
    main(sys.argv[1])
