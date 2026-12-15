"""What a case reply must satisfy (ADR 0019, items 3, 4 and 7). Pure checks, no database, no prompt.

`content/llm.py` is the door: it parses the reply as strict JSON into the models below, calls these
checks, and saves. Nothing here repairs a reply; every problem found is returned so the author can
fix the whole reply in one pass.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from random import Random

from pack_contract.mystery_solver import (
    Answer,
    Board,
    Step,
    direct_clues,
    herring_problem,
    step_problem,
)
from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr

from puzzlebook.content.prologue import PrologueReply, prologue_problems, prologue_value
from puzzlebook.content.wordlists import Screen, to_entry
from puzzlebook.core.seeds import puzzle_seed
from puzzlebook.puzzles.casefile import (
    CASE_FILE,
    CaseFileParams,
    clue_letters,
    missing_word_problem,
)
from puzzlebook.puzzles.wordsearch import PlacementError
from puzzlebook.story import (
    StoryPack,
    assign_boxes,
    fact_problem,
    phrase_letters,
    render_clue,
    solve,
    stuck_letters,
)

HINT_COUNT = 3  # a nudge, a strong hint, the answer
MAX_NAME_CHARS = 30
MAX_HINT_CHARS = 240
MAX_PHRASE_CHARS = 120
MAX_CONFESSION_CHARS = 500
MAX_OBJECT_CHARS = 60  # the object of a case picture (ADR 0024)
MAX_SCENE_CHARS = 240  # one case scene's description (ADR 0029)

# Same character rule as a sub-theme name: a name prints as a heading or a list entry.
_NAME_CHARS = re.compile(r"[A-Za-z][A-Za-z '\-]*")
_WORDS = re.compile(r"[A-Za-z]+")


class AlsoReply(BaseModel):
    """The second fact of a clue (ADR 0009). It cannot hold a third."""

    model_config = ConfigDict(extra="forbid")
    fact: StrictStr
    names: list[StrictStr]


class FactReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fact: StrictStr
    names: list[StrictStr]
    also: AlsoReply | None = None


class SolutionReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    culprit: StrictStr
    place: StrictStr
    item: StrictStr
    # The richer board only. Optional here so one model parses both reply versions.
    motive: StrictStr | None = None
    window: StrictStr | None = None
    method: StrictStr | None = None


class StepReply(BaseModel):
    """One deduction the reader must make: ["is" or "not", a board slot, a name], and the clue
    numbers (from 1) that give it."""

    model_config = ConfigDict(extra="forbid")
    deduction: list[StrictStr]
    clues: list[StrictInt]


class MysteryReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    port: StrictStr
    suspects: list[StrictStr]
    places: list[StrictStr]
    items: list[StrictStr]
    solution: SolutionReply
    clues: list[FactReply]
    missing_words: list[StrictStr]
    hints: list[StrictStr]
    # Narrative fields (ADR 0021): all or none, by whether the book's pack has [narrative]. They are
    # optional here so one model parses both reply versions; the pack decides which is valid.
    opening: StrictStr | None = None
    beats: list[StrictStr] | None = None
    reveal: StrictStr | None = None
    place_tags: list[StrictStr] | None = None
    item_tags: list[StrictStr] | None = None
    # The richer board (ADR 0009): all or none, by whether the book's pack has [rich].
    motives: list[StrictStr] | None = None
    windows: list[StrictStr] | None = None
    methods: list[StrictStr] | None = None
    herrings: list[StrictInt] | None = None  # clue numbers, from 1
    steps: list[StepReply] | None = None
    # The silhouette prologue (root ADR 0010): present when the book's pack has [prologue].
    prologue: PrologueReply | None = None


class OutlineCaseReply(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    case: StrictInt
    setting: StrictStr
    premise: StrictStr
    step: StrictStr


class FinaleReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    phrase: StrictStr
    confession: StrictStr
    detective: StrictStr | None = None
    prologue: StrictStr | None = None
    epilogue: StrictStr | None = None
    # The story outline (ADR 0031): all or none, by whether the book's pack has [outline].
    thread: StrictStr | None = None
    payoff: StrictStr | None = None
    outline: list[OutlineCaseReply] | None = None


class IllustrationReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case: StrictInt
    object: StrictStr


class IllustrationsReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    illustrations: list[IllustrationReply]


class CaseSceneReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case: StrictInt
    description: StrictStr


class CaseScenesReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenes: list[CaseSceneReply]


MYSTERY_NARRATIVE = ("opening", "beats", "reveal", "place_tags", "item_tags")
RICH_KEYS = ("motives", "windows", "methods", "herrings", "steps")
# The extra lists of the richer board: the slot of a name, and the key that holds its list.
RICH_LISTS = {"motive": "motives", "window": "windows", "method": "methods"}
RICH_SOLUTION = tuple(RICH_LISTS)
_SLOTS = ("suspect", "place", "item", *RICH_LISTS)
FINALE_NARRATIVE = ("detective", "prologue", "epilogue")
FINALE_OUTLINE = ("thread", "payoff", "outline")


def _fold(text: str) -> str:
    return " ".join(text.split()).casefold()


def _screen_words(text: str, screens: list[Screen]) -> list[str]:
    """Each word on its own, as the sub-theme check does: a screen matches a whole entry."""
    problems = []
    for word in dict.fromkeys(_WORDS.findall(text)):
        entry = to_entry(word)
        for screen in screens:
            reason = screen(entry)
            if reason:
                problems.append(f"{word!r} {reason}")
    return problems


def _name_problems(name: str, screens: list[Screen]) -> list[str]:
    if not name:
        return ["is empty"]
    if len(name) > MAX_NAME_CHARS:
        return [f"is {len(name)} characters; the limit is {MAX_NAME_CHARS}"]
    if not _NAME_CHARS.fullmatch(name):
        return ["use letters A-Z, spaces, hyphens and apostrophes only, starting with a letter"]
    return _screen_words(name, screens)


def _prose_problems(text: str, limit: int, screens: list[Screen]) -> list[str]:
    if not text:
        return ["is empty"]
    if len(text) > limit:
        return [f"is {len(text)} characters; the limit is {limit}"]
    if any(ord(char) < 32 for char in text):
        return ["must be one line of plain text"]
    return _screen_words(text, screens)


@dataclass(frozen=True)
class MysteryContext:
    pack: StoryPack
    number: int
    puzzle_words: list[list[str]]  # this mystery's saved word lists, in puzzle order
    first_index: int  # book-wide index of its first puzzle; the build's seed uses the same index
    book_seed: int
    grid_size: int
    min_font_pt: float
    used_ports: set[str]  # folded ports of the other saved mysteries
    phrase: str  # the saved finale phrase
    other_clues: list[str]  # rendered clues of the other saved mysteries
    screens: list[Screen]
    planned_port: str | None = None  # the setting the saved outline gave this mystery (ADR 0031)


def mystery_value(reply: MysteryReply) -> dict:
    """What is stored: the reply as sent, trimmed, with the missing words in print form. Narrative
    keys are stored only when sent, so a v1 reply is stored exactly as it always was."""
    value = {
        "port": reply.port.strip(),
        "suspects": [name.strip() for name in reply.suspects],
        "places": [name.strip() for name in reply.places],
        "items": [name.strip() for name in reply.items],
        "solution": {
            key: getattr(reply.solution, key).strip()
            for key in ("culprit", "place", "item", *RICH_SOLUTION)
            if getattr(reply.solution, key) is not None
        },
        "clues": [_clue_value(clue) for clue in reply.clues],
        "missing_words": [to_entry(word).display for word in reply.missing_words],
        "hints": [hint.strip() for hint in reply.hints],
    }
    for key in MYSTERY_NARRATIVE:
        sent = getattr(reply, key)
        if sent is not None:
            value[key] = sent.strip() if isinstance(sent, str) else [text.strip() for text in sent]
    for key in ("motives", "windows", "methods"):
        if getattr(reply, key) is not None:
            value[key] = [name.strip() for name in getattr(reply, key)]
    if reply.herrings is not None:
        value["herrings"] = list(reply.herrings)
    if reply.steps is not None:
        value["steps"] = [
            {"deduction": [part.strip() for part in step.deduction], "clues": list(step.clues)}
            for step in reply.steps
        ]
    if reply.prologue is not None:
        value["prologue"] = prologue_value(reply.prologue)
    return value


def _clue_value(clue: FactReply) -> dict:
    """A clue as stored: the second fact only when sent, so an older reply stores as it did."""
    value = {"fact": clue.fact.strip(), "names": [name.strip() for name in clue.names]}
    if clue.also is not None:
        value["also"] = {
            "fact": clue.also.fact.strip(),
            "names": [name.strip() for name in clue.also.names],
        }
    return value


def finale_value(reply: FinaleReply) -> dict:
    value = {"phrase": reply.phrase.strip(), "confession": reply.confession.strip()}
    for key in (*FINALE_NARRATIVE, "thread", "payoff"):
        sent = getattr(reply, key)
        if sent is not None:
            value[key] = sent.strip()
    if reply.outline is not None:
        value["outline"] = [entry.model_dump() for entry in reply.outline]
    return value


def _presence_problems(
    value: dict, fields: tuple[str, ...], rules: object | None, section: str = "narrative"
) -> list[str]:
    """A pack with the section needs every one of its fields; a pack without it refuses them all.
    Nothing is repaired: a v1 reply for a v3 pack is sent back, not filled in."""
    sent = [field for field in fields if field in value]
    if rules is None:
        return (
            [f"this book's story pack has no [{section}] section; remove: {', '.join(sent)}"]
            if sent
            else []
        )
    absent = [field for field in fields if field not in value]
    return (
        [
            f"this book's story pack has a [{section}] section, so the reply also needs: "
            f"{', '.join(absent)}"
        ]
        if absent
        else []
    )


def _names_in(text: str, names: list[str]) -> list[str]:
    """The board names a text says, whole words only ("Rope" is not in "tightrope"). Inflections
    such as "ropes" are not caught: the owner's reading covers what this cannot."""
    folded = _fold(text)
    return [
        name for name in names if re.search(rf"(?<![a-z]){re.escape(_fold(name))}(?![a-z])", folded)
    ]


