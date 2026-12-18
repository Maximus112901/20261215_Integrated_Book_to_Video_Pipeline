"""What the story pages need, as plain data (ADR 0019, item 5).

`content/` builds this from the saved cases and hands it to `core/`, so `core/` never imports a
plugin or a story pack. Pure: no database, no drawing.
"""

import math
from string import Formatter

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Three hints of up to 240 characters each, for two mysteries, are the most one page holds at 11 pt.
HINTS_PER_PAGE = 2
HINT_LABEL_COUNT = 3  # a nudge, a strong hint, the answer
# Two reveals of up to 500 characters each are the most one page holds at 11 pt (ADR 0021).
REVEALS_PER_PAGE = 2


def _placeholders(text: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(text) if name is not None}


class StoryWording(BaseModel):
    """The printed words of the story pages. The defaults are the wording every book built before
    story packs had a [pages] section used, so a pack without one prints the same bytes (NFR-2).

    A pack fills this from its [pages] section; `core/` only ever sees the finished values.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    howto_heading: str = "How to Play"
    howto_lines: tuple[str, ...] = (
        "Each case is a mystery with five suspects, five places and five items. They are listed "
        "on the case board before its puzzles.",
        "In every puzzle, find the words in the list. One word in the list is not in the grid; it "
        "is a name from the case board.",
        "The cells that no word uses spell a clue. Read them row by row, from left to right.",
        "Use the clues to cross names off the case board. When one suspect, one place and one "
        "item are left, write them on the verdict page.",
        "Every puzzle also gives you one letter and a box number for the final puzzle.",
    )
    board_heading: str = "Case {number}: {port}"
    board_intro: str = "Cross off every name that a clue rules out. The names left are the answer."
    verdict_heading: str = "Case {number}: Verdict"
    finale_heading: str = "The Final Puzzle"
    finale_intro: str = (
        "Each puzzle told you one letter and a box number. Write each letter in its box. Then "
        "read the boxes in order to learn the secret."
    )
    hints_heading: str = "Hints"
    hint_labels: tuple[str, ...] = Field(
        default=("Nudge", "Stronger hint", "The answer"),
        min_length=HINT_LABEL_COUNT,
        max_length=HINT_LABEL_COUNT,
    )
    confession_heading: str = "The Final Answer"
    # Printed only when the cases carry narrative text (ADR 0021), so older books are unchanged.
    prologue_heading: str = "Prologue"
    opening_heading: str = "Case {number}: How It Began"
    reveals_heading: str = "Case Closed: What Happened"
    epilogue_heading: str = "Epilogue"
    # The lead-in of the listing's list of mystery settings; the era books say "Eras" because
    # nothing in them is a port.
    listing_settings: str = "Ports of call"
    # Printed only for a case with a silhouette prologue (root ADR 0010).
    prologue_scene_heading: str = "Case {number}: Prologue"
    notice_heading: str = "Case {number}: What Did You Notice?"
    notice_things: str = "Write down three things you saw."
    notice_suspects: str = "Which suspects could the figure be?"
    notice_keep: str = "Keep this page. You will need it at the end."
    verdict_look_back: str = "Look back at the prologue before you choose."
    ending_figure: str = "The figure in the prologue was {figure}. The {detail} fits {fits}."
    ending_ruled_out: str = "The {detail} rules out {names}."

    @field_validator("*")
    @classmethod
    def _no_empty_text(cls, value):
        # An empty heading would print as a blank tab; the page code has no fallback on purpose.
        texts = [value] if isinstance(value, str) else list(value)
        if not texts or any(not text.strip() or "\n" in text for text in texts):
            raise ValueError("must be non-empty one-line text")
        return value

    @model_validator(mode="after")
    def _placeholders_are_known(self) -> "StoryWording":
        # A heading may leave a field out but never name one the page cannot fill (a KeyError at
        # build time is worse than a refused pack).
        allowed = {
            "board_heading": {"number", "port"},
            "verdict_heading": {"number"},
            "opening_heading": {"number", "port"},
            "prologue_scene_heading": {"number", "port"},
            "notice_heading": {"number"},
            "ending_figure": {"figure", "detail", "fits"},
            "ending_ruled_out": {"detail", "names"},
        }
        for name in type(self).model_fields:
            values = getattr(self, name)
            for text in [values] if isinstance(values, str) else values:
                if not _placeholders(text) <= allowed.get(name, set()):
                    fields = sorted(allowed.get(name, set())) or "none"
                    raise ValueError(f"{name}: only these braces are allowed: {fields}")
        return self


class StoryPrologue(BaseModel):
    """The silhouette prologue of one case, as plain data for the pages (root ADR 0010)."""

    model_config = ConfigDict(frozen=True)

    victim: str
    time: str
    place: str
    figure: str
    detail: str  # a trait tag: the one the silhouette shows
    traits: dict[str, list[str]]  # per suspect
    planted: str
    two_meaning: str
    kind: str  # "culprit" or "fake_out"
    text: str | None = None  # prose mode
    panels: list[str] | None = None  # panels mode

    @property
    def fits(self) -> list[str]:
        """The suspects who show the detail, in the board's order."""
        return [name for name, tags in self.traits.items() if self.detail in tags]


