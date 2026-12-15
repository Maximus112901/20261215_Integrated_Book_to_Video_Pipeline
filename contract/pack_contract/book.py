"""A book as the video pack describes it. Every field comes from `video_pack.json` (ADR 0002)."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from pack_contract.character import Character
from pack_contract.story import Story

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def is_valid_slug(slug: str) -> bool:
    return SLUG_PATTERN.fullmatch(slug) is not None


def grid_form(display_word: str) -> str:
    """The form a word takes inside a grid: no spaces or hyphens, upper case."""
    return "".join(display_word.replace("-", " ").split()).upper()


@dataclass(frozen=True)
class Placement:
    word: str  # grid form, as in the pack
    display: str  # display form from the puzzle's word list
    row: int
    col: int
    dr: int
    dc: int

    def cells(self) -> list[tuple[int, int]]:
        return [(self.row + self.dr * i, self.col + self.dc * i) for i in range(len(self.word))]


@dataclass(frozen=True)
class Grid:
    grid_id: str
    source: str  # "print" or "video"
    size: int
    difficulty: str
    seed: int
    rows: tuple[str, ...]
    placements: tuple[Placement, ...]

    def letters_at(self, cells: Iterable[tuple[int, int]]) -> str:
        return "".join(self.rows[row][col] for row, col in cells).upper()

    def spelled_by(self, placement: Placement) -> str:
        return self.letters_at(placement.cells())


@dataclass(frozen=True)
class CaseData:
    """What a case file puzzle adds. The same values hold for every grid of the puzzle."""

    mystery: int  # number of the mystery in `Story.mysteries`
    missing_word: str  # the listed word that is in no grid
    clue: str  # the sentence the unused cells spell


@dataclass(frozen=True)
class Puzzle:
    position: int
    type: str  # "wordsearch" or "casefile"
    subtheme: str
    words: tuple[str, ...]  # display forms, in printed order
    grids: tuple[Grid, ...]
    case: CaseData | None = None  # set for "casefile" puzzles, and only for them


@dataclass(frozen=True)
class AssetRef:
    role: str
    path: str  # relative to the factory project root
    sha256: str
    licence_path: str | None  # relative to the factory root; None: imported, never drawn
    mystery: int | None = None  # the case of a case picture, in a format 3 pack
    video_use: bool | None = None  # of a format 5 case picture; None: the pack does not say


@dataclass(frozen=True)
class FileRef:
    """A file the pack names that no video draws, such as a sprite sheet kept for reference."""

    path: str
    sha256: str
    licence_path: str


@dataclass(frozen=True)
class Book:
    slug: str
    title: str
    theme: str
    grid_size: int
    difficulty: str
    seed: int
    puzzles: tuple[Puzzle, ...]
    assets: tuple[AssetRef, ...]
    # Present when the book has case file puzzles.
    story: Story | None = None
    # Video grids the factory could not place. They are absent, not an error.
    skipped_grid_ids: tuple[str, ...] = ()
    # Rigged characters from `assets.characters`. Empty when the pack has none.
    characters: tuple[Character, ...] = ()
    # Faults that do not stop the import, such as an unknown key. Shown to the owner.
    warnings: tuple[str, ...] = field(default=(), compare=False)
    # What format 3 adds (ADR 0017). A format 2 pack leaves all of these empty.
    amazon_url: str = ""
    series_line: str | None = None
    puzzle_count: int = 0  # of the whole printed book, which case packs hold only in part
    mystery_count: int = 0
    book_only_remaining: int | None = None  # set for a book that came as case packs
    export_hashes: tuple[str, ...] = ()  # of the factory's book.json and interior.pdf
    format_version: int = 2
    sheets: tuple[FileRef, ...] = ()  # format 4 sprite sheets
    # Format 6 (ADR 0005): cases marked for video that have no new pack. Their older pack, if the
    # folder still holds one, is read as it is. Empty for a book with no index.
    held_cases: tuple[int, ...] = ()
    # Files that only a held case's older pack names. A newer export may have changed them, so a
    # missing or changed one is a warning at import, not an error.
    lenient_paths: frozenset[str] = field(default=frozenset(), compare=False)

    @property
    def detective(self) -> Character | None:
        return next((item for item in self.characters if item.role == "detective"), None)

    @property
    def companion(self) -> Character | None:
        return next((item for item in self.characters if item.role == "companion"), None)

    def suspects_of(self, mystery: int) -> tuple[Character, ...]:
        return tuple(item for item in self.characters if item.mystery == mystery)

    @property
    def filmed(self) -> tuple[int, ...]:
        """The cases the factory marked `video`. Empty when the pack does not say."""
        if self.book_only_remaining is None or self.story is None:
            return ()
        return tuple(mystery.number for mystery in self.story.mysteries)

    @property
    def total_puzzles(self) -> int:
        return self.puzzle_count or len(self.puzzles)

    @property
    def total_mysteries(self) -> int:
        return self.mystery_count or (len(self.story.mysteries) if self.story else 0)


def puzzles_of(puzzles: Iterable[Puzzle], mystery: int) -> list[Puzzle]:
    """The puzzles of one mystery, in book order."""
    own = [puzzle for puzzle in puzzles if puzzle.case and puzzle.case.mystery == mystery]
    return sorted(own, key=lambda puzzle: puzzle.position)


def attribution_badge(book: Book) -> str:
    """The badge text the domain rules fix. The title comes only from the pack."""
    return f"From: {book.title} on Amazon"
