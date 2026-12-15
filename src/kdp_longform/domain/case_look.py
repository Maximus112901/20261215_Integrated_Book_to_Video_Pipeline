"""The look of one case, as data a render worker can carry (ADR 0016).

A case with no `theme.json` has no `CaseLook`, and the video then draws as it did before.
"""

from dataclasses import dataclass, field

from kdp_longform.domain.art import CharacterRig


def with_room(drawn: tuple[str, ...], room: str, behind_puzzles: bool) -> tuple[str, ...]:
    """The backdrops of a case, opening first. A pack's case room takes the opening one, and
    those of the puzzles too when `behind_puzzles` (ADR 0019)."""
    if not room:
        return drawn
    taken = len(drawn) if behind_puzzles else 1
    return (room,) * taken + drawn[taken:]


@dataclass(frozen=True)
class CaseLook:
    case_slug: str
    palette: str
    setting_type: str
    frame_style: str  # the motif at the edge of the right-hand panel
    backdrops: tuple[str, ...]  # PNG paths: the opening first, then one per puzzle of the video
    portraits: dict[str, str] = field(default_factory=dict)  # suspect name -> PNG path
    motif: str = ""  # PNG of the case's recurring character, "" for a family with none
    motif_puzzles: tuple[int, ...] = ()  # video puzzle numbers whose clue scene shows the motif
    figures: dict[str, str] = field(default_factory=dict)  # expression -> PNG of the detective
    # A rig with poses and faces of its own: the clue scenes draw it live (ADR 0020).
    detective: CharacterRig | None = None
    face_names: dict[str, str] = field(default_factory=dict)  # planner face -> rig expression
    dog_states: dict[str, str] = field(default_factory=dict)  # `acting.dog_key` -> PNG
    # suspect name -> `acting.card_key` -> PNG. Empty: the cards are the still `portraits`
    card_states: dict[str, dict[str, str]] = field(default_factory=dict)
    # suspect name -> `acting.card_key` -> PNG of the whole figure, for the closing screen
    body_states: dict[str, dict[str, str]] = field(default_factory=dict)
    # suspect name -> prop, from theme.json. A prop cold open compares the suspects by it.
    suspect_props: dict[str, str] = field(default_factory=dict)

    def backdrop(self, number: int) -> str:
        """The backdrop of video puzzle `number`. 0 is the establishing backdrop."""
        return self.backdrops[number if 0 <= number < len(self.backdrops) else 0]
