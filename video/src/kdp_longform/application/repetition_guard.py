"""The repetition guard (Run E item 6a): what a new episode copies from the last ones.

It compares the narration, the clue wording, the order of the break games and the still time with
recent videos, and it only reports. A copied line is reported before a render. The earlier specs
and their `rounds.json` are read as data and never trusted for anything but the comparison.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from kdp_longform.domain.delivery_markers import plain_words

# Entries of `rounds.json` that are still screens: they draw no puzzle and no moving scene.
STILL_TYPES = ("roadmap", "case_board", "solution", "cold_open_caption")
# Spec keys whose value is a line of new text, or an object that holds lines.
_LINE_KEYS = ("hook", "lines", "retold", "reveal", "sound_words", "acts")


@dataclass(frozen=True)
class RepetitionRules:
    min_words: int
    lookback: int
    still_tolerance_s: float


@dataclass(frozen=True)
class EarlierEpisode:
    """One earlier video: its spec as parsed JSON and its `rounds.json` entries (or empty)."""

    label: str  # "<slug>/<episode>"
    spec: dict
    rounds: tuple[dict, ...]


def normalize(line: str) -> str:
    return " ".join(re.findall(r"[a-z0-9']+", plain_words(line).casefold()))


def _strings(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        # A styled line is {"text": ...}. Other objects hold lines under their own keys.
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def spec_lines(spec: dict) -> list[str]:
    """Every narration line of a raw spec: the episode lines, the lines of each round, spotlight
    and break, and the retold text. Words of a spotlight and names of a game are not lines."""
    found = [text for key in _LINE_KEYS for text in _strings(spec.get(key, ""))]
    for choice in spec.get("rounds", []):
        found += _strings(choice.get("lines", {}))
        found += _strings(choice.get("evidence", []))
        for spotlight in choice.get("spotlights", []):
            found += _strings(spotlight.get("lines", {}))
    for item in spec.get("breaks", []):
        found += _strings(item.get("lines", {}))
    pov = spec.get("pov_cold_open", {})
    found += _strings(pov.get("lines", []))
    found += _strings(pov.get("detective_line", ""))
    return [text for text in found if text.strip()]


def break_order(spec: dict) -> tuple[tuple[int, str], ...]:
    return tuple(
        sorted(
            (item.get("after_puzzle", 0), item.get("type", "")) for item in spec.get("breaks", [])
        )
    )


def moment_pattern(spec: dict) -> tuple[str, ...]:
    """The shots of every moment of a raw spec, as `angle:camera`, in order (ADR 0011).
    The plate's room is left out: the same angles and moves in another room still look alike."""
    pattern = []
    for moment in spec.get("moments", []):
        for shot in moment.get("shots", []):
            plate, camera = str(shot.get("plate", "")), shot.get("camera", "")
            pattern.append(f"{plate.rsplit('-', 1)[-1]}:{camera}")
    return tuple(pattern)


def still_seconds(rounds: Iterable[dict]) -> float:
    return sum(entry.get("duration_s", 0.0) for entry in rounds if entry.get("type") in STILL_TYPES)


def repetition_findings(
    spec: dict,
    rounds: Iterable[dict],
    earlier: Iterable[EarlierEpisode],
    rules: RepetitionRules,
) -> list[str]:
    """One sentence per finding. An empty list means nothing was copied."""
    recent = list(earlier)[-rules.lookback :]
    ours = {normalize(text): text for text in spec_lines(spec)}
    our_order, our_still = break_order(spec), still_seconds(rounds)
    our_moments = moment_pattern(spec)
    findings = []
    for old in recent:
        theirs = {normalize(text) for text in spec_lines(old.spec)}
        for key, text in ours.items():
            if len(key.split()) >= rules.min_words and key in theirs:
                findings.append(f"the line {text!r} is also in {old.label}")
        if our_order and our_order == break_order(old.spec):
            findings.append(f"the break games follow the same order as in {old.label}")
        if our_moments and our_moments == moment_pattern(old.spec):
            findings.append(f"the moment shots repeat the pattern of {old.label}")
        old_still = still_seconds(old.rounds)
        if old.rounds and abs(old_still - our_still) < rules.still_tolerance_s:
            findings.append(
                f"the still screens last {our_still:.0f} s, as in {old.label} ({old_still:.0f} s)"
            )
    return findings
