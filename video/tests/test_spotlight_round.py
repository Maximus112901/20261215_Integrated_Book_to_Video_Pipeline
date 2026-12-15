"""Spotlight rounds (docs/plans/spotlight-case-format.md): timeline, spec, planner and drawing."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import attribution_badge
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.case_drafter import draft_case_episode, pick_spotlights
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_round import plan_case_round
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.domain.case_round import case_state_at, with_spotlight_reveals
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_layout
from kdp_longform.domain.narration import CLOCK, TICK
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.config import (
    ConfigError,
    load_case_episode,
    load_case_profile,
    load_video_settings,
)
from kdp_longform.infrastructure.fonts import FontRegistry

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = PACKS / "story_v2.video_pack.json"
TIMING = NarrationSettings(lead_s=0.5, gap_s=0.3, tail_s=0.5, nudge_at=0.5)


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def timings():
    return load_case_profile(PROFILE)


@pytest.fixture(scope="module")
def screens():
    return load_case_episode(PROFILE)


def _words(case_book, position=1, count=3):
    """The first `count` placed words of the puzzle's 12 cell video grid, as display forms."""
    grid = next(g for g in case_book.puzzles[position - 1].grids if g.source == "video")
    return [placement.display for placement in grid.placements[:count]], grid.grid_id


def _plan(case_book, timings, words=3, position=1):
    spotlights, grid_id = _words(case_book, position, words)
    return plan_case_round(case_book, position, grid_id, timings, spotlights=spotlights)


def _state(plan, settings, t):
    return case_state_at(plan, t, settings.camera, settings.layout.board_size)


def test_spotlights_replace_the_free_solve(case_book, timings, settings):
    plan = _plan(case_book, timings)
    one = 2 + 10 + 4
    assert plan.solve_s == 3 * one
    assert plan.reveal_start_s == 4 + 3 * one
    assert plan.spotlight_starts_s == (4, 4 + one, 4 + 2 * one)
    first = plan.spotlight_starts_s[0]
    expected = {
        first: "prompt",
        first + 2: "countdown",
        first + 12: "spotlight_reveal",
        plan.reveal_start_s: "reveal",
    }
    for start, phase in expected.items():
        assert _state(plan, settings, start).phase == phase
    assert _state(plan, settings, first + 2).timer_remaining_s == 10
    assert _state(plan, settings, first + 6).timer_remaining_s == pytest.approx(6)
    assert _state(plan, settings, first + 12).timer_remaining_s == 0


def test_a_spotlight_word_lights_once_and_the_sweep_lights_only_the_others(
    case_book, timings, settings
):
    plan = _plan(case_book, timings)
    chosen = {item.placement.display for item in plan.spotlights}
    assert [p.display for p in plan.sweep_targets] == [
        p.display for p in plan.targets if p.display not in chosen
    ]
    found = plan.found_times_s
    assert len(found) == len(plan.targets) and list(found) == sorted(found)
    first = plan.spotlight_starts_s[0]
    # Before its reveal nothing is lit. The word is lit from its own reveal on, and nothing else.
    assert _state(plan, settings, first + 11.9).sweeps == ()
    lit = _state(plan, settings, first + 12.5).sweeps
    assert [p.display for p, _ in lit] == [plan.spotlights[0].placement.display]
    end = _state(plan, settings, plan.duration_s).sweeps
    assert sorted(p.display for p, _ in end) == sorted(p.display for p in plan.targets)
    for placement, progress in end:
        assert progress == 1.0
        assert plan.grid.spelled_by(placement) == placement.word
    assert plan.missing_word not in {p.display for p, _ in end}


def test_the_missing_word_and_a_word_twice_are_refused(case_book, timings):
    words, grid_id = _words(case_book)
    missing = case_book.puzzles[0].case.missing_word
    for bad in ([missing], ["NOTAWORD"], [words[0], words[0]]):
        with pytest.raises(PackError, match="spotlights"):
            plan_case_round(case_book, 1, grid_id, timings, spotlights=bad)


def test_a_longer_reveal_moves_every_later_step(case_book, timings, settings):
    plan = _plan(case_book, timings)
    longer = with_spotlight_reveals(plan, [4.0, 9.0, 4.0])
    assert longer.reveal_start_s == plan.reveal_start_s + 5
    assert longer.spotlight_starts_s[2] == plan.spotlight_starts_s[2] + 5
    assert _state(longer, settings, longer.spotlight_starts_s[1] + 13).phase == "spotlight_reveal"
    assert _state(longer, settings, longer.reveal_start_s).phase == "reveal"


def _document(case_book, timings, screens, settings):
    draft = draft_case_episode(
        case_book,
        1,
        timings,
        screens,
        settings,
        episode_id="case-001",
        seed=3,
        audience="general",
        style_id="cozy_mystery",
    )
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
        for spotlight in choice["spotlights"]:
            spotlight["lines"] = {}
    for item in data.get("breaks", []):
        item["lines"] = {}
    return data


@pytest.fixture(scope="module")
def document(case_book, timings, screens, settings):
    return _document(case_book, timings, replace(screens, spotlights_per_puzzle=3), settings)


