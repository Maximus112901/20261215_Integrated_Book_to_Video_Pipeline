"""A case file episode as the owner approved it (ADR 0009). Built only by the spec parser."""

from dataclasses import dataclass, field

from kdp_longform.domain.moment import Moment

# Narration lines (Q5 plan) and what each is for. Each key is optional: a missing key means
# nothing is said there. The drafter writes the purpose into its TODO: line.
ROUND_LINES = {
    "intro": "host line as the puzzle starts",
    "nudge": "host line halfway through the solve, a friendly challenge",
    "reveal": "host line after the words are found, before the clue",
    "guess": "host line over the leftover letters, as the guess window opens",
}
EPISODE_LINES = {
    # With a `pov_cold_open` block (ADR 0023) this line follows the sting, after the detective's
    # first line and before the welcome.
    "cold_open": "the promise: the first line, over the suspect cards, before the welcome",
    "intro": "host welcome before the case opens",
    "proof": "why the case can be trusted, over the roadmap (detective bible)",
    "plan": "the roadmap of the video in one breath, over the icon strip",
    "board": "host line over the full case board",
    "hint_1": "host line before hint 1",
    "hint_2": "host line before hint 2",
    "who": "host line as the who did it countdown starts",
    "solution": "host line before the solution",
    "teaser_book": "line at the book mention after the reveal: how many cases are only in the book",
    "ranks": "host line over the rank card, as the viewer adds up their words",
    "teaser_close": "description line, never spoken: how many cases are only in the book",
    "verdict": "host line over the culprit: was the hunch right",
}
TEASER_KEYS = ("teaser_book", "teaser_close")
# The lines of one spotlight word (docs/plans/spotlight-case-format.md).
SPOTLIGHT_LINES = {
    "prompt": "host line as the word is named",
    "reveal": "host comment as the word lights up",
}
# Lines of a break game (an odd one out or a coordinate round between two puzzles).
BREAK_LINES = {
    "prompt": "host line as the break starts",
    "reveal": "host line as the answer shows",
}
BREAK_TYPES = (
    "odd_one_out",
    "coordinate",
    "lineup",
    "spot_difference",
    "scrambled",
    "missing_letters",
    "which_room",
)
# Narration that retells text the pack wrote, in the detective's first person (ADR 0014). The key
# says which pack text it replaces when spoken. Screens keep the pack's text. `beat_<n>` is the
# story beat of puzzle n of the mystery, the line that the narrator says after the clue builds.
RETOLD_FIXED_KEYS = {
    "opening": "the story opening",
    "hint_1": "hint 1",
    "hint_2": "hint 2",
    "answer": "the answer hint that heads the solution",
    "reveal": "the solution story",
}
BEAT_RETOLD_PREFIX = "beat_"
# Lines that a spec may add but that `plan` does not draft as placeholders, so older drafts and
# specs read as before (Run E item 3).
HINT_LINE = "hint"  # said during a timer, after the prompt (spotlight) or the nudge (free solve)
DISCOVERY_LINE = "discovery"  # the detective's accident at the crime scene: the opening hook
ROUND_LINE_KEYS = (*ROUND_LINES, HINT_LINE)
SPOTLIGHT_LINE_KEYS = (*SPOTLIGHT_LINES, HINT_LINE)
BREAK_LINE_KEYS = tuple(BREAK_LINES)
EPISODE_LINE_KEYS = (*EPISODE_LINES, DISCOVERY_LINE)


@dataclass(frozen=True)
class SpotlightChoice:
    word: str  # display form of a placed word of the chosen grid, never the missing word
    lines: dict[str, str] = field(default_factory=dict)  # SPOTLIGHT_LINE_KEYS -> host line


@dataclass(frozen=True)
class BreakChoice:
    """A break game after one puzzle."""

    type: str  # one of BREAK_TYPES
    after_puzzle: int  # position of the puzzle that the break follows
    # odd_one_out: four display words, as the letters A to D show them
    options: tuple[str, ...] = ()
    # coordinate, scrambled, missing_letters, spot_difference: a placed word of the grid
    word: str = ""
    lines: dict[str, str] = field(default_factory=dict)  # BREAK_LINE_KEYS -> host line
    clue: int = 0  # lineup and which_room: the puzzle whose clue the game reads


@dataclass(frozen=True)
class Hunch:
    """The suspect the detective picks early, and after which puzzle (detective bible)."""

    suspect: str
    after_puzzle: int


@dataclass(frozen=True)
class SceneChoice:
    """How the detective acts in the clue scene of one puzzle (ADR 0020)."""

    expression: str  # a face of the pack's detective
    pose: str  # a pose of the pack's detective