class StoryMystery(BaseModel):
    model_config = ConfigDict(frozen=True)

    port: str
    suspects: list[str]
    places: list[str]
    items: list[str]
    # Further (heading, names) lists of a full board: motives, times, methods. Empty otherwise.
    extra_lists: list[tuple[str, list[str]]] = []
    hints: list[str]  # a nudge, a strong hint, the answer
    first_puzzle: int  # book-wide, 0-based
    puzzle_count: int
    # Narrative text (ADR 0021); None for a mystery saved without it. Printed from step 9d.
    opening: str | None = None
    beats: list[str] | None = None  # one per puzzle
    reveal: str | None = None
    # Per puzzle, the prop tags of the places and items its clue names (ADR 0021, item 9); None for
    # a mystery saved without narrative, which keeps the seeded props only.
    puzzle_tags: list[list[str]] | None = None
    # The silhouette prologue (root ADR 0010); None for a mystery saved without one.
    prologue: StoryPrologue | None = None


class StoryShape(BaseModel):
    model_config = ConfigDict(frozen=True)

    mysteries: list[StoryMystery]
    wording: StoryWording = StoryWording()
    # One (letter position in the puzzle's clue, box in the final puzzle) pair per puzzle, 1-based
    # and in book order: the page prints "letter k goes in box n".
    boxes: list[tuple[int, int]]
    phrase: str
    confession: str
    detective: str | None = None
    prologue: str | None = None
    epilogue: str | None = None
    # How many cases one hint or reveal page holds. Large print holds fewer (ADR 0035), because
    # the same text takes more room; the defaults are the counts every earlier book used.
    hints_per_page: int = HINTS_PER_PAGE
    reveals_per_page: int = REVEALS_PER_PAGE


def mystery_of(story: StoryShape, puzzle_index: int) -> tuple[int, StoryMystery] | None:
    """The 0-based number and mystery a book-wide 0-based puzzle belongs to."""
    for number, mystery in enumerate(story.mysteries):
        if mystery.first_puzzle <= puzzle_index < mystery.first_puzzle + mystery.puzzle_count:
            return number, mystery
    return None


def prop_tags(story: StoryShape) -> set[str]:
    """Every prop tag the book's clues call for."""
    return {
        tag for mystery in story.mysteries for tags in mystery.puzzle_tags or [] for tag in tags
    }


def prologue_numbers(story: StoryShape) -> list[int]:
    """The 0-based mysteries that open with a silhouette prologue."""
    return [index for index, mystery in enumerate(story.mysteries) if mystery.prologue]


def revealed(story: StoryShape) -> list[int]:
    """The 0-based mysteries that have a reveal to print."""
    return [index for index, mystery in enumerate(story.mysteries) if mystery.reveal]


def opening_numbers(story: StoryShape) -> list[int]:
    """The 1-based mysteries that have an opening page."""
    return [number for number, mystery in enumerate(story.mysteries, start=1) if mystery.opening]


def story_page_count(story: StoryShape) -> int:
    """Case board and verdict per mystery, the final puzzle, the hint ladder, the confession, and
    (only with narrative text) a prologue, an opening per mystery and the reveals."""
    hint_pages = math.ceil(len(story.mysteries) / story.hints_per_page)
    base = 2 * len(story.mysteries) + 1 + hint_pages + 1
    reveal_pages = math.ceil(len(revealed(story)) / story.reveals_per_page)
    openings = len(opening_numbers(story))
    scenes = 2 * len(prologue_numbers(story))  # a scene page and a notice page per case
    return base + (1 if story.prologue else 0) + openings + reveal_pages + scenes


def printed_page_count(page_count: int, story: StoryShape | None) -> int:
    """The book's page total: the planned puzzle section plus the story pages, rounded up to even
    because KDP prints sheets of two pages. Without a story it is the planned count."""
    if story is None:
        return page_count
    total = page_count + story_page_count(story)
    return total + total % 2
