"""One timed mini game between puzzles (ADR 0016). Everything in it comes from the case's data."""

from dataclasses import dataclass

# Type -> chapter title. "odd_one_out" and "coordinate" are older games with their own plans.
GAME_TITLES = {
    "lineup": "Suspect lineup",
    "spot_difference": "Spot the difference",
    "scrambled": "Scrambled clue",
    "missing_letters": "Missing letters",
    "which_room": "Which room?",
}
MAX_GAME_S = 30.0


@dataclass(frozen=True)
class GamePlan:
    kind: str  # a key of GAME_TITLES
    question: str
    answer: str  # what the screen names after the countdown
    sentence: str = ""  # lineup and which room: a pack clue with the name blanked
    letters: str = ""  # scrambled letters, or a word with blanks
    cards: tuple[str, ...] = ()  # lineup: the suspects. which room: the places
    answer_index: int = -1  # the card that lights
    rows: tuple[str, ...] = ()  # spot the difference: a crop of the pack's grid
    changed_rows: tuple[str, ...] = ()  # the same crop with other letters
    changed: tuple[tuple[int, int], ...] = ()
