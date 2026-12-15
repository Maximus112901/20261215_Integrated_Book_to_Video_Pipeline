"""The mysteries of a case file book, as the video pack describes them.

There is no field for the finale: a case file video never shows it (ADR 0009), so it is not loaded.
"""

import re
from dataclasses import dataclass

# Fact kind -> the board lists its names come from, in order. The factory's list is closed.
FACT_SLOTS = {
    "at": ("suspect", "place"),
    "not_at": ("suspect", "place"),
    "carried": ("suspect", "item"),
    "not_carried": ("suspect", "item"),
    "not_scene": ("place",),
    "not_weapon": ("item",),
    "not_culprit": ("suspect",),
}
# The only facts the case board shows as a crossed-out name (ADR 0009, item 8).
CROSS_OUT_SLOTS = {"not_culprit": "suspect", "not_weapon": "item", "not_scene": "place"}
HINT_COUNT = 3  # a nudge, a strong hint, the answer


def says_name(text: str, name: str) -> bool:
    """True if the text holds the name as whole words ("Rope" is not in "tightrope")."""
    folded = " ".join(text.split()).casefold()
    wanted = re.escape(" ".join(name.split()).casefold())
    return re.search(rf"(?<![a-z]){wanted}(?![a-z])", folded) is not None


@dataclass(frozen=True)
class ClueFact:
    kind: str  # a key of FACT_SLOTS
    names: tuple[str, ...]


@dataclass(frozen=True)
class Solution:
    culprit: str
    place: str
    item: str

    def for_slot(self, slot: str) -> str:
        return {"suspect": self.culprit, "place": self.place, "item": self.item}[slot]


@dataclass(frozen=True)
class SuspectNote:
    """The owner's notes on one suspect. Any of them may be empty."""

    name: str
    age: str = ""
    clothing: str = ""
    feature: str = ""
    head: str = ""  # kit choice
    body: str = ""
    colour: str = ""


@dataclass(frozen=True)
class CaseNotes:
    setting: str = ""
    mood: str = ""
    era: str = ""
    motif: str = ""
    rooms: tuple[str, ...] = ()
    suspects: tuple[SuspectNote, ...] = ()


@dataclass(frozen=True)
class Mystery:
    number: int
    subtheme: str
    port: str  # where the mystery happens
    suspects: tuple[str, ...]
    places: tuple[str, ...]
    items: tuple[str, ...]
    solution: Solution
    clues: tuple[ClueFact, ...]  # one per puzzle, in puzzle order
    missing_words: tuple[str, ...]  # one per puzzle, in puzzle order
    hints: tuple[str, ...]
    # Narrative text. All three are present or none: older story packs have none.
    opening: str | None = None
    beats: tuple[str, ...] | None = None  # one per puzzle
    reveal: str | None = None
    item_tags: tuple[str, ...] = ()  # one per item: they pick the icon of an item card
    notes: CaseNotes | None = None  # from a case pack

    def unlock_clue(self, item: str) -> int | None:
        """The index of the puzzle whose missing word is this item, or None. The item's card on
        the case board stays locked until that puzzle's board."""
        wanted = " ".join(item.split()).casefold()
        for index, word in enumerate(self.missing_words):
            if " ".join(word.split()).casefold() == wanted:
                return index
        return None

    @property
    def has_narrative(self) -> bool:
        """A case file video needs the narrative text."""
        return self.opening is not None


@dataclass(frozen=True)
class Story:
    pack: str
    # In number order. A book that came as case packs holds only its video cases (ADR 0017).
    mysteries: tuple[Mystery, ...]

    def mystery(self, number: int) -> Mystery | None:
        return next((item for item in self.mysteries if item.number == number), None)


def gives_away(word: str, answer: str) -> bool:
    """True when `word` is the answer or one of its words, singular or plural."""
    words = re.findall(r"[a-z]+", answer.casefold())
    parts = {part for part in words if len(part) > 2} | {"".join(words)}
    letters = "".join(re.findall(r"[a-z]+", word.casefold()))
    return any(letters in (part, part + "s") or letters + "s" == part for part in parts)