def _parse(document, case_book, change=None):
    data = copy.deepcopy(document)
    if change:
        change(data)
    return parse_case_spec(json.dumps(data), case_book)


def test_the_drafter_picks_pack_words_the_same_way_every_time(
    case_book, document, timings, screens
):
    again = _document(case_book, timings, replace(screens, spotlights_per_puzzle=3), _settings())
    assert again == document
    spec = _parse(document, case_book)
    for choice, puzzle in zip(spec.rounds, case_book.puzzles, strict=False):
        words = [spotlight.word for spotlight in choice.spotlights]
        assert len(words) == len(set(words)) == 3
        assert all(word in puzzle.words and word != puzzle.case.missing_word for word in words)
        assert words == sorted(words, key=puzzle.words.index)
        assert "nudge" not in choice.lines


def _settings():
    return load_video_settings(ROOT / "config" / "video.toml")


def test_pick_spotlights_varies_the_direction_and_never_exceeds_the_grid(case_book):
    puzzle = case_book.puzzles[0]
    grid = next(g for g in puzzle.grids if g.source == "video")
    chosen = pick_spotlights(puzzle, grid.grid_id, 3, seed=1)
    by_word = {p.display: p for p in grid.placements}
    assert len({(by_word[w].dr, by_word[w].dc) for w in chosen}) >= 2
    assert len(pick_spotlights(puzzle, grid.grid_id, 99, seed=1)) == len(grid.placements)


@pytest.mark.parametrize(
    ("change", "match"),
    [
        (lambda d: d["rounds"][0]["spotlights"][0].update(word="NOTAWORD"), "not a placed word"),
        (lambda d: d["rounds"][0].update(spotlights=[]), "must list a word"),
        (
            lambda d: d["rounds"][0]["spotlights"].append(d["rounds"][0]["spotlights"][0]),
            "listed twice",
        ),
        (lambda d: d["rounds"][0]["spotlights"][0].update(extra=1), "unknown key"),
        (lambda d: d["rounds"][0]["spotlights"][0].update(lines={"nudge": "x"}), "unknown key"),
        (lambda d: d["rounds"][0].update(lines={"nudge": "Keep going."}), "no nudge"),
        (lambda d: d["rounds"][0]["spotlights"][0].update(lines={"prompt": "TODO: x"}), "TODO"),
    ],
)
def test_a_bad_spotlight_is_refused(case_book, document, change, match):
    with pytest.raises(PackError, match=match):
        _parse(document, case_book, change)


def test_the_missing_word_is_refused_as_a_spotlight(case_book, document):
    missing = case_book.puzzles[0].case.missing_word

    def change(data):
        data["rounds"][0]["spotlights"][0]["word"] = missing

    with pytest.raises(PackError, match="not a placed word"):
        _parse(document, case_book, change)


def test_a_spec_without_spotlights_stays_a_free_solve(case_book, document, timings, screens):
    def change(data):
        for choice in data["rounds"]:
            del choice["spotlights"]

    spec = _parse(document, case_book, change)
    assert all(not choice.spotlights for choice in spec.rounds)
    settings = _settings()
    plan = plan_case_episode(spec, case_book, timings, screens, settings)
    assert all(
        not segment.round_plan.spotlights
        for segment in plan.segments
        if segment.kind == "case_round"
    )


def _round_start(plan) -> float:
    """Seconds into the video where the first puzzle round starts."""
    first = next(s for s in plan.segments if s.kind == "case_round")
    return sum(s.frames for s in plan.segments if s.index < first.index) / plan.fps


def _voice(seconds):
    return Voiceover(TIMING, lambda text: seconds)


def _lined(document):
    """Distinct lines: an episode may not repeat one."""
    data = copy.deepcopy(document)
    for i, spotlight in enumerate(data["rounds"][0]["spotlights"], start=1):
        spotlight["lines"] = {"prompt": f"Find number {i}.", "reveal": f"There it is, {i}."}
    return data


def test_lines_sit_in_their_windows_and_a_long_comment_stretches_its_reveal(
    case_book, document, timings, screens
):
    settings = _settings()
    spec = parse_case_spec(json.dumps(_lined(document)), case_book)
    quiet = plan_case_episode(spec, case_book, timings, screens, settings, _voice(2.0))
    rounds = [s.round_plan for s in quiet.segments if s.kind == "case_round" and s.start_frame == 0]
    first = rounds[0]
    assert [s.reveal_s for s in first.spotlights] == [4.0] * 3  # 0.5 + 2 + 0.5 fits in 4 s
    slow = plan_case_episode(spec, case_book, timings, screens, settings, _voice(6.0))
    stretched = next(
        s.round_plan for s in slow.segments if s.kind == "case_round" and s.start_frame == 0
    )
    round_start = _round_start(slow)
    assert [s.reveal_s for s in stretched.spotlights] == pytest.approx([7.0] * 3)  # lead + 6 + tail
    reveals = [cue for cue in slow.cues if cue.text.startswith("There it is")]
    assert len(reveals) == 3
    for cue, start, spotlight in zip(
        reveals, stretched.spotlight_starts_s, stretched.spotlights, strict=True
    ):
        # Each comment starts a lead after its find, so none runs into the next spotlight.
        assert cue.start_s == pytest.approx(
            round_start + start + spotlight.prompt_s + spotlight.countdown_s + TIMING.lead_s
        )
        assert cue.end_s + TIMING.tail_s <= round_start + start + spotlight.duration_s + 1e-6


