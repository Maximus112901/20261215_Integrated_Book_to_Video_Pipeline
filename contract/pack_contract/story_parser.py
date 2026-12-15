"""Parse and validate the `story` block of `video_pack.json`, and match it to the puzzles.

The tool solves nothing. It rejects data that contradicts itself, because the contradiction would
otherwise appear in a finished video (ADR 0009).
"""

from collections.abc import Sequence
from dataclasses import replace

from pack_contract.book import Puzzle, puzzles_of
from pack_contract.errors import PackError
from pack_contract.mystery_solver import (
    Step,
    direct_clues,
    herring_problem,
    solve,
    step_problem,
)
from pack_contract.story import (
    CROSS_OUT_SLOTS,
    FACT_SLOTS,
    HINT_COUNT,
    RICH_FACT_SLOTS,
    RICH_FORMAT,
    ClueFact,
    Mystery,
    Solution,
    Story,
    says_name,
)
from pack_contract.strict_json import ObjectReader

NARRATIVE_KEYS = ("opening", "beats", "reveal")


def parse_story(reader: ObjectReader, *, case_pack: bool = False, version: int = 6) -> Story:
    pack = reader.text("pack")
    cases = reader.objects("cases")
    if not cases:
        raise PackError(f"{reader.path}.cases", "must have at least one mystery")
    mysteries = tuple(_parse_case(case, version >= RICH_FORMAT) for case in cases)
    numbers = [mystery.number for mystery in mysteries]
    if case_pack:
        if len(mysteries) != 1:
            raise PackError(f"{reader.path}.cases", "a case pack holds exactly one mystery")
    elif numbers != list(range(1, len(mysteries) + 1)):
        raise PackError(f"{reader.path}.cases", f"positions must be 1 to N in order, got {numbers}")
    # The finale must be an object, and nothing in it is loaded (ADR 0009).
    reader.object("finale")
    reader.finish()
    return Story(pack, mysteries)


def _parse_case(reader: ObjectReader, rich: bool = False) -> Mystery:
    number = reader.integer("position", minimum=1)
    subtheme = reader.text("subtheme", allow_empty=True)
    value = reader.object("value")
    reader.finish()

    port = value.text("port")
    board = {
        "suspect": tuple(value.texts("suspects")),
        "place": tuple(value.texts("places")),
        "item": tuple(value.texts("items")),
    }
    extras = {"motive": "motives", "window": "windows", "method": "methods"}
    if rich:
        for slot, key in extras.items():
            if value.has(key):
                board[slot] = tuple(value.texts(key))
    _check_board(board, value.path)
    solution = _parse_solution(value.object("solution"), board)
    clues = tuple(_parse_clue(item, board, solution, rich) for item in value.objects("clues"))
    if not clues:
        raise PackError(f"{value.path}.clues", "must have at least one clue")
    missing_words = tuple(value.texts("missing_words"))
    _check_missing_words(missing_words, board, f"{value.path}.missing_words")
    if len(clues) != len(missing_words):
        raise PackError(value.path, f"{len(clues)} clues but {len(missing_words)} missing words")
    hints = tuple(value.texts("hints"))
    _check_hints(hints, solution, f"{value.path}.hints")

    opening = beats = reveal = None
    sent = [key for key in NARRATIVE_KEYS if value.has(key)]
    if sent:
        if len(sent) != len(NARRATIVE_KEYS):
            raise PackError(
                value.path, "opening, beats and reveal must be all present or all absent"
            )
        opening = value.text("opening")
        beats = tuple(value.texts("beats"))
        reveal = value.text("reveal")
        if len(beats) != len(clues):
            raise PackError(f"{value.path}.beats", f"{len(beats)} beats but {len(clues)} clues")
    # Place tags only choose the book's pictures. They are checked so they raise no warning.
    if value.has("place_tags"):
        value.texts("place_tags")
    # Item tags choose the icon of an item card, one tag per item in item order (ADR 0010). A
    # pack with none gets the plain icon on every card.
    item_tags: tuple[str, ...] = ("plain",) * len(board["item"])
    if value.has("item_tags"):
        item_tags = tuple(value.texts("item_tags"))
        if len(item_tags) != len(board["item"]):
            raise PackError(
                f"{value.path}.item_tags",
                f"{len(item_tags)} tags but {len(board['item'])} items",
            )
    herrings: tuple[int, ...] = ()
    step_specs: list[tuple[tuple[str, str, str], list[int]]] = []
    if rich:
        if value.has("herrings"):
            herrings = tuple(number - 1 for number in value.integers("herrings", minimum=1))
        if value.has("steps"):
            step_specs = [_parse_step(item, board) for item in value.objects("steps")]
    value.finish()

    mystery = Mystery(
        number,
        subtheme,
        port,
        board["suspect"],
        board["place"],
        board["item"],
        solution,
        clues,
        missing_words,
        hints,
        opening,
        beats,
        reveal,
        item_tags,
        motives=board.get("motive", ()),
        windows=board.get("window", ()),
        methods=board.get("method", ()),
    )
    if rich:
        _check_one_answer(mystery, value.path)
        mystery = _with_deductions(mystery, herrings, step_specs, value.path)
    return mystery


