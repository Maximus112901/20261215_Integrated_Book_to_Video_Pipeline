"""The opening states promise, proof and plan, and claims nothing it cannot keep (ADR 0021).

The promise is the cold open. Code checks that the three lines exist and end in time, that the
counts in the plan line are true and that no line gives a guess rate. Whether the promise matches
the title in meaning is the owner's call.
"""

import re

from kdp_longform.application.case_variety import NUMBER_WORDS
from kdp_longform.application.release_qa import FAIL, PASS, Check
from kdp_longform.application.release_settings import QaSettings

_NUMBER = rf"(?:\d+|{'|'.join(NUMBER_WORDS)}|a hundred)"
_RATE = re.compile(
    rf"\d\s*(?:%|per ?cent)|\b{_NUMBER}\s+(?:per ?cent\b|(?:in|out of)\s+(?:every\s+)?{_NUMBER}\b)",
    re.IGNORECASE,
)
# A number, at most one adjective, then the thing it counts.
_COUNT = re.compile(
    rf"\b({_NUMBER})\s+(?:(?!{_NUMBER}\b)\w+\s+)?"
    r"(word search(?:es)?|puzzles?|rounds?|grids?|games?|suspects?)\b",
    re.IGNORECASE,
)


def _value(number: str) -> int:
    folded = number.casefold()
    if folded.isdigit():
        return int(folded)
    return 100 if folded == "a hundred" else NUMBER_WORDS.index(folded)


def _wrong_counts(text: str, puzzles: int, games: int, suspects: int) -> list[str]:
    problems = []
    for number, thing in _COUNT.findall(text):
        noun = thing.casefold()
        wanted = games if noun.startswith("game") else puzzles
        if noun.startswith("suspect"):
            wanted = suspects
        if _value(number) != wanted:
            problems.append(f"'{number} {thing}' but the video has {wanted}")
    return problems


def opening_checks(
    lines: dict[str, str],
    all_text: list[str],
    rounds: list[dict],
    *,
    games: int,
    suspects: int,
    mystery_nouns: tuple[str, ...],
    rules: QaSettings,
    cold_open: bool = False,
) -> list[Check]:
    """With a POV cold open (ADR 0023) the plan may end later: the cold open checks hold
    puzzle 1 to `first_puzzle_deadline_s` instead."""
    problems = [
        f"lines.{key} is missing" for key in ("cold_open", "proof", "plan") if not lines.get(key)
    ]
    promise = lines.get("cold_open", "").casefold()
    if promise and not any(noun in promise for noun in mystery_nouns):
        problems.append(f"the cold open does not name the mystery: {list(mystery_nouns)}")
    roadmap = next((entry for entry in rounds if entry.get("type") == "roadmap"), None)
    ends = 0.0
    if roadmap is None:
        problems.append("the video has no roadmap screen: run `generate` again")
    else:
        ends = roadmap["start_s"] + roadmap["duration_s"]
        if not cold_open and ends > rules.opening_deadline_s:
            problems.append(f"the plan ends at {ends:.0f} s, after {rules.opening_deadline_s:g} s")
    puzzles = sum(1 for entry in rounds if entry.get("type") == "puzzle")
    problems += _wrong_counts(lines.get("plan", ""), puzzles, games, suspects)
    rates = [text for text in all_text if _RATE.search(text)]
    return [
        Check(
            "Opening: promise, proof, plan",
            FAIL if problems else PASS,
            "; ".join(problems) or f"all three by {ends:.0f} s",
        ),
        Check(
            "No guess rate",
            FAIL if rates else PASS,
            f"no data supports a rate: {rates[0]!r}" if rates else "no line claims a rate",
        ),
    ]
