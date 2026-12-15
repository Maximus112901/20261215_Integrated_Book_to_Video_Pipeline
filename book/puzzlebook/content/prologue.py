"""The silhouette prologue of a case reply (root ADR 0010). Pure checks, no database.

A prologue is a short scene before the suspect list. A flat black figure steps out of the dark,
and the reader notices one detail that fits two or three suspects. A later clue narrows them
down. The reply door runs these checks, and nothing here repairs a reply.
"""

import re
from typing import Literal

from pack_contract.mystery_solver import Board
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

from puzzlebook.story import solve
from puzzlebook.story.pack import PrologueRules

FAKE_OUT_EVERY = 3  # cases 2, 5, 8 and so on; case 1 is never a fake-out (ADR 0043 of the book)
MAX_FIELD_CHARS = 120
# Words that give the figure a gender, an age or a role. The text says "the figure" or "someone".
IDENTITY_WORDS = re.compile(
    r"\b(he|she|him|her|his|hers|himself|herself|man|woman|men|women|boy|girl|gentleman|lady|"
    r"young|old|elderly|aged|child|teen|teenager|male|female|guy|chap)\b",
    re.IGNORECASE,
)
# The prologue describes no harm: the victim is still, and that is all (the brief, section 1).
HARM_WORDS = re.compile(
    r"\b(kill\w*|murder\w*|blood\w*|stab\w*|shot|shoot\w*|dead|death|die[ds]?|dying|corpse|"
    r"wound\w*|strangl\w*|poison\w*|choke\w*|hit|struck|strike|slain|slay\w*|gun|knife)\b",
    re.IGNORECASE,
)


class PrologueReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    victim: StrictStr
    time: StrictStr
    place: StrictStr
    figure: StrictStr
    traits: dict[StrictStr, list[StrictStr]]
    detail: StrictStr
    planted: StrictStr
    two_meaning: StrictStr
    kind: Literal["culprit", "fake_out"]
    explained_by: StrictInt | None = None
    text: StrictStr | None = None
    panels: list[StrictStr] | None = None


def prologue_value(reply: PrologueReply) -> dict:
    """What is stored: the reply trimmed. Optional keys are stored only when sent."""
    value = {
        "victim": reply.victim.strip(),
        "time": reply.time.strip(),
        "place": reply.place.strip(),
        "figure": reply.figure.strip(),
        "traits": {
            name.strip(): [tag.strip() for tag in tags] for name, tags in reply.traits.items()
        },
        "detail": reply.detail.strip(),
        "planted": reply.planted.strip(),
        "two_meaning": reply.two_meaning.strip(),
        "kind": reply.kind,
    }
    if reply.explained_by is not None:
        value["explained_by"] = reply.explained_by
    if reply.text is not None:
        value["text"] = reply.text.strip()
    if reply.panels is not None:
        value["panels"] = [panel.strip() for panel in reply.panels]
    return value


def expected_kind(number: int) -> str:
    """Case 1 and every case but each third one is a culprit scene."""
    return "fake_out" if number > 1 and number % FAKE_OUT_EVERY == 2 else "culprit"


def _printed(prologue: dict) -> list[str]:
    """Every printed line of the prologue, for the text rules."""
    lines = [prologue["planted"], prologue["two_meaning"]]
    lines += [prologue["text"]] if "text" in prologue else prologue.get("panels", [])
    return lines


def _trait_problems(prologue: dict, suspects: list[str], rules: PrologueRules) -> list[str]:
    traits, problems = prologue["traits"], []
    if set(traits) != set(suspects):
        problems.append("prologue traits must list every suspect, and only the suspects")
        return problems
    for name, tags in traits.items():
        bad = [tag for tag in tags if tag not in rules.traits]
        if bad:
            problems.append(f"prologue traits of {name!r}: {bad} are not in the pack's list")
        if len(set(tags)) != len(tags) or len(tags) > rules.max_traits_per_suspect:
            problems.append(
                f"prologue traits of {name!r}: at most {rules.max_traits_per_suspect}, no repeats"
            )
    return problems