def _mystery_narrative_problems(value: dict, ctx: "MysteryContext", board_ok: bool) -> list[str]:
    narrative = ctx.pack.narrative
    problems = _presence_problems(value, MYSTERY_NARRATIVE, narrative)
    if problems or narrative is None:
        return problems
    for key, limit in (("opening", narrative.opening_chars), ("reveal", narrative.reveal_chars)):
        problems += [f"{key} {found}" for found in _prose_problems(value[key], limit, ctx.screens)]
    beats, per_mystery = value["beats"], ctx.pack.puzzles_per_mystery
    if len(beats) != per_mystery:
        problems.append(f"expected {per_mystery} beats, one per puzzle, got {len(beats)}")
    for number, beat in enumerate(beats, start=1):
        problems += [
            f"beat {number} {found}"
            for found in _prose_problems(beat, narrative.beat_chars, ctx.screens)
        ]
    for key, tags, allowed, names in (
        ("place_tags", value["place_tags"], narrative.place_tags, value["places"]),
        ("item_tags", value["item_tags"], narrative.item_tags, value["items"]),
    ):
        if len(tags) != len(names):
            problems.append(f"{key}: expected {len(names)}, one per name, got {len(tags)}")
        problems += [
            f"{key}: {tag!r} is not in the pack's list {allowed}"
            for tag in dict.fromkeys(tags)
            if tag not in allowed
        ]
    if board_ok:
        problems += _spoiler_problems(value)
    return problems


