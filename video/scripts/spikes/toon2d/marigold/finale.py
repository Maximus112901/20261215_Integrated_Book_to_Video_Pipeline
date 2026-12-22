"""The parts of the Marigold video around the six rounds: lineup, accusation and toolkit recap.

The brief (BRIEF.md) is the source of the words. Where it gives no narration (the accusation's
question and the comment prompt), the lines here are the agent's and are not approved.
"""

from pathlib import Path

from make_clip import DETECTIVE, Voice, act, scene

COUNTDOWN_S = 10.0
CARD_GAP_S = 0.9
CULPRIT = "C"

LINEUP = (
    "Four people were aboard who matter.",
    "A, Odette the singer.",
    "B, Barnaby the purser.",
    "C, Doctor Frost.",
    "D, Silas the deckhand.",
    "One of them did it.",
    "You can solve every clue with nothing but a pencil. No guessing.",
)


def _span(name: str, first: object, end: float, plate: Path, acts: list, panels: list) -> dict:
    return scene(
        name, first.first, first.start, end, plate,
        cast=[DETECTIVE], acts=acts, overlay=panels,
    )  # fmt: skip


def lineup(suspects: list[dict], voice: Voice, plate: Path):
    lines = [voice.say(text) for text in LINEUP[:-1]]
    lines.append(voice.say(LINEUP[-1], 1.2))
    end = voice.cursor
    strip = {"kind": "strip", "at": lines[0].start, "until": end, "suspects": suspects}
    acts = [
        act(lines[0], pose="wave", expr="happy"),
        act(lines[1], pose="point", expr="neutral", look=[0.8, 0]),
        act(lines[-2], pose="hips", expr="sly", look=[0, 0]),
        act(lines[-1], pose="point", expr="smug", look=[0.8, 0]),
    ]
    scenes = [_span("lineup", lines[0], end, plate, acts, [strip])]
    return scenes, [(lines[0].start, "page")]


def accusation(rows: list[dict], suspects: list[dict], voice: Voice, plate: Path):
    opening = voice.say("Six clues, and six ticks.", 3.0)
    ask = voice.say(
        "So who killed Lord Crane? A, B, C or D? You have ten seconds.", COUNTDOWN_S + 0.4
    )
    named = voice.say("It was C. Doctor Frost.", 2.0)
    waited = voice.say(
        "She waited for Crane, and then she checked her face in the hand mirror.", 0.3
    )
    voice.say("It was the only thing moved in the pilot house.", 0.8)
    silas = voice.say("And Silas? He lied because he was asleep in the coal bunker.", 2.0)
    end = voice.cursor
    count_at = round(ask.end + 0.2, 3)
    culprit = next(who for who in suspects if who["letter"] == CULPRIT)
    ship_at = round(waited.start - 0.2, 3)
    ship = {
        "kind": "ship", "at": ship_at, "until": end, "suspects": suspects,
        "views": [
            {"room": "pilot", "at": ship_at},
            {"room": "boiler", "at": round(silas.start - 0.4, 3)},
        ],
        "events": [
            {"do": "person", "who": "C", "room": "pilot", "spot": "left", "act": "mirror",
             "at": ship_at, "until": end},
            {"do": "person", "who": "D", "room": "boiler", "spot": "left", "act": "sleep",
             "at": round(silas.start - 0.4, 3), "until": end},
        ],
    }  # fmt: skip
    panels = [
        {"kind": "board", "at": opening.start, "until": ask.start, "rows": rows, "done": 6},
        {"kind": "strip", "at": ask.start, "until": named.start - 0.1, "suspects": suspects,
         "ring": {"at": count_at, "dur": COUNTDOWN_S}},
        {"kind": "verdict", "at": named.start - 0.1, "until": ship_at + 0.3, "suspect": culprit},
        ship,
    ]  # fmt: skip
    acts = [
        act(opening, pose="hips", expr="smug", look=[0.8, 0]),
        act(ask, pose="think", expr="sly", look=[0.8, -0.4]),
        act(named, pose="point", expr="neutral", look=[0.8, 0]),
    ]
    cues = [(count_at + second, "clock") for second in range(int(COUNTDOWN_S))]
    cues += [(opening.start, "page"), (named.start, "thud"), (ship_at, "page")]
    scenes = [_span("accusation", opening, end, plate, acts, panels)]
    return scenes, cues, (count_at, count_at + COUNTDOWN_S)


def toolkit(rows: list[dict], voice: Voice, plate: Path):
    opening = voice.say("Next time something doesn't add up, grab one of these.", 0.4)
    cards = [voice.say(row["technique"].rstrip("?") + ".", CARD_GAP_S) for row in rows]
    prompt = voice.say("Tell me your letter in the comments.", 0.5)
    sign_off = voice.say("Case closed. Mind how you go, detective.", 2.5)
    end = voice.cursor + 1.0
    panels, cues = [], []
    for i, (line, row) in enumerate(zip(cards, rows, strict=True)):
        until = cards[i + 1].start if i + 1 < len(cards) else prompt.start
        panels.append(
            {"kind": "card", "at": line.start - 0.1, "until": until - 0.1,
             "headline": row["technique"]}
        )  # fmt: skip
        cues.append((line.start - 0.1, "page"))
    panels.append({"kind": "board", "at": prompt.start, "until": end + 5, "rows": rows, "done": 6})
    acts = [
        act(opening, pose="point", expr="happy", look=[0.8, 0]),
        act(prompt, pose="hips", expr="smug", look=[0, 0]),
        act(sign_off, pose="wave", expr="happy", look=[0, 0]),
    ]
    return [_span("toolkit", opening, end, plate, acts, panels)], cues
