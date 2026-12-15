"""The coordinate round (docs/plans/spotlight-case-format.md): the pack placement is the answer."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import attribution_badge
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.domain.coordinate_round import (
    DIRECTIONS,
    answer_text,
    coordinate_state_at,
    direction_name,
    plan_coordinate_round,
)
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_layout
from kdp_longform.domain.narration import CLOCK, TICK
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.config import (
    ConfigError,
    load_case_episode,
    load_case_profile,
    load_video_settings,
)
from kdp_longform.infrastructure.coordinate_composer import CoordinateRoundComposer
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
    return replace(
        load_case_episode(PROFILE),
        spotlights_per_puzzle=2,
        odd_one_out_after_puzzles=(2,),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(2,),
    )


@pytest.fixture(scope="module")
def video():
    return load_video_settings(ROOT / "config" / "video.toml")


def _grid(book, position=1):
    return next(g for g in book.puzzles[position - 1].grids if g.source == "video")


def _plan(book, timings, position=1, index=0):
    grid = _grid(book, position)
    return plan_coordinate_round(
        grid, grid.placements[index].display, "Coordinate round", "s", timings
    )


def test_the_answer_is_the_pack_placement_counted_from_one(case_book, timings):
    grid = _grid(case_book)
    for placement in grid.placements:
        plan = plan_coordinate_round(grid, placement.display, "t", "s", timings)
        text = answer_text(plan.target)
        assert text.startswith(f"Row {placement.row + 1} · Column {placement.col + 1} · reads ")
        assert text.endswith(direction_name(placement))
        # The named start and direction read the word from the grid.
        assert grid.spelled_by(plan.target) == placement.word
    assert len(set(DIRECTIONS.values())) == 8


def test_a_word_that_the_pack_did_not_place_is_refused(case_book, timings):
    grid = _grid(case_book)
    missing = case_book.puzzles[0].case.missing_word
    for word in (missing, "NOTAWORD", grid.placements[0].word.lower()):
        with pytest.raises(PackError, match="not a placed word"):
            plan_coordinate_round(grid, word, "t", "s", timings)


def test_the_round_names_the_word_counts_down_and_reveals_exactly_its_cells(
    case_book, timings, video
):
    plan = _plan(case_book, timings)
    assert (plan.prompt_s, plan.countdown_s, plan.reveal_s) == (2, 10, 4)

    def state(t):
        return coordinate_state_at(plan, t, video.layout.board_size)

    assert [state(t).phase for t in (0, 2, 11.9, 12, 15.9)] == [
        "prompt",
        "countdown",
        "countdown",
        "reveal",
        "reveal",
    ]
    assert state(2).timer_remaining_s == 10 and state(7).timer_remaining_s == pytest.approx(5)
    assert state(11.99).sweeps == ()  # nothing lights before the answer
    ((placement, progress),) = state(plan.duration_s).sweeps
    assert progress == 1.0 and placement == plan.target
    assert plan.grid.spelled_by(placement) == placement.word


def _document(case_book, timings, screens, video):
    draft = draft_case_episode(
        case_book, 1, timings, screens, video, episode_id="case-001", seed=5,
        audience="general", style_id="cozy_mystery",
    )  # fmt: skip
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
        for spotlight in choice.get("spotlights", []):
            spotlight["lines"] = {}
    for item in data["breaks"]:
        item["lines"] = {}
    return data


@pytest.fixture(scope="module")
def document(case_book, timings, screens, video):
    return _document(case_book, timings, screens, video)


def _parse(document, case_book, change=None):
    data = copy.deepcopy(document)
    if change:
        change(data)
    return parse_case_spec(json.dumps(data), case_book)


def test_the_drafter_adds_a_coordinate_round_after_the_odd_one_out(
    case_book, document, timings, screens, video
):
    assert document == _document(case_book, timings, screens, video)
    assert [(b["type"], b["after_puzzle"]) for b in document["breaks"]] == [
        ("odd_one_out", 2),
        ("coordinate", 2),
    ]
    spec = _parse(document, case_book)
    coordinate = spec.breaks[1]
    spotlit = {s.word for s in spec.rounds[1].spotlights}
    assert coordinate.word not in spotlit  # a word that no spotlight showed
    grid = _grid(case_book, 2)
    assert coordinate.word in {p.display for p in grid.placements}


@pytest.mark.parametrize(
    ("change", "match"),
    [
        (lambda d: d["breaks"][1].update(word="NOTAWORD"), "not a placed word"),
        (lambda d: d["breaks"][1].pop("word"), "required field is missing"),
        (lambda d: d["breaks"][1].update(options=["A", "B", "C", "D"]), "unknown key"),
        (lambda d: d["breaks"][0].update(word="X"), "unknown key"),
        (lambda d: d["breaks"].append(copy.deepcopy(d["breaks"][1])), "two coordinate"),
        (lambda d: d["breaks"][1].update(lines={"prompt": "TODO: x"}), "TODO"),
    ],
)
def test_a_bad_coordinate_break_is_refused(case_book, document, change, match):
    with pytest.raises(PackError, match=match):
        _parse(document, case_book, change)


def test_the_missing_word_is_no_coordinate_answer(case_book, document):
    missing = case_book.puzzles[1].case.missing_word

    def change(data):
        data["breaks"][1]["word"] = missing

    with pytest.raises(PackError, match="not a placed word"):
        _parse(document, case_book, change)


def _voice(seconds):
    return Voiceover(TIMING, lambda text: seconds)


def _coordinate_plans(plan):
    return [
        s.round_plan for s in plan.segments if s.kind == "coordinate_round" and s.start_frame == 0
    ]


def test_the_video_has_the_round_after_the_odd_one_out_as_its_own_chapter(
    case_book, document, timings, screens, video
):
    spec = _parse(document, case_book)
    plan = plan_case_episode(spec, case_book, timings, screens, video)
    titles = [chapter.title for chapter in plan.chapters]
    assert titles[titles.index("Odd one out") + 1] == "Coordinate round"
    assert titles.index("Coordinate round") == titles.index("Puzzle 3") - 1
    (coordinate,) = _coordinate_plans(plan)
    assert coordinate.target.display == spec.breaks[1].word
    assert coordinate.duration_s == 16 and coordinate.duration_s >= video.chapters.min_length_s


def test_the_lines_sit_in_their_windows_and_the_clock_ticks_before_the_answer(
    case_book, document, timings, screens, video
):
    def lined(data):
        data["breaks"][1]["lines"] = {"prompt": "Where is it?", "reveal": "Right there."}

    spec = _parse(document, case_book, lined)
    quick = plan_case_episode(spec, case_book, timings, screens, video, _voice(2.0))
    assert _coordinate_plans(quick)[0].reveal_s == 4
    slow = plan_case_episode(spec, case_book, timings, screens, video, _voice(7.0))
    (coordinate,) = _coordinate_plans(slow)
    assert coordinate.reveal_s == pytest.approx(0.5 + 7 + 0.5)  # lead, line, tail
    first = next(s for s in slow.segments if s.kind == "coordinate_round")
    begin = sum(s.frames for s in slow.segments if s.index < first.index) / slow.fps
    inside = [e for e in slow.sounds if begin <= e.start_s < begin + coordinate.duration_s]
    clock = sorted(e.start_s - begin for e in inside if e.sound == CLOCK)
    assert clock == pytest.approx([coordinate.found_s - i for i in (3, 2, 1)])
    assert [e.start_s - begin for e in inside if e.sound == TICK] == pytest.approx(
        [coordinate.found_s]
    )
    with pytest.raises(PlanError, match="coordinate prompt is too long"):
        plan_case_episode(spec, case_book, timings, screens, video, _voice(12.0))


def test_the_board_shows_numbers_and_every_frame_stays_in_the_safe_zone(
    case_book, timings, video, theme, font_folder
):
    plan = _plan(case_book, timings)
    composer = CoordinateRoundComposer(
        plan,
        attribution_badge(case_book),
        video,
        theme,
        FontRegistry(font_folder),
        build_layout(video),
    )
    for t in (0.5, 4, 11.5, 12.5, 15):
        assert composer.frame(t).size == (video.stage.width, video.stage.height)
    safe = video.safe_zone.area(video.stage)
    names = {drawn.name for drawn in composer.drawn_text}
    assert {"clue", "callout", "timer"} <= names
    for drawn in composer.drawn_text:
        assert drawn.box.inside(safe), drawn.name
        if drawn.name in {"clue", "callout", "timer"}:
            assert drawn.box.inside(drawn.allowed), drawn
    # The numbers sit in the paper margin, so they never cover a letter.
    margin = composer.geometry.board.x
    assert margin > 0
    assert composer.phone_letter_px() >= video.phone.min_letter_px


def test_a_bad_coordinate_setting_is_refused(tmp_path):
    text = PROFILE.read_text(encoding="utf-8")
    path = tmp_path / "case_file.toml"
    path.write_text(
        text.replace("coordinate_after_puzzles = [6, 10]", "coordinate_after_puzzles = [-1]"),
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="coordinate_after_puzzles"):
        load_case_episode(path)