def _spoiler_problems(value: dict) -> list[str]:
    """Beat k may name only what clue k names, and the opening none of the answer (ADR 0021, item
    6). It limits a story that gives the answer away; it does not prove the prose is consistent."""
    board = [*value["suspects"], *value["places"], *value["items"]]
    problems = []
    for number, (beat, clue) in enumerate(
        zip(value["beats"], value["clues"], strict=False), start=1
    ):
        allowed = {_fold(name) for name in clue_names(clue)}
        extra = [name for name in _names_in(beat, board) if _fold(name) not in allowed]
        if extra:
            problems.append(
                f"beat {number} names {', '.join(extra)}, which clue {number} does not name; "
                "a beat may only use the names its own clue uses"
            )
    given = _names_in(value["opening"], answer_names(value))
    if given:
        problems.append(f"opening names {', '.join(given)}, which is part of the solution")
    return problems


def fact_of(clue: dict) -> tuple[str, ...]:
    return (clue["fact"], *clue["names"])


def facts_of(clue: dict) -> list[tuple[str, ...]]:
    """Every fact a stored clue states: the first, then the second when it has one."""
    facts = [fact_of(clue)]
    if "also" in clue:
        facts.append(fact_of(clue["also"]))
    return facts


def answer_names(value: dict) -> list[str]:
    """The culprit, the place and the item: what the hints and the reveal give away. The motive,
    the window and the method of a richer mystery are not printed as the answer."""
    solution = value["solution"]
    return [solution["culprit"], solution["place"], solution["item"]]