def _detail_problems(prologue: dict, value: dict, rules: PrologueRules) -> list[str]:
    suspects, figure, detail = value["suspects"], prologue["figure"], prologue["detail"]
    if detail not in rules.traits:
        return [f"prologue detail {detail!r} is not in the pack's trait list"]
    fits = [name for name in suspects if detail in prologue["traits"].get(name, [])]
    problems = []
    if figure not in fits:
        problems.append("the prologue detail must be a trait of the figure")
    if not 2 <= len(fits) <= 3 or len(fits) == len(suspects):
        problems.append(
            f"the prologue detail fits {len(fits)} suspects; it must fit 2 or 3 and not all"
        )
    # A prop must also be carried by an innocent suspect. That follows from the count above: a
    # culprit figure shares the detail with 1 or 2 others, and a fake-out figure is innocent.
    return problems


def _kind_problems(prologue: dict, value: dict, number: int, board: Board | None) -> list[str]:
    wanted = expected_kind(number)
    if prologue["kind"] != wanted:
        return [f"case {number} must have a prologue of kind {wanted!r}, not {prologue['kind']!r}"]
    culprit, figure = value["solution"]["culprit"], prologue["figure"]
    if wanted == "culprit":
        extra = ["a culprit prologue has no explained_by"] if "explained_by" in prologue else []
        return extra + ([] if figure == culprit else ["the figure must be the culprit"])
    problems = [] if figure != culprit else ["a fake-out figure must be innocent"]
    clue = prologue.get("explained_by")
    if not isinstance(clue, int) or not 1 <= clue <= len(value["clues"]):
        return [*problems, "a fake-out needs explained_by: the number of the clue that clears it"]
    if board is not None and figure != culprit:
        facts = [(c["fact"], *c["names"]) for c in _clue_facts(value["clues"][clue - 1])]
        if any(answer.suspect == figure for answer in solve(board, facts)):
            problems.append(f"clue {clue} does not rule the figure out on its own")
    return problems


def _clue_facts(clue: dict) -> list[dict]:
    facts = [{"fact": clue["fact"], "names": clue["names"]}]
    if "also" in clue:
        facts.append(clue["also"])
    return facts


def _text_problems(prologue: dict, value: dict, rules: PrologueRules) -> list[str]:
    problems = []
    prose = "text" in prologue
    if prose == ("panels" in prologue):
        return ["a prologue has either text or panels, not both and not neither"]
    if prose != (rules.mode == "prose"):
        problems.append(f"this pack's prologue mode is {rules.mode!r}")
    if prose and len(prologue["text"]) > rules.prose_chars:
        problems.append(f"prologue text is over {rules.prose_chars} characters")
    panels = prologue.get("panels", [])
    if panels and not rules.min_panels <= len(panels) <= rules.max_panels:
        problems.append(f"prologue panels: {rules.min_panels} to {rules.max_panels}")
    if any(len(panel) > rules.panel_chars for panel in panels):
        problems.append(f"a prologue panel is over {rules.panel_chars} characters")
    names = [*value["suspects"], value["solution"]["culprit"], value["solution"]["place"]]
    names += [value["solution"]["item"]]
    for line in _printed(prologue):
        if not line.strip() or len(line) > max(rules.prose_chars, MAX_FIELD_CHARS):
            problems.append("a prologue line is empty or too long")
            continue
        said = [name for name in dict.fromkeys(names) if _says(line, name)]
        if said:
            problems.append(f"the prologue names {', '.join(said)}; say 'the figure' or 'someone'")
        if IDENTITY_WORDS.search(line):
            problems.append("the prologue gives the figure a gender, an age or a role")
        if HARM_WORDS.search(line):
            problems.append("the prologue describes harm; the victim is only still")
    return problems


def _says(text: str, name: str) -> bool:
    folded = " ".join(text.split()).casefold()
    return (
        re.search(rf"(?<![a-z]){re.escape(' '.join(name.split()).casefold())}(?![a-z])", folded)
        is not None
    )


def prologue_problems(
    value: dict, number: int, rules: PrologueRules, board: Board | None
) -> list[str]:
    """Every reason the stored prologue of mystery `number` is refused. `value` is the stored
    mystery and holds the prologue. `board` is None when the board itself was already refused."""
    prologue = value["prologue"]
    problems = _trait_problems(prologue, value["suspects"], rules)
    if prologue["figure"] not in value["suspects"]:
        problems.append("the prologue figure must be one of the suspects")
    if prologue["place"] not in value["places"]:
        problems.append("the prologue place must be one of the board's places")
    if not problems:
        problems += _detail_problems(prologue, value, rules)
        problems += _kind_problems(prologue, value, number, board)
    return problems + _text_problems(prologue, value, rules)
