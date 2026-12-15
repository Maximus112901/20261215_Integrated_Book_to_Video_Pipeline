"""What an item card on the case board shows at one moment (ADR 0010). Pure rules.

A card is struck only for a `not_weapon` fact, as a name is. A `not_carried` fact adds a note and
nothing else. A card whose item is a later puzzle's missing word is locked: dark, pixelated and
nameless until that puzzle's board, where it sharpens.
"""

from collections.abc import Sequence

from kdp_longform.domain.art_motion import ramp
from kdp_longform.domain.case_board import BoardClue

LOCKED_NAME = "???"


def card_sharpness(
    unlock: int | None,
    shown: int,
    first_new_clue: int,
    highlight_new: bool,
    t: float,
    sharpen_s: float,
) -> float:
    """0 is locked, 1 is sharp. `shown` clues are on the board and the clues from
    `first_new_clue` on are new. Only a board that follows a puzzle (`highlight_new`) sharpens a
    card, and it does so from the start of the screen. Other boards show it locked or sharp."""
    if unlock is None:
        return 1.0
    if unlock >= shown:
        return 0.0
    if highlight_new and unlock >= first_new_clue:
        return ramp(0.0, 1.0, sharpen_s).value_at(t)
    return 1.0


def not_carried_by(
    clues: Sequence[BoardClue],
    first_new_clue: int,
    appeared: Sequence[float] | None,
    item: str,
) -> tuple[str, ...]:
    """The suspects that clues on the board say did not carry `item`, in clue order. With
    `appeared` None every clue counts, which gives the longest note the board can show."""
    suspects: list[str] = []
    for index, clue in enumerate(clues):
        if clue.not_carried is None or clue.not_carried[0] != item:
            continue
        new = index - first_new_clue
        if appeared is not None and new >= 0 and appeared[new] <= 0:
            continue
        if clue.not_carried[1] not in suspects:
            suspects.append(clue.not_carried[1])
    return tuple(suspects)