def clue_names(clue: dict) -> list[str]:
    return [name for fact in facts_of(clue) for name in fact[1:]]


def rendered_clue(pack: StoryPack, clue: dict) -> str:
    """The printed sentence of a stored clue. A second fact adds its own sentence."""
    return " ".join(render_clue(pack, fact) for fact in facts_of(clue))


def rendered_clues(pack: StoryPack, value: dict) -> list[str]:
    """The printed sentences of a stored mystery, in puzzle order."""
    return [rendered_clue(pack, clue) for clue in value["clues"]]


def _board_lists(value: dict, pack: StoryPack) -> list[tuple[str, list[str]]]:
    """The name lists of a stored mystery. The extra lists count only for a rich pack."""
    lists = [(label, value[label]) for label in ("suspects", "places", "items")]
    if pack.rich:
        lists += [(key, value[key]) for key in RICH_LISTS.values() if key in value]
    return lists


def _board_problems(value: dict, ctx: MysteryContext) -> list[str]:
    size = ctx.pack.board_size
    problems = []
    for label, names in _board_lists(value, ctx.pack):
        if len(names) != size:
            problems.append(f"{label}: expected {size}, got {len(names)}")
    for field_name, name in [("port", value["port"])] + [
        (label, name) for label, names in _board_lists(value, ctx.pack) for name in names
    ]:
        problems += [
            f"{field_name} {name!r}: {found}" for found in _name_problems(name, ctx.screens)
        ]
    if _fold(value["port"]) in ctx.used_ports:
        problems.append(f"port {value['port']!r} is already used by another mystery")
    if ctx.planned_port is not None and _fold(value["port"]) != _fold(ctx.planned_port):
        problems.append(
            f"port {value['port']!r} is not the setting the outline planned for mystery "
            f"{ctx.number}: {ctx.planned_port!r}"
        )
    board = [name for _, names in _board_lists(value, ctx.pack) for name in names]
    folded = [_fold(name) for name in board]
    problems += [
        f"{name!r} appears more than once on the board"
        for name in sorted(set(board))
        if folded.count(_fold(name)) > 1
    ]
    return problems


def _board_of(value: dict) -> Board:
    return Board(
        value["suspects"],
        value["places"],
        value["items"],
        value.get("motives", ()),
        value.get("windows", ()),
        value.get("methods", ()),
    )


def _answer_of(value: dict) -> Answer:
    solution = value["solution"]
    return Answer(
        solution["culprit"],
        solution["place"],
        solution["item"],
        *(solution.get(key, "") for key in RICH_SOLUTION),
    )


def _rich_shape_problems(value: dict, ctx: MysteryContext) -> list[str]:
    """The richer board needs all of its parts, or none of them (ADR 0009). A pack without [rich]
    refuses every part, and nothing is repaired."""
    rich = ctx.pack.rich
    solution_keys = [key for key in RICH_SOLUTION if key in value["solution"]]
    also = [number for number, clue in enumerate(value["clues"], 1) if "also" in clue]
    if rich is None:
        problems = _presence_problems(value, RICH_KEYS, None, "rich")
        if solution_keys:
            problems.append(
                "this book's story pack has no [rich] section; remove from solution: "
                + ", ".join(solution_keys)
            )
        if also:
            problems.append(
                "this book's story pack has no [rich] section; remove 'also' from clue "
                + ", ".join(str(number) for number in also)
            )
        return problems
    problems = _presence_problems(value, RICH_KEYS, rich, "rich")
    absent = [key for key in RICH_SOLUTION if key not in value["solution"]]
    if absent:
        problems.append(
            f"this book's story pack has a [rich] section, so solution also needs: "
            f"{', '.join(absent)}"
        )
    return problems


