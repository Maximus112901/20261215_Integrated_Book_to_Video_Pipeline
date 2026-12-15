"""Timeline plugin (ADR 0012): put the events in order from clues. The clues leave one order.

The rule that counts orders lives in `pack_contract.timeline`, so the video reads a timeline by
the same rule. The plugin sees only content, a seeded RNG and a box, like every plugin.
"""

from random import Random

from pack_contract.timeline import (
    MAX_EVENTS,
    MIN_EVENTS,
    clue_sentence,
    orders_fitting,
    timeline_problem,
)
from pydantic import BaseModel

from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, ContentSpec, Puzzle, Rect, register

TITLE = "Put the events in order"
SLOT_COLUMNS = 2
LINE_GAP_PT = 5


class TimelineParams(BaseModel):
    # From the pipeline, as for the word search: the plugin never reads config.
    min_font_pt: float = 7.0
    list_font_pt: float = 11.0
    max_attempts: int = 50


def _candidate_clues(order: list[int], rng: Random) -> list[tuple]:
    """Every true clue of the hidden order, in a seeded order. `order[i]` is the event at i."""
    clues: list[tuple] = [("first", order[0]), ("last", order[-1])]
    for i, earlier in enumerate(order):
        for later in order[i + 1 :]:
            clues.append(("before", earlier, later))
        if i + 1 < len(order):
            clues.append(("right_after", earlier, order[i + 1]))
    rng.shuffle(clues)
    return clues


def _minimal_clues(count: int, order: list[int], rng: Random) -> list[tuple]:
    """Add true clues until one order fits, then drop any clue the others make unnecessary."""
    chosen: list[tuple] = []
    for clue in _candidate_clues(order, rng):
        chosen.append(clue)
        if len(orders_fitting(count, chosen)) == 1:
            break
    for clue in list(chosen):
        rest = [other for other in chosen if other != clue]
        if len(orders_fitting(count, rest)) == 1:
            chosen = rest
    return chosen


class Timeline:
    id = "timeline"
    name = "Timeline Puzzle"
    content_spec = ContentSpec(kind="words", per_puzzle=5, min_len=3, max_len=10)
    params_model = TimelineParams
    puzzles_per_page = 1
    solutions_per_page = 4

    def generate(self, params: TimelineParams, content: list[str] | None, rng: Random) -> Puzzle:
        names = list(content or [])
        if not MIN_EVENTS <= len(names) <= MAX_EVENTS:
            raise ValueError(f"A timeline needs {MIN_EVENTS} to {MAX_EVENTS} events")
        for name in names:
            if not (name.isascii() and name.isalpha() and name.isupper()):
                raise ValueError(f"Event {name!r} must be letters A-Z only")
        if len(set(names)) != len(names):
            raise ValueError("Events must be unique within a puzzle")
        count = len(names)
        order = list(range(count))
        rng.shuffle(order)
        clues = _minimal_clues(count, order, rng)
        problem = timeline_problem(count, clues)
        if problem:  # cannot happen for true clues, but a stored puzzle must never be unsound
            raise ValueError(problem)
        rng.shuffle(clues)
        return Puzzle(
            type_id=self.id,
            seed=0,
            params=params.model_dump(),
            data={
                "events": names,
                "clues": [list(clue) for clue in clues],
                "order": [names[event] for event in order],
            },
        )

    def render(self, puzzle: Puzzle, canvas, box: Rect, solution: bool) -> None:
        params = TimelineParams(**puzzle.params)
        size = params.list_font_pt
        if size < params.min_font_pt:
            raise ValueError(f"Text would be {size} pt, under the {params.min_font_pt} pt minimum")
        names, order = puzzle.data["events"], puzzle.data["order"]
        y = box.y + box.height - size
        canvas.setFont(BOLD_FONT, size + 1)
        canvas.drawString(box.x, y, TITLE)
        y -= size + LINE_GAP_PT * 2
        canvas.setFont(BODY_FONT, size)
        if not solution:
            for number, clue in enumerate(puzzle.data["clues"], start=1):
                line = f"{number}. {clue_sentence(tuple(clue), names)}"
                canvas.drawString(box.x, y, line)
                y -= size + LINE_GAP_PT
            y -= LINE_GAP_PT
            canvas.drawString(box.x, y, "Events: " + ", ".join(sorted(names)))
            y -= size + LINE_GAP_PT * 2
        column = box.width / SLOT_COLUMNS
        for position in range(len(order)):
            row, col = divmod(position, SLOT_COLUMNS)
            text = f"{position + 1}. " + (order[position] if solution else "_" * 14)
            canvas.drawString(box.x + col * column, y - row * (size + LINE_GAP_PT * 2), text)


TIMELINE = register(Timeline())