def _parse_step(reader: ObjectReader, board: dict[str, tuple[str, ...]]):
    parts = reader.texts("deduction")
    where = f"{reader.path}.deduction"
    if len(parts) != 3 or parts[0] not in ("is", "not") or parts[1] not in board:
        raise PackError(where, 'expected ["is" or "not", a board slot, a name on that list]')
    mode, slot, name = parts
    if name not in board[slot]:
        raise PackError(where, f"{name!r} is not on the board's {slot} list")
    clues = reader.integers("clues", minimum=1)
    reader.finish()
    if not clues:
        raise PackError(f"{reader.path}.clues", "a step needs at least one clue")
    return (mode, slot, name), clues


def _with_deductions(mystery: Mystery, herrings, step_specs, path: str) -> Mystery:
    """Check the herrings and steps with the solver and return the mystery that holds them. The
    reader does not trust the writer, so it checks again (ADR 0009)."""
    count = len(mystery.clues)
    if any(index >= count for index in herrings):
        raise PackError(f"{path}.herrings", f"a clue number is above {count}")
    # The first fact of a herring clue points at the innocent. Its second may say anything true.
    fact_indexes = [mystery.fact_indexes(index)[0] for index in herrings]
    problem = herring_problem(
        mystery.board(), mystery.facts(), fact_indexes, mystery.solution.culprit
    )
    if problem:
        raise PackError(f"{path}.herrings", problem)
    steps = []
    for deduction, clue_numbers in step_specs:
        if any(number > count for number in clue_numbers):
            raise PackError(f"{path}.steps", f"a clue number is above {count}")
        used = tuple(i for number in clue_numbers for i in mystery.fact_indexes(number - 1))
        step = Step(deduction, used)
        problem = step_problem(mystery.board(), mystery.facts(), step)
        if problem:
            raise PackError(f"{path}.steps", problem)
        steps.append(step)
    return replace(mystery, herrings=tuple(herrings), steps=tuple(steps))


def _check_one_answer(mystery: Mystery, path: str) -> None:
    """The one rule of ADR 0009: the facts leave exactly the solution, and no clue gives the
    culprit alone. A book writer has checked this too. The reader does not trust it."""
    board, solution = mystery.board(), mystery.solution
    expected = (
        solution.culprit,
        solution.place,
        solution.item,
        solution.motive,
        solution.window,
        solution.method,
    )
    found = solve(board, mystery.facts())
    if found != {tuple(expected)}:
        raise PackError(f"{path}.clues", f"the clues leave {len(found)} answers, not the solution")
    direct = direct_clues(board, mystery.facts(), solution.culprit)
    if direct:
        raise PackError(f"{path}.clues", f"fact {direct[0] + 1} names the culprit alone")


def _check_board(board: dict[str, tuple[str, ...]], path: str) -> None:
    """A blank name would match any sentence, and a repeated one would make a cross-out unclear."""
    seen: set[str] = set()
    for slot, names in board.items():
        for i, name in enumerate(names):
            folded = " ".join(name.split()).casefold()
            if not folded:
                raise PackError(f"{path}.{slot}s[{i}]", "must not be blank")
            if folded in seen:
                raise PackError(f"{path}.{slot}s[{i}]", f"{name!r} is on the board twice")
            seen.add(folded)


