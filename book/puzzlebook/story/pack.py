"""Story packs: one TOML file per theme with slot labels and clue wording (ADR 0019, item 8).

A pack is never edited once a book uses it: a change becomes cruise.v2.toml, so a stored pack id and
hash stay true. It holds no KDP value (NFR-3) and no personal data.
"""

import hashlib
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from string import Formatter
from typing import Literal

from pack_contract.mystery_solver import BASE_FACT_SLOTS, FACT_SLOTS, Fact
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from puzzlebook.core.story_shape import StoryWording
from puzzlebook.story.prologue_traits import TRAITS

FACT_ARITY = {kind: len(slots) for kind, slots in BASE_FACT_SLOTS.items()}
RICH_FACT_ARITY = {kind: len(slots) for kind, slots in FACT_SLOTS.items()}

PACK_DIR = Path(__file__).resolve().parent.parent / "stories"
_PACK_ID = re.compile(r"[a-z][a-z0-9_]*\.v[0-9]+")


class PackLabels(BaseModel):
    model_config = ConfigDict(extra="forbid")
    suspect: str
    place: str
    item: str
    port: str


NO_PROP = "plain"  # the tag for a place or item that gets no matching prop
_TAG = re.compile(r"[a-z][a-z0-9_]*")


class NarrativeRules(BaseModel):
    """What a narrative reply may say (ADR 0021, items 2 to 4): the closed list of prop tags and
    the length caps. A pack with this section takes the v2 prompts; one without it refuses them."""

    model_config = ConfigDict(extra="forbid")
    place_tags: list[str]
    item_tags: list[str]
    prologue_chars: int = Field(default=600, ge=1)
    epilogue_chars: int = Field(default=500, ge=1)
    opening_chars: int = Field(default=400, ge=1)
    beat_chars: int = Field(default=140, ge=1)
    reveal_chars: int = Field(default=500, ge=1)

    @model_validator(mode="after")
    def _tags_are_a_closed_list(self) -> "NarrativeRules":
        for label, tags in (("place_tags", self.place_tags), ("item_tags", self.item_tags)):
            if len(set(tags)) != len(tags) or NO_PROP not in tags:
                raise ValueError(f"{label} must be unique and include {NO_PROP!r}")
            if not all(_TAG.fullmatch(tag) for tag in tags):
                raise ValueError(f"{label} must be lower-case words (letters, digits, underscore)")
        return self


class OutlineRules(BaseModel):
    """The length caps of the story outline in the finale reply (ADR 0031). The caps are our own
    choice: no source says how long an outline line should be."""

    model_config = ConfigDict(extra="forbid")
    thread_chars: int = Field(default=300, ge=1)
    payoff_chars: int = Field(default=300, ge=1)
    premise_chars: int = Field(default=200, ge=1)
    step_chars: int = Field(default=160, ge=1)


