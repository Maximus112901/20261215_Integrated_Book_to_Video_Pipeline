"""The opening and the ending of the acts structure (ADR 0027).

The puzzle rounds are the same in both structures, so `case_planner` owns them and the screen
builders. It passes those builders in as a `ScreenKit`. Every screen here is an existing one.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pack_contract.story import Mystery

from kdp_longform.domain.case_episode import CaseEpisodeSpec
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.deduction import clue_indexes, reveal_order
from kdp_longform.domain.narration import CHIME, PAGE
from kdp_longform.domain.settings import CaseEpisodeSettings


@dataclass(frozen=True)
class ScreenKit:
    """The builders of `plan_case_episode`. Each one appends to the episode being planned."""

    chapter: Callable[[str], None]
    screen: Callable[..., None]
    board: Callable[..., None]
    character_scene: Callable[..., bool]
    promo: Callable[..., None]
    speak: Callable[..., float]
    sound: Callable[[str], float]  # plays at the start of the next screen; a spoken word's length
    speech_s: Callable[[str], float] | None  # None: a silent plan
    lead_s: float
    tail_s: float
    moments: Callable[[str], None]  # plays the spec's moments of one beat (ADR 0011)


def plan_opening(
    kit: ScreenKit, spec: CaseEpisodeSpec, mystery: Mystery, screens: CaseEpisodeSettings
) -> None:
    """The hook over the crime scene, then the case board with every name."""
    acts = spec.acts
    kit.chapter("Opening")
    kit.moments("opening")
    kit.screen(
        CaseScreenPlan(
            "opening",
            mystery.port,
            "The crime scene",
            screens.opening_cards_s,
            build_s=screens.opening_cards_s / 2,
            appear_s=screens.opening_cards_s / 2 / max(1, len(mystery.suspects)),
            lead=spec.hook,
            text=mystery.opening,
            names=(mystery.suspects,),
        ),
        (*acts.opening, acts.promise, acts.persona),
        PAGE,
    )
    kit.moments("discovery")
    kit.chapter("Case board")
    kit.board(
        mystery.port,
        screens.board_s,
        screens.board_build_s,
        0,
        0,
        texts=(*acts.contract, *acts.meet),
    )


def plan_ending(
    kit: ScreenKit,
    spec: CaseEpisodeSpec,
    mystery: Mystery,
    screens: CaseEpisodeSettings,
    *,
    titles: dict[str, str],
    promote: bool,
    scenes: bool,
    facts: str,
    outro_side: str,
    mention_s: float,
    end_screen_s: float,
) -> None:
    """Your turn, hints, vote, reveal, solution and close."""
    acts, port = spec.acts, mystery.port
    count = len(mystery.clues)
    kit.chapter("Your turn")
    kit.board(
        f"{port} · all clues",
        screens.case_board_s,
        screens.case_board_build_s,
        count,
        0,
        texts=acts.your_turn,
    )
    for number, hint in enumerate(mystery.hints[:2], start=1):
        line = spec.lines.get(f"hint_{number}", "")
        if not line:  # one or two hints, as the episode chooses
            continue
        kit.chapter(f"Hint {number}")
        kit.screen(
            CaseScreenPlan("hint", f"Hint {number}", port, screens.hint_s, text=hint),
            (line,),
            PAGE,
        )
    _plan_vote(kit, spec, mystery, screens, titles["who"])

    kit.chapter(titles["reveal"])
    found = " · ".join(mystery.missing_words)
    kit.screen(
        CaseScreenPlan(
            "hint",
            titles["reveal"],
            f"{port} · the words you found",
            screens.update_s,
            text=found,
            flourish=True,
        ),
        sound=PAGE,
    )
    steps = reveal_order(mystery)
    for number, (line, step) in enumerate(zip(acts.reveal, steps, strict=True), start=1):
        used = clue_indexes(mystery, step)
        kit.board(
            f"{port} · step {number} of {len(steps)}",
            screens.update_s,
            screens.update_build_s,
            count,  # every clue stays on the board, and nothing on it is new
            count,
            True,
            texts=(line,),
            recap=True,
            lit=used,
        )

    kit.chapter("Solution")
    answer = (
        ("Culprit", mystery.solution.culprit),
        ("Place", mystery.solution.place),
        ("Item", mystery.solution.item),
    )
    kit.screen(
        CaseScreenPlan(
            "solution",
            "Solution",
            port,
            screens.acts_solution_min_s,
            screens.solution_build_s,
            lead=mystery.hints[-1],
            text=mystery.reveal,
            answer=answer,
            flourish=True,
        ),
        (spec.retold["reveal"],),
        CHIME,
    )
    teaser = spec.lines["teaser_book"]
    if promote:
        kit.chapter(titles["mention"])
        kit.promo("book", titles["mention"], mention_s, teaser)
    verdict = spec.lines.get("verdict", "")
    kit.screen(
        CaseScreenPlan(
            "outro",
            "Case closed",
            port,
            screens.outro_s,
            lead=(scenes and verdict) or spec.outro_line,
            text=facts,
            culprit=mystery.solution.culprit,
        ),
        ("" if promote else teaser, verdict, "" if scenes else spec.outro_line),
        PAGE,
    )
    if scenes:
        kit.character_scene(spec.outro_line, outro_side)
    if promote:
        kit.promo("end", titles["end"], end_screen_s)


def _plan_vote(
    kit: ScreenKit,
    spec: CaseEpisodeSpec,
    mystery: Mystery,
    screens: CaseEpisodeSettings,
    title: str,
) -> None:
    """The countdown to name a suspect. The solution line ends with it."""
    kit.chapter(title)
    duration_s = screens.acts_vote_s
    word_s = kit.sound(PAGE)
    asked_s = word_s + kit.speak((spec.lines["who"],), word_s)
    duration_s = max(duration_s, asked_s)
    closing = spec.lines.get("solution", "")
    if kit.speech_s is not None and closing:
        closing_s = kit.lead_s + kit.speech_s(closing) + kit.tail_s
        duration_s = max(duration_s, asked_s + closing_s)
        kit.speak((closing,), duration_s - closing_s)
    kit.screen(
        CaseScreenPlan(
            "hint",
            title,
            mystery.port,
            duration_s,
            text=" · ".join(mystery.suspects),
            flourish=True,
        )
    )
