"""The Marigold video around the six rounds: the dinner, the lineup and the ending.

The words are the approved story's (STORY.md).
"""

from pathlib import Path

from make_clip import BLANK, DETECTIVE, Voice, act, board_panel, scene
from round_file import Board, plain

CULPRIT = "A"

LINEUP = (  # letter, spoken line, the note under the suspect
    ("A", "A, Odette. She sings here every night.", "ship slippers"),
    ("B", "B, Barnaby, the purser. He has the only cough aboard, "
     "and takes a drop every quarter hour.",
     "the only cough aboard, ship slippers"),
    ("C", "C, Doctor Frost. She always wears her own soft shoes.", "her own soft shoes"),
    ("D", "D, Silas, the deckhand. He works the lock gates.", "lock gates, ship slippers"),
)  # fmt: skip


def _span(name: str, first: object, end: float, plate: Path, acts: list, panels: list) -> dict:
    return scene(
        name, first.first, first.start, end, plate,
        cast=[DETECTIVE], acts=acts, overlay=panels,
    )  # fmt: skip


def _word_at(line, word: str) -> float:
    return next(slot["start"] for slot in line.slots if plain(slot["word"]) == word)


def opening(suspects: list[dict], voice: Voice, plate: Path):
    hello = voice.say("I'm Auburn Curls, and somebody here is fibbing.", 0.6)
    dinner = voice.say(
        "At dinner, Mr. Pike told everyone who lives aboard: this ship is sold for scrap. "
        "I sign at midnight.",
        0.9,
    )
    never = voice.say("He never signed. Six puzzles, and every clue you need is on screen.", 1.0)
    end = voice.cursor
    sold_at = round(_word_at(dinner, "sold") - 0.2, 3)
    six_at = round(_word_at(never, "six") - 0.2, 3)
    ship_at = round(dinner.start - 0.3, 3)
    ship = {
        "kind": "ship", "at": ship_at, "until": six_at, "suspects": suspects,
        "views": [{"room": "all", "at": ship_at}, {"room": "saloon", "at": ship_at + 0.3},
                  {"room": "all", "at": sold_at - 0.3}],
        "events": [
            {"do": "extra", "who": "pike", "room": "saloon", "spot": "left",
             "says": "I've sold her!", "at": dinner.start, "until": sold_at},
            {"do": "show", "what": "paper", "text": "The Marigold: for scrap",
             "at": sold_at, "until": never.start - 0.1},
            {"do": "show", "what": "paper", "text": "Not signed, and gone",
             "at": never.start - 0.1, "until": six_at},
        ],
    }  # fmt: skip
    panels = [ship, board_panel(BLANK, BLANK, suspects, six_at, end + 5)]
    acts = [
        act(hello, pose="wave", expr="happy", look=[0, 0]),
        act(dinner, pose="point", expr="neutral", look=[0.8, 0]),
        act(never, pose="hips", expr="sly", look=[0, 0]),
    ]
    scenes = [_span("opening", hello, end, plate, acts, panels)]
    return scenes, [(ship_at, "page"), (sold_at, "thud"), (six_at, "page")]


def lineup(suspects: list[dict], voice: Voice, plate: Path):
    lines = [voice.say(text, 0.7) for _, text, _ in LINEUP]
    end = voice.cursor + 0.5
    notes = [
        {"letter": letter, "text": note, "at": round(line.start + 1.2, 3)}
        for line, (letter, _, note) in zip(lines, LINEUP, strict=True)
    ]
    strip = {"kind": "strip", "at": lines[0].start, "until": end, "suspects": suspects,
             "notes": notes}  # fmt: skip
    acts = [
        act(line, pose=("point", "hips")[i % 2], expr="neutral", look=[0.8, 0])
        for i, line in enumerate(lines)
    ]
    scenes = [_span("lineup", lines[0], end, plate, acts, [strip])]
    return scenes, [(note["at"], "tick") for note in notes]


def ending(board: Board, suspects: list[dict], voice: Voice, plate: Path):
    motive = voice.say("No ship, no stage. She took the paper with her.", 1.2)
    prompt = voice.say("Which puzzle nearly caught you? Tell me in the comments.", 0.8)
    sign_off = voice.say("Case closed. Mind how you go, detective.", 2.5)
    end = voice.cursor + 1.0
    culprit = next(who for who in suspects if who["letter"] == CULPRIT)
    board_at = round(prompt.start - 0.2, 3)
    panels = [
        {"kind": "verdict", "at": motive.start, "until": board_at, "suspect": culprit},
        board_panel(board, board, suspects, board_at, end + 5),
    ]
    acts = [
        act(motive, pose="point", expr="neutral", look=[0.8, 0]),
        act(prompt, pose="hips", expr="smug", look=[0, 0]),
        act(sign_off, pose="wave", expr="happy", look=[0, 0]),
    ]
    scenes = [_span("ending", motive, end, plate, acts, panels)]
    return scenes, [(motive.start, "thud"), (board_at, "page")]
