"""Read the repetition rules and the earlier episodes that the guard compares with."""

import json
from pathlib import Path

from kdp_longform.application.repetition_guard import EarlierEpisode, RepetitionRules
from kdp_longform.infrastructure.config import ConfigError, _read_toml


def load_repetition_rules(path: Path) -> RepetitionRules:
    data = _read_toml(path)
    if set(data) != {"min_words", "lookback", "still_tolerance_s"}:
        raise ConfigError(f"{path}: needs exactly min_words, lookback and still_tolerance_s")
    rules = RepetitionRules(data["min_words"], data["lookback"], data["still_tolerance_s"])
    if not (
        type(rules.min_words) is int
        and rules.min_words >= 1
        and type(rules.lookback) is int
        and rules.lookback >= 1
        and isinstance(rules.still_tolerance_s, int | float)
        and rules.still_tolerance_s >= 0
    ):
        raise ConfigError(f"{path}: min_words and lookback are whole numbers from 1")
    return rules


def _json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_earlier(root: Path, rows: list[dict[str, str]]) -> list[EarlierEpisode]:
    """The earlier videos of the release log whose spec is still on this computer. A spec that
    cannot be read is skipped: the guard only warns, so a missing file never blocks a render."""
    found = []
    for row in rows:
        slug, episode = row["slug"], row["episode"]
        spec = _json(root / "input" / "episodes" / slug / f"{episode}.json")
        if not isinstance(spec, dict):
            continue
        rounds = _json(root / "output" / slug / episode / "rounds.json")
        entries = (
            tuple(entry for entry in rounds if isinstance(entry, dict))
            if isinstance(rounds, list)
            else ()
        )
        found.append(EarlierEpisode(f"{slug}/{episode}", spec, entries))
    return found