class CompanionRules(BaseModel):
    """A companion of one book that joins the series character in its scenes (ADR 0032). The pack
    names its role in the story; the book's designs folder holds its looks, art and records."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    # One sentence that goes into the scene prompt.
    role: str = Field(min_length=1, max_length=200)

    @field_validator("role")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if not value.strip() or not value.isprintable():
            raise ValueError("role must be one line of printable text")
        return value


class RichRules(BaseModel):
    """A pack with the richer board of ADR 0009: a motive, a time window and a method for every
    mystery, and a clue that may state two facts. A pack with this section takes the v5 prompt."""

    model_config = ConfigDict(extra="forbid")
    motive: str
    window: str
    method: str
    # A clue sits in the cells of a grid that no word uses. The measurement of 2026-12-15 (ADR
    # 0009) found that 48 letters fit a 13 by 13 grid with 15 words in 99% of trials.
    max_clue_letters: int = Field(default=48, ge=1)
    # Fewest deductions a reader must make, and the last one must name the culprit.
    min_steps: int = Field(default=2, ge=1)


class PrologueRules(BaseModel):
    """The silhouette prologue of each case (root ADR 0010): one mode for the whole book, the
    closed list of traits a figure may show, and the length caps. A pack with this section takes
    the v6 prompt and needs [rich]. The caps are our own choice: no source gives them."""

    model_config = ConfigDict(extra="forbid")
    mode: Literal["prose", "panels"]
    traits: list[str]
    max_traits_per_suspect: int = Field(default=3, ge=1)
    prose_chars: int = Field(default=1500, ge=1)
    min_panels: int = Field(default=4, ge=1)
    max_panels: int = Field(default=6, ge=1)
    panel_chars: int = Field(default=110, ge=1)

    @model_validator(mode="after")
    def _traits_are_shapes_we_can_draw(self) -> "PrologueRules":
        unknown = [tag for tag in self.traits if tag not in TRAITS]
        if unknown or len(set(self.traits)) != len(self.traits) or len(self.traits) < 3:
            raise ValueError(f"prologue traits must be 3 or more unique tags from {list(TRAITS)}")
        if self.min_panels > self.max_panels:
            raise ValueError("min_panels is above max_panels")
        return self


class StoryPack(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    # Who wrote the pack's printed wording. A pack drafted by Claude Code is "llm", and so counts as
    # a text first draft; a human-only book accepts only "human" (ADR 0019, item 8).
    authored_by: Literal["llm", "human"]
    board_size: int = Field(ge=2)
    puzzles_per_mystery: int = Field(ge=1)
    # Where the story happens, in one phrase. It goes into the sub-theme prompt so puzzle titles
    # fit the setting; cruise.v1 predates it and has none.
    setting: str | None = None
    labels: PackLabels
    clues: dict[str, str]
    # Printed wording of the story pages (ADR 0021, step 9b). None keeps the built-in text, which
    # is what cruise.v1 and cruise.v2 books were printed with.
    pages: StoryWording | None = None
    # Beats, tags and the other narrative fields (ADR 0021). None means a v1-style case reply.
    narrative: NarrativeRules | None = None
    # The series character who is this book's detective, a folder in assets/characters (ADR 0029).
    # None keeps the prompts and the art of every pack written before it.
    character: str | None = Field(default=None, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    # The finale reply also plans the whole book's arc, and each mystery prompt gets its part
    # (ADR 0031). None means no outline.
    outline: OutlineRules | None = None
    # A companion that appears with the series character in case scenes (ADR 0032). None means
    # scenes show the character alone, as every pack written before it does.
    companion: CompanionRules | None = None
    # The richer board and the second fact of a clue (ADR 0009). None keeps the base grammar.
    rich: RichRules | None = None
    # Print the motives, times and methods on the case board and the verdict page too. Off keeps
    # the three lists every earlier book was printed with.
    full_board: bool = False
    # The silhouette prologue of each case (root ADR 0010). None means no prologue.
    prologue: PrologueRules | None = None

    @property
    def fact_arity(self) -> dict[str, int]:
        """The fact kinds this pack's clues may use, with how many names each takes."""
        return RICH_FACT_ARITY if self.rich else FACT_ARITY

    @model_validator(mode="after")
    def _rich_needs_narrative(self) -> "StoryPack":
        if self.rich and self.narrative is None:
            raise ValueError("a pack with [rich] needs a [narrative] section")
        if self.rich and (self.outline or self.character):
            # The v5 prompt has no outline or character part yet. Add them in a later Slice.
            raise ValueError("a pack with [rich] cannot yet have a character or an outline")
        return self

    @model_validator(mode="after")
    def _a_full_board_needs_the_rich_lists(self) -> "StoryPack":
        if self.full_board and self.rich is None:
            raise ValueError("a pack with full_board needs a [rich] section")
        return self

    @model_validator(mode="after")
    def _a_prologue_needs_the_rich_board(self) -> "StoryPack":
        if self.prologue and self.rich is None:
            raise ValueError("a pack with [prologue] needs a [rich] section")
        return self

    @model_validator(mode="after")
    def _a_character_has_openings(self) -> "StoryPack":
        if self.character and self.narrative is None:
            raise ValueError("a pack with a character needs a [narrative] section")
        return self

    @model_validator(mode="after")
    def _an_outline_has_openings_and_a_character(self) -> "StoryPack":
        # Only the v4 prompts ask for an outline, and they name the character. The check above
        # already gives a pack with a character its [narrative].
        if self.outline and self.character is None:
            raise ValueError("a pack with an outline needs a [narrative] section and a character")
        return self

    @model_validator(mode="after")
    def _a_companion_joins_a_character(self) -> "StoryPack":
        if self.companion and self.character is None:
            raise ValueError("a pack with a companion needs a character")
        return self

    @model_validator(mode="after")
    def _templates_match_the_grammar(self) -> "StoryPack":
        arity = self.fact_arity
        if set(self.clues) != set(arity):
            raise ValueError(f"clues must have exactly these kinds: {sorted(arity)}")
        for kind, template in self.clues.items():
            fields = {name for _, name, _, _ in Formatter().parse(template) if name is not None}
            if fields != {str(index) for index in range(arity[kind])}:
                raise ValueError(f"clue template {kind!r} must use exactly {{0}}..{{n}} slots")
        return self


@dataclass(frozen=True)
class LoadedPack:
    pack: StoryPack
    sha256: str


def load_pack(pack_id: str, pack_dir: Path = PACK_DIR) -> LoadedPack:
    """Read and validate a pack. The id is checked before it touches a path."""
    if not _PACK_ID.fullmatch(pack_id):
        raise ValueError(f"{pack_id!r} is not a story pack id (like cruise.v1)")
    path = pack_dir / f"{pack_id}.toml"
    if not path.is_file():
        raise ValueError(f"No story pack {pack_id!r}")
    raw = path.read_bytes()
    try:
        pack = StoryPack.model_validate(tomllib.loads(raw.decode("utf-8")))
    except (ValueError, ValidationError) as error:  # TOMLDecodeError is a ValueError
        raise ValueError(f"Story pack {pack_id!r} is not valid: {error}") from error
    if pack.id != pack_id:
        raise ValueError(f"Story pack file {pack_id!r} says its id is {pack.id!r}")
    return LoadedPack(pack, hashlib.sha256(raw).hexdigest())


def render_clue(pack: StoryPack, fact: Fact) -> str:
    return pack.clues[fact[0]].format(*fact[1:])