def _deduction_problems(
    value: dict, board: Board, clue_facts: list[list[tuple[str, ...]]], answer: Answer, rich
) -> list[str]:
    """The herrings and the required deductions (ADR 0009, items 3 and 4). Clue numbers count from
    1, as the author sees them; the solver counts facts from 0."""
    flat = [fact for facts in clue_facts for fact in facts]
    first = {}
    position = 0
    for number, facts in enumerate(clue_facts, start=1):
        first[number] = list(range(position, position + len(facts)))
        position += len(facts)
    problems: list[str] = []
    direct = direct_clues(board, flat, answer.suspect)
    if direct:
        numbers = sorted({n for n, indexes in first.items() if set(indexes) & set(direct)})
        problems.append(
            f"clue {numbers[0]} names the culprit alone; no clue may give the culprit away"
        )
    herrings = value["herrings"]
    bad = [n for n in herrings if n not in first]
    if bad:
        problems.append(f"herrings {bad} are not clue numbers (1 to {len(first)})")
    else:
        # The first fact of a herring clue points at an innocent suspect.
        pointers = [first[number][0] for number in herrings]
        problem = herring_problem(board, flat, pointers, answer.suspect)
        if problem:
            problems.append(problem)
    steps = value["steps"]
    if len(steps) < rich.min_steps:
        problems.append(f"expected at least {rich.min_steps} steps, got {len(steps)}")
    for number, step in enumerate(steps, start=1):
        problems += _step_problems(number, step, board, first, flat)
    if steps and steps[-1]["deduction"] != ["is", "suspect", answer.suspect]:
        problems.append(f'the last step must be ["is", "suspect", {answer.suspect!r}], the culprit')
    return problems


def _step_problems(number: int, step: dict, board: Board, first: dict, flat: list) -> list[str]:
    deduction, clues = step["deduction"], step["clues"]
    label = f"step {number}"
    if len(deduction) != 3 or deduction[0] not in ("is", "not"):
        return [f'{label}: deduction must be ["is" or "not", a board slot, a name]']
    mode, slot, name = deduction
    try:
        names = board.names(slot)
    except KeyError:
        return [f"{label}: {slot!r} is not a board slot ({', '.join(_SLOTS)})"]
    if name not in names:
        return [f"{label}: {name!r} is not on the board's {slot} list"]
    if not clues or any(clue not in first for clue in clues):
        return [f"{label}: clues must be clue numbers from 1 to {len(first)}"]
    used = tuple(index for clue in clues for index in first[clue])
    problem = step_problem(board, flat, Step((mode, slot, name), used))
    return [f"{label} does not follow from clues {clues}"] if problem else []


def mystery_problems(reply: MysteryReply, ctx: MysteryContext) -> list[str]:
    """Every reason this mystery cannot be saved. Empty means it can."""
    value = mystery_value(reply)
    rich = ctx.pack.rich
    shape = _rich_shape_problems(value, ctx)
    problems = _board_problems(value, ctx) + shape
    board_ok = not problems
    board = _board_of(value) if board_ok else None
    answer = _answer_of(value)
    board_lists = (value["suspects"], value["places"], value["items"])
    slots = [answer.suspect, answer.place, answer.item]
    if rich:
        slots += [answer.motive, answer.window, answer.method]
        board_lists += tuple(value.get(key, []) for key in RICH_LISTS.values())
    for name, names in zip(slots, board_lists, strict=True):
        if name not in names:
            problems.append(f"solution names {name!r}, which is not on the board in that slot")
            board_ok = False

    per_mystery = ctx.pack.puzzles_per_mystery
    if len(value["clues"]) != per_mystery:
        problems.append(f"expected {per_mystery} clues, got {len(value['clues'])}")
    arity = ctx.pack.fact_arity
    clue_facts, facts_ok = [], True
    for number, clue in enumerate(value["clues"], start=1):
        facts = facts_of(clue)
        clue_facts.append(facts)
        for fact in facts:
            problem = fact_problem(board, fact) if board_ok else None
            if fact[0] not in arity:
                problem = f"unknown fact kind {fact[0]!r}; use one of {sorted(arity)}"
            if problem:
                problems.append(f"clue {number}: {problem}")
                facts_ok = False
    flat = [fact for facts in clue_facts for fact in facts]
    if board_ok and facts_ok and len(clue_facts) == per_mystery:
        found = solve(board, flat)
        if found != {answer}:
            problems.append(
                f"the clues leave {len(found)} possible answers; they must leave exactly the one "
                f"in 'solution'"
            )
        elif rich and not shape:
            problems += _deduction_problems(value, board, clue_facts, answer, rich)

    problems += _presence_problems(value, ("prologue",), ctx.pack.prologue, "prologue")
    if ctx.pack.prologue and "prologue" in value and not shape:
        problems += prologue_problems(
            value, ctx.number, ctx.pack.prologue, board if facts_ok else None
        )
    problems += _missing_word_problems(value, ctx)
    problems += _hint_problems(value, ctx)
    problems += _mystery_narrative_problems(value, ctx, board_ok)
    # Everything printed or stored is now checked, so the grid and the final puzzle can be tried.
    if board_ok and facts_ok and len(clue_facts) == per_mystery:
        sentences = rendered_clues(ctx.pack, value)
        if rich:
            problems += [
                f"clue {number} has {len(clue_letters(sentence))} letters; at most "
                f"{rich.max_clue_letters} fit the free cells of a grid"
                for number, sentence in enumerate(sentences, start=1)
                if len(clue_letters(sentence)) > rich.max_clue_letters
            ]
        problems += _grid_problems(value, sentences, ctx)
        problems += _final_box_problems(ctx.phrase, [*ctx.other_clues, *sentences])
    return problems


