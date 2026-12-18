"""Turns a story book's saved lists and cases into what the build needs (ADR 0019, item 5).

Pure: it gets the rows, not the session, so `store.py` can call it without a cycle. The boxes and
the letter positions are chosen here, from the book's seed, and handed to `core/` as plain numbers.
"""

from random import Random

from puzzlebook.content.cases import clue_names, rendered_clues
from puzzlebook.core.models import Book, ContentItem, PuzzleContent
from puzzlebook.core.seeds import puzzle_seed
from puzzlebook.core.story_shape import StoryMystery, StoryPrologue, StoryShape, StoryWording
from puzzlebook.puzzles.casefile import clue_letters
from puzzlebook.story import assign_boxes, load_pack, phrase_letters, stuck_letters
from puzzlebook.story.pack import NO_PROP

# Section 1 of the seed space is the story layer; section 0 is the puzzles themselves.
FINAL_PUZZLE_SECTION = 1


def _prologue_of(value: dict) -> StoryPrologue | None:
    """The stored prologue of a mystery, trimmed to what the pages draw."""
    stored = value.get("prologue")
    if not stored:
        return None
    keys = StoryPrologue.model_fields.keys()
    return StoryPrologue(**{key: stored[key] for key in keys if key in stored})


def _extra_lists(value: dict) -> list[tuple[str, list[str]]]:
    """The motives, times and methods of a stored mystery, under their printed headings."""
    headings = (("Motives", "motives"), ("Times", "windows"), ("Methods", "methods"))
    return [(heading, value[key]) for heading, key in headings]


def _puzzle_tags(value: dict) -> list[list[str]] | None:
    """The prop tags each clue calls for: its place and item names' tags, never the 'plain' tag.
    Suspects have no tag, so a clue naming only a suspect gets none."""
    if "place_tags" not in value or "item_tags" not in value:
        return None
    tag_of = {
        name.casefold(): tag
        for names, tags in (
            (value["places"], value["place_tags"]),
            (value["items"], value["item_tags"]),
        )
        for name, tag in zip(names, tags, strict=True)
    }
    return [
        list(
            dict.fromkeys(
                tag
                for name in clue_names(clue)
                if (tag := tag_of.get(name.casefold())) and tag != NO_PROP
            )
        )
        for clue in value["clues"]
    ]


def story_content(
    book: Book, items: list[ContentItem], cases: list[ContentItem]
) -> tuple[list[PuzzleContent], StoryShape]:
    """The case file puzzles and the story pages of a book whose lists and cases are all saved.

    Raises ValueError, naming what is missing, when they are not: a half-written story is never
    built into a book.
    """
    pack = load_pack(book.story_pack or "").pack
    per_mystery = pack.puzzles_per_mystery
    if len(items) % per_mystery:
        raise ValueError(
            f"{len(items)} lists do not divide into mysteries of {per_mystery}; resize the book"
        )
    count = len(items) // per_mystery
    by_position = {case.position: case for case in cases}
    absent = [part for part in range(count + 1) if part not in by_position]
    if absent:
        raise ValueError(f"Cases still to save (part 0 is the finale): {absent}")

    puzzles: list[PuzzleContent] = []
    sentences: list[str] = []
    mysteries: list[StoryMystery] = []
    for number in range(1, count + 1):
        value = by_position[number].value
        clues = rendered_clues(pack, value)
        if len(clues) != per_mystery or len(value["missing_words"]) != per_mystery:
            raise ValueError(
                f"Mystery {number} does not have {per_mystery} clues and missing words"
            )
        first = (number - 1) * per_mystery
        for offset in range(per_mystery):
            item = items[first + offset]
            puzzles.append(
                PuzzleContent(
                    subtheme=item.subtheme,
                    words=item.value,
                    missing_word=value["missing_words"][offset],
                    clue=clues[offset],
                )
            )
        sentences += clues
        mysteries.append(
            StoryMystery(
                port=value["port"],
                suspects=value["suspects"],
                places=value["places"],
                items=value["items"],
                extra_lists=_extra_lists(value) if pack.full_board else [],
                hints=value["hints"],
                first_puzzle=first,
                puzzle_count=per_mystery,
                opening=value.get("opening"),
                beats=value.get("beats"),
                reveal=value.get("reveal"),
                puzzle_tags=_puzzle_tags(value),
                prologue=_prologue_of(value),
            )
        )

    finale = by_position[0].value
    letters = phrase_letters(finale["phrase"])
    if len(letters) != len(puzzles):
        raise ValueError(
            f"The finale phrase has {len(letters)} letters but the book has {len(puzzles)} puzzles"
        )
    # Seeded, so the same book gives the same boxes; fixed, because a build must not move them.
    chosen = assign_boxes(
        finale["phrase"], sentences, Random(puzzle_seed(book.seed, FINAL_PUZZLE_SECTION, 0))
    )
    if chosen is None:
        stuck = stuck_letters(finale["phrase"], sentences)
        raise ValueError(
            f"The final puzzle cannot be filled from these clues (no clue holds: {stuck or 'none'})"
        )
    # The first place the box's letter occurs in the puzzle's own clue: a rule the owner can check.
    boxes = [
        (clue_letters(sentence).index(letters[box]) + 1, box + 1)
        for box, sentence in zip(chosen, sentences, strict=True)
    ]
    shape = StoryShape(
        mysteries=mysteries,
        wording=pack.pages or StoryWording(),
        boxes=boxes,
        phrase=finale["phrase"],
        confession=finale["confession"],
        detective=finale.get("detective"),
        prologue=finale.get("prologue"),
        epilogue=finale.get("epilogue"),
    )
    return puzzles, shape