def _parse_solution(reader: ObjectReader, board: dict[str, tuple[str, ...]]) -> Solution:
    names = {}
    keys = [("culprit", "suspect"), ("place", "place"), ("item", "item")]
    keys += [(key, key) for key in ("motive", "window", "method") if board.get(key)]
    for key, slot in keys:
        names[key] = reader.text(key)
        if names[key] not in board[slot]:
            raise PackError(
                f"{reader.path}.{key}", f"{names[key]!r} is not on the board's {slot} list"
            )
    reader.finish()
    return Solution(**names)


def _parse_clue(
    reader: ObjectReader,
    board: dict[str, tuple[str, ...]],
    solution: Solution,
    rich: bool = False,
    nested: bool = False,
) -> ClueFact:
    allowed = RICH_FACT_SLOTS if rich else FACT_SLOTS
    kind = reader.choice("fact", tuple(allowed))
    names = tuple(reader.texts("names"))
    also = None
    if rich and not nested and reader.has("also"):
        also = _parse_clue(reader.object("also"), board, solution, rich, nested=True)
    reader.finish()
    slots = allowed[kind]
    where = f"{reader.path}.names"
    if len(names) != len(slots):
        raise PackError(where, f"fact {kind!r} takes {len(slots)} name(s), got {len(names)}")
    for name, slot in zip(names, slots, strict=True):
        if name not in board[slot]:
            raise PackError(where, f"{name!r} is not on the board's {slot} list")
    crossed = CROSS_OUT_SLOTS.get(kind)
    if crossed is not None and names[0] == solution.for_slot(crossed):
        raise PackError(where, f"fact {kind!r} crosses out {names[0]!r}, which is in the solution")
    return ClueFact(kind, names, also)


def _check_missing_words(
    missing_words: tuple[str, ...], board: dict[str, tuple[str, ...]], path: str
) -> None:
    on_board = {name.casefold() for names in board.values() for name in names}
    for i, word in enumerate(missing_words):
        if word.casefold() not in on_board:
            raise PackError(f"{path}[{i}]", f"{word!r} is not a name on the board")


def _check_hints(hints: tuple[str, ...], solution: Solution, path: str) -> None:
    if len(hints) != HINT_COUNT:
        raise PackError(path, f"expected {HINT_COUNT} hints, got {len(hints)}")
    # The video uses the last hint as the headline of the solution.
    answer = (solution.culprit, solution.place, solution.item)
    left_out = [name for name in answer if not says_name(hints[-1], name)]
    if left_out:
        raise PackError(f"{path}[{HINT_COUNT - 1}]", f"must name {', '.join(left_out)}")


def match_story(story: Story | None, puzzles: Sequence[Puzzle]) -> list[PackError]:
    """Every way the mysteries and the case file puzzles disagree. Empty when they match."""
    cases = [puzzle for puzzle in puzzles if puzzle.case is not None]
    if story is None:
        return [PackError("$.story", "required: the pack has case file puzzles")] if cases else []

    numbers = {mystery.number for mystery in story.mysteries}
    errors = [
        PackError(
            "$.puzzles", f"puzzle {puzzle.position}: no mystery {puzzle.case.mystery} in story"
        )
        for puzzle in cases
        if puzzle.case.mystery not in numbers
    ]
    for index, mystery in enumerate(story.mysteries):
        path = f"$.story.cases[{index}]"
        own = puzzles_of(cases, mystery.number)
        if len(own) != len(mystery.clues):
            errors.append(PackError(path, f"{len(own)} puzzles but {len(mystery.clues)} clues"))
            continue
        positions = [puzzle.position for puzzle in own]
        if positions != list(range(positions[0], positions[0] + len(own))):
            errors.append(PackError(path, f"its puzzles {positions} are not consecutive"))
        for puzzle, clue, missing_word in zip(
            own, mystery.clues, mystery.missing_words, strict=True
        ):
            if puzzle.case.missing_word != missing_word:
                errors.append(
                    PackError(
                        path,
                        f"puzzle {puzzle.position} misses {puzzle.case.missing_word!r}, "
                        f"the story says {missing_word!r}",
                    )
                )
            stated = [name for fact in clue.facts() for name in fact[1:]]
            unsaid = [name for name in stated if not says_name(puzzle.case.clue, name)]
            if unsaid:
                errors.append(
                    PackError(
                        path,
                        f"the clue of puzzle {puzzle.position} does not say {', '.join(unsaid)}",
                    )
                )
    return errors
