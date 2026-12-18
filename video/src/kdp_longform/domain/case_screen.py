"""One full-width screen of a case file video as a timeline. Pure functions of time."""

from dataclasses import dataclass

from kdp_longform.domain.case_board import BoardClue
from kdp_longform.domain.cold_open_plan import PovColdOpenPlan
from kdp_longform.domain.mini_game import GamePlan
from kdp_longform.domain.pose import Pose

BOARD_SLOTS = ("suspect", "place", "item")


@dataclass(frozen=True)
class CaseScreenPlan:
    # "opening", "board", "hint", "solution", "outro", "pov_cold_open" or "odd_one_out" (a game).
    # "book" (the mention) and "end" show the cover, so they exist only for a book with a cleared
    # cover.
    kind: str
    title: str  # header text
    subtitle: str
    duration_s: float
    build_s: float = 0.0  # new things appear one after another within this time
    appear_s: float = 0.0  # how long one thing takes to appear, such as a cross-out line
    lead: str = ""  # hook, solution headline or outro line
    text: str = ""  # opening text, hint or reveal text
    names: tuple[tuple[str, ...], ...] = ()  # board lists in BOARD_SLOTS order
    clues: tuple[BoardClue, ...] = ()
    first_new_clue: int = 0  # clues before this one are on the board from the start
    highlight_new: bool = False  # the new clues stand out, as after a puzzle
    # A board that goes back to clues (an act break, a reveal step). The fair play check counts
    # only the boards that follow a puzzle.
    recap: bool = False
    lit_clues: tuple[int, ...] = ()  # when set, exactly these clues stand out
    board_rows: int = 0  # clues of the whole mystery, so a clue keeps its place on every board
    answer: tuple[tuple[str, str], ...] = ()  # solution: (label, name)
    # Item cards on a board (ADR 0010): one tag and one unlock per item, in the item list order.
    # The unlock is the index of the puzzle whose missing word is the item, or None.
    item_tags: tuple[str, ...] = ()
    item_unlocks: tuple[int | None, ...] = ()
    # Odd one out: the four words (the letters A to D), the index of the odd one, and when it shows.
    options: tuple[str, ...] = ()
    odd_index: int = -1
    answer_at_s: float = 0.0
    # A clue scene (ADR 0016): what the clue names as (slot, name), the detective's pose, and
    # whether the case's recurring character shows.
    subjects: tuple[tuple[str, str], ...] = ()
    pose: Pose | None = None
    motif: bool = False
    speaking: tuple[float, float] | None = None  # when the case note is said
    aside: str = ""  # a themed board after a puzzle: the question that keeps score
    game: GamePlan | None = None  # kind "game"
    culprit: str = ""  # outro: shown full body when the case has the suspect's figure
    icons: tuple[str, ...] = ()  # roadmap: one icon per label in `options` (ADR 0021)
    # Kind "pov_cold_open": the masked opening, the flash or the replay (ADR 0023). On a board:
    # only its mode and kind are read, for the beat-7 still card.
    pov_cold_open: PovColdOpenPlan | None = None
    flourish: bool = False  # the vote and the reveal get a slanted swipe and burst lines

    @property
    def appearing(self) -> int:
        """How many things appear during the screen."""
        if self.kind == "board":
            if self.clues:
                return len(self.clues) - self.first_new_clue
            return sum(len(column) for column in self.names)
        if self.kind == "solution":
            return len(self.answer) + 1  # the reveal text comes last
        if self.kind in ("odd_one_out", "ranks", "roadmap"):
            return len(self.options)
        if self.kind == "opening" and self.names:
            return len(self.names[0])  # the suspect cards
        return 0


@dataclass(frozen=True)
class CaseScreenState:
    remaining_s: float
    appeared: tuple[float, ...]  # per appearing thing: 0 is hidden, 1 is complete


def screen_state_at(plan: CaseScreenPlan, t: float) -> CaseScreenState:
    count = plan.appearing
    appeared: tuple[float, ...] = ()
    if count:
        step = plan.build_s / count
        draw = min(step, plan.appear_s) if plan.appear_s else step
        appeared = tuple(min(1.0, max(0.0, (t - i * step) / draw)) for i in range(count))
    return CaseScreenState(max(0.0, plan.duration_s - t), appeared)
