"""Builds the plan of one case file puzzle round from the book. All story text is the pack's."""

from collections.abc import Sequence

from pack_contract.book import Book, Puzzle, puzzles_of
from pack_contract.errors import PackError
from pack_contract.story import Mystery

from kdp_longform.application.still_round import find_puzzle, find_video_grid
from kdp_longform.domain.case_round import CaseRoundPlan, plan_case_timeline
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import CaseRoundSettings


def find_mystery(book: Book, number: int) -> tuple[Mystery, list[Puzzle]]:
    """A mystery that a case file video can show, with its puzzles in book order."""
    mysteries = book.story.mysteries if book.story else ()
    mystery = next((item for item in mysteries if item.number == number), None)
    if mystery is None:
        raise PackError("mystery", f"the book has no mystery {number}")
    if not mystery.has_narrative:
        raise PackError("mystery", f"mystery {number} has no narrative text")
    return mystery, puzzles_of(book.puzzles, number)


def plan_case_round(
    book: Book,
    position: int,
    grid_id: str | None,
    timings: CaseRoundSettings,
    *,
    solve_s: float | None = None,
    spotlights: Sequence[str] = (),
    leftover_guess: bool = False,
    countdown_s: float = 0.0,
) -> CaseRoundPlan:
    """`solve_s` replaces the profile's timer. It exists for short test renders. Spotlight words
    replace the free solve, and a word that the grid does not place is a `PackError`."""
    puzzle = find_puzzle(book, position)
    if puzzle.case is None or book.story is None:
        raise PackError("puzzle", f"puzzle {position} is not a case file puzzle")
    mystery, puzzles = find_mystery(book, puzzle.case.mystery)
    own = [item.position for item in puzzles]
    index = own.index(position)
    grid = find_video_grid(puzzle, grid_id)
    if solve_s is None:
        if grid.size not in timings.solve_s:
            raise PlanError(f"the case file profile has no solve_s for {grid.size} cells")
        solve_s = timings.solve_s[grid.size]
    elif not 0 < solve_s <= max(timings.solve_s.values()):
        raise PlanError(
            f"the solve time must be above 0 and at most {max(timings.solve_s.values())}"
        )
    return plan_case_timeline(
        grid,
        puzzle.words,
        puzzle.case.missing_word,
        puzzle.case.clue,
        mystery.beats[index],
        title=f"Puzzle {index + 1} of {len(own)}",
        subtitle=f"{mystery.port} · {puzzle.subtheme}",
        timings=timings,
        solve_s=solve_s,
        spotlight_words=spotlights,
        leftover_guess=leftover_guess,
        countdown_s=countdown_s,
    )
