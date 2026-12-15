"""The facts of one killer's POV cold open, from the factory's sheet (ADR 0023, factory ADR 0043).

The sheet is the only source of these facts. Nothing here reads a file.
"""

from dataclasses import dataclass

CULPRIT, FAKE_OUT = "culprit", "fake_out"
# The six parts of a silhouette line, in the factory's order.
SILHOUETTE_PARTS = ("height", "build", "hair outline", "hat", "clothing shape", "carried prop")
# The factory refuses these words in a sheet (its check 13). The cold open's own text refuses
# them too, because the hidden figure must not get a gender.
GENDERED_PRONOUNS = ("he", "him", "his", "himself", "she", "her", "hers", "herself")


@dataclass(frozen=True)
class Fact:
    text: str  # without the ` (added)` mark
    added: bool  # the case does not hold this fact: the factory added it, and the owner approved


@dataclass(frozen=True)
class ColdOpenFacts:
    kind: str  # CULPRIT or FAKE_OUT
    victim: Fact
    location: Fact
    time: Fact
    weapon_or_object: Fact
    culprit: str
    pov_figure: str
    frame_target: str
    motive_moment: Fact
    reaction_shock: Fact
    reaction_curse: Fact
    reaction_plan: Fact
    silhouettes: tuple[tuple[str, tuple[str, ...]], ...]  # (suspect, SILHOUETTE_PARTS values)
    shared_traits: tuple[str, ...]
    warning: str  # "" when the sheet has none
    planted_clue: str  # "none", or text the owner judged when approving the sheet

    def silhouette(self, suspect: str) -> tuple[str, ...]:
        return dict(self.silhouettes)[suspect]

    def shared_parts(self) -> frozenset[str]:
        """The `SILHOUETTE_PARTS` of the POV figure whose trait is in `SHARED_TRAITS`."""
        own = self.silhouette(self.pov_figure)
        return frozenset(
            part
            for part, trait in zip(SILHOUETTE_PARTS, own, strict=True)
            if trait in self.shared_traits
        )
