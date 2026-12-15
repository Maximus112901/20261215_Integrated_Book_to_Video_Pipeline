"""Run E item 6a: the repetition guard reports copies and never blocks."""

import json
from pathlib import Path

import pytest

from kdp_longform.application.repetition_guard import (
    EarlierEpisode,
    RepetitionRules,
    repetition_findings,
    spec_lines,
)
from kdp_longform.infrastructure.config import ConfigError
from kdp_longform.infrastructure.repetition_files import load_repetition_rules, read_earlier

RULES = RepetitionRules(min_words=4, lookback=3, still_tolerance_s=5.0)
ROOT = Path(__file__).resolve().parents[1]


def _spec(**changes):
    spec = {
        "hook": "The cook found the door open.",
        "lines": {"intro": "Welcome back, detective.", "outro": "Case closed."},
        "rounds": [
            {
                "lines": {"intro": "Start with the long word."},
                "spotlights": [{"lines": {"prompt": "Find LANTERN now."}}],
            }
        ],
        "breaks": [
            {"type": "lineup", "after_puzzle": 2, "lines": {"prompt": "Who is missing here?"}}
        ],
    }
    spec.update(changes)
    return spec


def _old(spec, still=60.0, label="book/case-001"):
    return EarlierEpisode(label, spec, ({"type": "roadmap", "duration_s": still},))


def test_spec_lines_reads_every_narration_line_and_no_word_or_name():
    lines = spec_lines(_spec())
    assert "Find LANTERN now." in lines and "Who is missing here?" in lines
    assert "lineup" not in lines and "LANTERN" not in lines


def test_a_copied_line_is_reported_with_the_video_it_came_from():
    new = _spec(hook="A cold night at the port, and a missing key.")
    old = _spec(hook="a COLD night at the port and a missing key")
    findings = repetition_findings(new, [], [_old(old)], RULES)
    assert any(
        "also in book/case-001" in finding and "cold night" in finding for finding in findings
    )


def test_a_short_line_may_repeat():
    findings = repetition_findings(_spec(), [], [_old(_spec())], RULES)
    assert not any("Case closed" in finding for finding in findings)


def test_the_same_break_order_and_a_similar_still_time_are_reported():
    findings = repetition_findings(
        _spec(hook="x"), [{"type": "solution", "duration_s": 62.0}], [_old(_spec(hook="y"))], RULES
    )
    assert any("same order" in finding for finding in findings)
    assert any("still screens last 62 s" in finding for finding in findings)
    far = repetition_findings(
        _spec(hook="x"), [{"type": "solution", "duration_s": 90.0}], [_old(_spec(hook="y"))], RULES
    )
    assert not any("still screens" in finding for finding in far)


def test_only_the_last_videos_count():
    old = _old(_spec(hook="Same long line as before today."), label="old")
    recent = [_old(_spec(hook="other"), label=f"new-{i}") for i in range(3)]
    new = _spec(hook="Same long line as before today.")
    assert repetition_findings(new, [], [old, *recent], RULES) != []  # same break order
    assert not any("'Same long" in f for f in repetition_findings(new, [], [old, *recent], RULES))


def test_the_rules_file_loads_and_a_bad_one_is_refused(tmp_path):
    assert load_repetition_rules(ROOT / "config" / "repetition.toml").lookback >= 1
    bad = tmp_path / "bad.toml"
    bad.write_text("min_words = 0\nlookback = 3\nstill_tolerance_s = 5.0\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_repetition_rules(bad)


def test_earlier_episodes_are_read_and_a_missing_one_is_skipped(tmp_path):
    folder = tmp_path / "input" / "episodes" / "book"
    folder.mkdir(parents=True)
    (folder / "case-001.json").write_text(json.dumps(_spec()), encoding="utf-8")
    out = tmp_path / "output" / "book" / "case-001"
    out.mkdir(parents=True)
    (out / "rounds.json").write_text(
        json.dumps([{"type": "roadmap", "duration_s": 7}]), encoding="utf-8"
    )
    rows = [{"slug": "book", "episode": "case-001"}, {"slug": "book", "episode": "case-009"}]
    found = read_earlier(tmp_path, rows)
    assert [item.label for item in found] == ["book/case-001"]
    assert found[0].rounds[0]["duration_s"] == 7
