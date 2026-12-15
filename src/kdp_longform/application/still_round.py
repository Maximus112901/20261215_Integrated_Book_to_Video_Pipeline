"""Builds a one-round plan for a single puzzle grid. Used by `still` to preview the look."""

from kdp_longform.domain.book import Book, Grid, Puzzle
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.round_plan import LEVELS, RoundPlan, plan_round
from kdp_longform.domain.settings import VideoSettings


def find_puzzle(book: Book, position: int) -> Puzzle:
    puzzle = next((item for item in book.puzzles if item.position == position), None)
    if puzzle is None:
        raise PackError("puzzle", f"the book has no puzzle {position}")
    return puzzle


def find_video_grid(puzzle: Puzzle, grid_id: str | None) -> Grid:
    """The named grid, printed or video, or the puzzle's first video grid when none is named."""
    for grid in puzzle.grids:
        if grid.grid_id == grid_id or (grid_id is None and grid.source == "video"):
            return grid
    raise PackError("grid", f"puzzle {puzzle.position} has no matching grid")


def plan_still_round(
    book: Book,
    position: int,
    grid_id: str | None,
    level: str,
    target_count: int,
    settings: VideoSettings,
) -> RoundPlan:
    if level not in LEVELS:
        raise PackError("level", f"must be one of {', '.join(LEVELS)}")
    puzzle = find_puzzle(book, position)
    grid = find_video_grid(puzzle, grid_id)
    words = [placement.word for placement in grid.placements][:target_count]
    return plan_round(
        grid,
        words,
        level,
        title=level.replace("_", " ").capitalize(),
        subtitle=f"Puzzle {position} · {puzzle.subtheme}",
        pacing=settings.pacing,
        timer=settings.timer,
    )