def _missing_word_problems(value: dict, ctx: MysteryContext) -> list[str]:
    per_mystery = ctx.pack.puzzles_per_mystery
    words = value["missing_words"]
    if len(words) != per_mystery:
        return [f"expected {per_mystery} missing words, got {len(words)}"]
    board = {_fold(name) for key in ("suspects", "places", "items") for name in value[key]}
    problems = []
    seen: set[str] = set()
    for number, (word, grid_words) in enumerate(zip(words, ctx.puzzle_words, strict=True), start=1):
        if _fold(word) not in board:
            problems.append(f"missing word {number} ({word!r}) is not a name on the board")
        if _fold(word) in seen:
            problems.append(f"missing word {number} ({word!r}) is used twice in this mystery")
        seen.add(_fold(word))
        problem = missing_word_problem(grid_words, word)
        if problem:
            problems.append(f"missing word {number}: {problem}")
    return problems


def _hint_problems(value: dict, ctx: MysteryContext) -> list[str]:
    hints = value["hints"]
    if len(hints) != HINT_COUNT:
        return [
            f"expected {HINT_COUNT} hints (a nudge, a strong hint, the answer), got {len(hints)}"
        ]
    problems = []
    for number, hint in enumerate(hints, start=1):
        problems += [
            f"hint {number}: {found}"
            for found in _prose_problems(hint, MAX_HINT_CHARS, ctx.screens)
        ]
    given = _fold(hints[2])
    left_out = [name for name in answer_names(value) if _fold(name) not in given]
    if left_out:
        problems.append(f"hint 3 is the answer, so it must name {', '.join(left_out)}")
    return problems


def _grid_problems(value: dict, sentences: list[str], ctx: MysteryContext) -> list[str]:
    """Try each puzzle as the build would, with the same seed, so a clue that cannot fit is
    refused now and not when the book is built."""
    params = CaseFileParams(size=ctx.grid_size, difficulty="medium", min_font_pt=ctx.min_font_pt)
    problems = []
    for number, (words, missing, clue) in enumerate(
        zip(ctx.puzzle_words, value["missing_words"], sentences, strict=True), start=1
    ):
        if missing_word_problem(words, missing):
            continue  # already reported
        seed = puzzle_seed(ctx.book_seed, 0, ctx.first_index + number - 1)
        try:
            CASE_FILE.generate(
                params, {"words": words, "missing_word": missing, "clue": clue}, Random(seed)
            )
        except (PlacementError, ValueError) as error:
            problems.append(f"puzzle {number} of this mystery cannot be built: {error}")
    return problems


def _final_box_problems(phrase: str, clues: list[str]) -> list[str]:
    if assign_boxes(phrase, clues, Random(0)) is not None:
        return []
    missing = stuck_letters(phrase, clues)
    reason = (
        f"no clue holds the letters {', '.join(missing)}"
        if missing
        else "no way to give every puzzle its own box with a letter from its clue"
    )
    return [f"the final puzzle cannot be filled from these clues: {reason}; reword a clue"]


