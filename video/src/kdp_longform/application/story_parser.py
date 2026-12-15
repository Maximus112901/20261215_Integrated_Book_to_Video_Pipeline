"""Parse and validate the `story` block of `video_pack.json`, and match it to the puzzles.

The tool solves nothing. It rejects data that contradicts itself, because the contradiction would
otherwise appear in a finished video (ADR 0009).
"""

from collections.abc import Sequence

from kdp_longform.application.strict_json import ObjectReader
from kdp_longform.domain.book import Puzzle, puzzles_of
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.story import (
    CROSS_OUT_SLOTS,
    FACT_SLOTS,
    HINT_COUNT,
    ClueFact,
    Mystery,
    Solution,
    Story,
    says_name,
)

NARRATIVE_KEYS = ("opening", "beats", "reveal")


def parse_story(reader: ObjectReader, *, case_pack: bool = False) -> Story:
    pack = reader.text("pack")
    cases = reader.objects("cases")
    if not cases:
        raise PackError(f"{reader.path}.cases", "must have at least one mystery")
    mysteries = tuple(_parse_case(case) for case in cases)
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


def _parse_case(reader: ObjectReader) -> Mystery:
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
    _check_board(board, value.path)
    solution = _parse_solution(value.object("solution"), board)
    clues = tuple(_parse_clue(item, board, solution) for item in value.objects("clues"))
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
    value.finish()

    return Mystery(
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
    )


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
    for key, slot in (("culprit", "suspect"), ("place", "place"), ("item", "item")):
        names[key] = reader.text(key)
        if names[key] not in board[slot]:
            raise PackError(
                f"{reader.path}.{key}", f"{names[key]!r} is not on the board's {slot} list"
            )
    reader.finish()
    return Solution(**names)


def _parse_clue(
    reader: ObjectReader, board: dict[str, tuple[str, ...]], solution: Solution
) -> ClueFact:
    kind = reader.choice("fact", tuple(FACT_SLOTS))
    names = tuple(reader.texts("names"))
    reader.finish()
    slots = FACT_SLOTS[kind]
    where = f"{reader.path}.names"
    if len(names) != len(slots):
        raise PackError(where, f"fact {kind!r} takes {len(slots)} name(s), got {len(names)}")
    for name, slot in zip(names, slots, strict=True):
        if name not in board[slot]:
            raise PackError(where, f"{name!r} is not on the board's {slot} list")
    crossed = CROSS_OUT_SLOTS.get(kind)
    if crossed is not None and names[0] == solution.for_slot(crossed):
        raise PackError(where, f"fact {kind!r} crosses out {names[0]!r}, which is in the solution")
    return ClueFact(kind, names)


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
            unsaid = [name for name in clue.names if not says_name(puzzle.case.clue, name)]
            if unsaid:
                errors.append(
                    PackError(
                        path,
                        f"the clue of puzzle {puzzle.position} does not say {', '.join(unsaid)}",
                    )
                )
    return errors