def test_a_prompt_line_that_outlasts_its_countdown_names_itself(
    case_book, document, timings, screens
):
    spec = parse_case_spec(json.dumps(_lined(document)), case_book)
    with pytest.raises(PlanError, match="puzzle 1 spotlight 1: the prompt line is too long"):
        plan_case_episode(spec, case_book, timings, screens, _settings(), _voice(20.0))


def test_the_clock_ticks_at_the_end_of_each_countdown_and_the_find_ticks(
    case_book, document, timings, screens
):
    spec = parse_case_spec(json.dumps(document), case_book)
    plan = plan_case_episode(spec, case_book, timings, screens, _settings(), _voice(1.0))
    first = next(s for s in plan.segments if s.kind == "case_round").round_plan
    begin = _round_start(plan)
    inside = [e for e in plan.sounds if begin <= e.start_s < begin + first.duration_s]
    clock = [e.start_s - begin for e in inside if e.sound == CLOCK]
    ticks = [e.start_s - begin for e in inside if e.sound == TICK]
    for start, spotlight in zip(first.spotlight_starts_s, first.spotlights, strict=True):
        found_at = start + spotlight.prompt_s + spotlight.countdown_s
        assert [t for t in clock if found_at - 3.5 < t <= found_at] == pytest.approx(
            [found_at - 3, found_at - 2, found_at - 1]
        )
    assert len(clock) == 3 * 3
    assert ticks == pytest.approx(sorted(first.found_times_s))


def test_spotlight_frames_stay_inside_the_safe_zone_and_the_letters_stay_legible(
    case_book, timings, settings, theme, font_folder
):
    plan = _plan(case_book, timings)
    layout = build_layout(settings)
    composer = CaseRoundComposer(
        plan, attribution_badge(case_book), settings, theme, FontRegistry(font_folder), layout
    )
    first = plan.spotlight_starts_s[0]
    for t in (first + 1, first + 5, first + 9.5, first + 13, plan.reveal_start_s + 1):
        assert composer.frame(t).size == (settings.stage.width, settings.stage.height)
    safe = settings.safe_zone.area(settings.stage)
    names = {drawn.name for drawn in composer.drawn_text}
    assert {"callout", "timer", "word_bank"} <= names
    for drawn in composer.drawn_text:
        assert drawn.box.inside(safe), drawn.name
        if drawn.name in {"callout", "timer"}:
            assert drawn.box.inside(drawn.allowed), drawn
    # The smallest video grid is 12 cells. Its letters must stay readable on a phone.
    assert plan.grid.size == 12
    assert composer.phone_letter_px() >= settings.phone.min_letter_px


def test_the_timer_bar_drains_once_across_all_spotlights_and_never_refills(
    case_book, timings, settings, theme, font_folder
):
    plan = _plan(case_book, timings)
    composer = CaseRoundComposer(
        plan,
        attribution_badge(case_book),
        settings,
        theme,
        FontRegistry(font_folder),
        build_layout(settings),
    )
    bar = composer.layout.timer_bar
    row = int(bar.y + bar.h / 2)
    fills = {composer.color("bar_fill")[:3], composer.color("bar_low")[:3]}

    def filled_px(t):
        frame = composer.frame(t).convert("RGB")
        return sum(frame.getpixel((x, row)) in fills for x in range(int(bar.x), int(bar.right)))

    # Sample through every prompt, countdown and reveal. A refill at a word boundary would show as
    # a rise between two samples.
    first = plan.spotlight_starts_s[0]
    times = [first + step * 0.5 for step in range(int((plan.reveal_start_s - first) * 2))]
    widths = [filled_px(t) for t in times]
    assert widths[0] > widths[-1]
    assert all(later <= earlier for earlier, later in zip(widths, widths[1:], strict=False))


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("spotlight_tick_s = 3.0", "spotlight_tick_s = 11.0", "spotlight_tick_s"),
        ("spotlight_countdown_s = 10.0", "spotlight_countdown_s = 0", "above 0"),
        ("spotlight_prompt_s = 2.0", "", "spotlight_prompt_s"),
    ],
)
def test_a_bad_spotlight_timing_is_refused(tmp_path, old, new, expected):
    text = PROFILE.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "case_file.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_case_profile(path)


@pytest.mark.parametrize("bad", ["-1", "2.5", '"4"', "true"])
def test_a_bad_spotlight_count_is_refused(tmp_path, bad):
    text = PROFILE.read_text(encoding="utf-8")
    path = tmp_path / "case_file.toml"
    path.write_text(
        text.replace("spotlights_per_puzzle = 4", f"spotlights_per_puzzle = {bad}"),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="spotlights_per_puzzle"):
        load_case_episode(path)