def _outline_problems(
    value: dict, pack: StoryPack, mysteries: int, screens: list[Screen]
) -> list[str]:
    rules = pack.outline
    problems = _presence_problems(value, FINALE_OUTLINE, rules, "outline")
    if problems or rules is None:
        return problems
    for key, limit in (("thread", rules.thread_chars), ("payoff", rules.payoff_chars)):
        problems += [f"{key} {found}" for found in _prose_problems(value[key], limit, screens)]
    entries = value["outline"]
    numbers = [entry["case"] for entry in entries]
    if numbers != list(range(1, mysteries + 1)):
        problems.append(f"outline: expected cases 1 to {mysteries} in order, got {numbers}")
    for entry in entries:
        label = f"outline case {entry['case']}"
        problems += [
            f"{label} setting {entry['setting']!r}: {found}"
            for found in _name_problems(entry["setting"], screens)
        ]
        for key, limit in (("premise", rules.premise_chars), ("step", rules.step_chars)):
            problems += [
                f"{label} {key} {found}" for found in _prose_problems(entry[key], limit, screens)
            ]
    settings = [_fold(entry["setting"]) for entry in entries]
    if len(set(settings)) != len(settings):
        problems.append("outline: every case needs a different setting")
    return problems


def finale_problems(
    reply: FinaleReply, total_puzzles: int, screens: list[Screen], pack: StoryPack
) -> list[str]:
    narrative = pack.narrative
    value = finale_value(reply)
    problems = [
        f"phrase {found}" for found in _prose_problems(value["phrase"], MAX_PHRASE_CHARS, screens)
    ]
    problems += [
        f"confession {found}"
        for found in _prose_problems(value["confession"], MAX_CONFESSION_CHARS, screens)
    ]
    count = len(phrase_letters(value["phrase"]))
    if count != total_puzzles:
        problems.append(
            f"the phrase has {count} letters; it needs exactly {total_puzzles}, one per puzzle"
        )
    presence = _presence_problems(value, FINALE_NARRATIVE, narrative)
    problems += presence
    if narrative is not None and not presence:
        problems += [f"detective {found}" for found in _name_problems(value["detective"], screens)]
        for key, limit in (
            ("prologue", narrative.prologue_chars),
            ("epilogue", narrative.epilogue_chars),
        ):
            problems += [f"{key} {found}" for found in _prose_problems(value[key], limit, screens)]
    problems += _outline_problems(value, pack, total_puzzles // pack.puzzles_per_mystery, screens)
    return problems


def illustration_problems(
    reply: IllustrationsReply, solutions: dict[int, list[str]], screens: list[Screen]
) -> list[str]:
    """`solutions` maps each mystery number to its culprit, place and item; the reply needs one
    phrase for each. A phrase must not name its own case's answer (ADR 0024), checked by name
    only: a picture can still hint at it, which the owner's look covers."""
    entries = [(entry.case, entry.object) for entry in reply.illustrations]
    return _picture_problems(entries, "object", MAX_OBJECT_CHARS, solutions, screens, solutions)


def case_scene_problems(
    reply: CaseScenesReply,
    solutions: dict[int, list[str]],
    screens: list[Screen],
    required: Iterable[int],
) -> list[str]:
    """The scene descriptions (ADR 0029): the phrase screens at a longer limit. `required` holds
    the mysteries that need an entry; once all are saved a reply may correct only some."""
    entries = [(entry.case, entry.description) for entry in reply.scenes]
    if not entries:
        return ["the reply has no entry"]
    return _picture_problems(entries, "description", MAX_SCENE_CHARS, solutions, screens, required)


def _picture_problems(
    entries: list[tuple[int, str]],
    field: str,
    limit: int,
    solutions: dict[int, list[str]],
    screens: list[Screen],
    required: Iterable[int],
) -> list[str]:
    sent = [case for case, _ in entries]
    problems = [f"case {number} has no entry" for number in required if number not in sent]
    for number in dict.fromkeys(sent):
        if number not in solutions:
            problems.append(f"case {number} is not a mystery of this book")
        elif sent.count(number) > 1:
            problems.append(f"case {number} has more than one entry")
    for case, text in entries:
        phrase = text.strip()
        found = _prose_problems(phrase, limit, screens)
        # A hidden character would get a solution name past the check below, and a terminal
        # control code would reach the screen when the text is echoed.
        if not found and not phrase.isprintable():
            found = ["holds a hidden or control character"]
        given = _names_in(phrase, solutions.get(case, []))
        if given:
            found.append(f"names {', '.join(given)}, which is part of the solution")
        problems += [f"case {case}: {field} {problem}" for problem in found]
    return problems