@dataclass(frozen=True)
class PovColdOpenChoice:
    """The killer's POV cold open (ADR 0023). Its facts come from the factory's sheet. Only this
    new text is in the spec: the hidden figure's thoughts, typed on screen, one line at most per
    beat, and the detective's first line after the title sting."""

    lines: tuple[tuple[int, str], ...]  # (beat 1 to 7, text), in beat order
    detective_line: str

    def texts(self) -> tuple[str, ...]:
        return (*(text for _beat, text in self.lines), self.detective_line)


@dataclass(frozen=True)
class RevealChoice:
    """The step-by-step reveal. The pack's `herrings` and `steps` give its order and its count:
    one `cleared` line per herring clue, one `steps` line per deduction step. The lines are new
    narration. The screens show only the pack's clues and names."""

    words: str  # explains the words the viewer found
    cleared: tuple[str, ...]  # one per pack herring: why that suspect is cleared
    steps: tuple[str, ...]  # one per pack step: the deduction
    rebuild: str  # the crime rebuilt, said just before the solution

    def texts(self) -> tuple[str, ...]:
        return (self.words, *self.cleared, *self.steps, self.rebuild)


@dataclass(frozen=True)
class CaseRoundChoice:
    puzzle: int
    grid_id: str
    lines: dict[str, str] = field(default_factory=dict)  # ROUND_LINE_KEYS -> host line
    # Empty: the round is a free solve, as in an older spec. Otherwise one hunt per word.
    spotlights: tuple[SpotlightChoice, ...] = ()
    # The unused cells light up, then the viewer guesses the sentence before it shows.
    leftover_guess: bool = False
    scene: SceneChoice | None = None  # None: the planner chooses
    # The acts structure only (ADR 0027): the lines said after the clue, and the seconds per word.
    evidence: tuple[str, ...] = ()
    timer_s: int = 0  # 0: the profile's countdown


@dataclass(frozen=True)
class BoardCheck:
    """An act break or a turn: the board after one puzzle, with the detective's lines."""

    after_puzzle: int
    lines: tuple[str, ...]


@dataclass(frozen=True)
class ShapeCard:
    """The choices of one episode that cannot be read from the rest of the spec (ADR 0027)."""

    hook_form: str
    turn_type: str
    call_style: str
    evidence_styles: tuple[str, ...]  # one per puzzle


@dataclass(frozen=True)
class ActsScript:
    """The lines of the acts structure that no other key of a spec holds (ADR 0027)."""

    opening: tuple[str, ...]  # the hook: what the detective walked into
    promise: str
    persona: str
    contract: tuple[str, ...]  # proof and plan, said over the empty case
    meet: tuple[str, ...]  # suspects, places and items
    checks: tuple[BoardCheck, ...]
    your_turn: tuple[str, ...]
    reveal: tuple[str, ...]  # one line per step of `domain.deduction.reveal_order`
    shape: ShapeCard

    def texts(self) -> tuple[str, ...]:
        return (
            *self.opening,
            self.promise,
            self.persona,
            *self.contract,
            *self.meet,
            *(line for check in self.checks for line in check.lines),
            *self.your_turn,
            *self.reveal,
        )


@dataclass(frozen=True)
class CaseEpisodeSpec:
    book_slug: str
    episode_id: str
    profile: str
    audience: str
    style_id: str  # the theme
    seed: int
    mystery: int
    title: str
    hook: str
    rounds: tuple[CaseRoundChoice, ...]  # every puzzle of the mystery, in book order
    outro_line: str
    lines: dict[str, str] = field(default_factory=dict)  # EPISODE_LINE_KEYS -> host line
    # FOLEY_SOUNDS -> a word the narrator says in place of that sound effect
    sound_words: dict[str, str] = field(default_factory=dict)
    breaks: tuple[BreakChoice, ...] = ()
    # RETOLD_FIXED_KEYS and `beat_<n>` -> narration said instead of the pack text of that key
    retold: dict[str, str] = field(default_factory=dict)
    hunch: Hunch | None = None
    pov_cold_open: PovColdOpenChoice | None = None  # the killer's POV cold open (ADR 0023)
    reveal: RevealChoice | None = None  # None: the solution screen follows the vote at once
    moments: tuple[Moment, ...] = ()  # dynamic scenes (ADR 0011)
    acts: ActsScript | None = None  # None: the structure of ADR 0012

    def all_lines(self) -> list[str]:
        """Every piece of new text, on screen or spoken."""
        spoken = [line for choice in self.rounds for line in choice.lines.values()]
        spoken += [
            line
            for choice in self.rounds
            for spotlight in choice.spotlights
            for line in spotlight.lines.values()
        ]
        spoken += [line for item in self.breaks for line in item.lines.values()]
        return [
            self.hook,
            *self.lines.values(),
            *spoken,
            self.outro_line,
            *self.sound_words.values(),
            *self.retold.values(),
            *(self.pov_cold_open.texts() if self.pov_cold_open else ()),
            *(self.reveal.texts() if self.reveal else ()),
            *(self.acts.texts() if self.acts else ()),
            *(line for choice in self.rounds for line in choice.evidence),
        ]
