from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import attribution_badge
from pack_contract.clue import clue_letters
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.case_round import plan_case_round
from kdp_longform.domain.case_round import case_state_at
from kdp_longform.domain.clue import clue_prefix
from kdp_longform.domain.episode_plan import round_parts
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_layout, safe_zone_violations
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.config import ConfigError, load_case_profile, load_theme
from kdp_longform.infrastructure.fonts import FontRegistry

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = PACKS / "story_v2.video_pack.json"


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def timings():
    return load_case_profile(PROFILE)


def _plan(case_book, timings, position=1, size=12, **extra):
    grid_id = next(
        grid.grid_id
        for grid in case_book.puzzles[position - 1].grids
        if grid.source == "video" and grid.size == size
    )
    return plan_case_round(case_book, position, grid_id, timings, **extra)


def _state(plan, settings, t):
    return case_state_at(plan, t, settings.camera, settings.layout.board_size)


@pytest.mark.parametrize(("size", "solve"), [(12, 60), (13, 60), (15, 90), (17, 90)])
def test_solve_time_follows_the_grid_size(case_book, timings, size, solve):
    assert _plan(case_book, timings, size=size).solve_s == solve


def test_plan_takes_its_text_from_the_pack(case_book, timings):
    plan = _plan(case_book, timings, position=5)
    assert plan.title == "Puzzle 2 of 3"
    assert plan.subtitle == "Copper Mill · Cloth"
    assert plan.note == "Ink marks the desk."
    assert plan.clue == "The Clerk carried the Ledger."
    assert plan.words == case_book.puzzles[4].words
    assert [p.display for p in plan.targets] == [w for w in plan.words if w != "SHEARS"]


def test_steps_run_in_order_with_the_profile_timings(case_book, settings, timings):
    plan = _plan(case_book, timings)
    assert plan.reveal_start_s == 4 + 60
    assert plan.missing_start_s == 64 + 8 * 1.5
    assert plan.clue_start_s == 76 + 4
    assert plan.note_start_s == 80 + 6
    assert plan.duration_s == 86 + 6 + 2  # a short note: the minimum, then the extra
    starts = {
        "establish": 0,
        "solve": plan.establish_s,
        "reveal": plan.reveal_start_s,
        "missing": plan.missing_start_s,
        "clue": plan.clue_start_s,
        "note": plan.note_start_s,
    }
    for phase, start in starts.items():
        assert _state(plan, settings, start).phase == phase


def test_a_long_note_stays_for_its_reading_time(case_book, timings):
    story = case_book.story
    long_beats = (" ".join(["word"] * 30),) * 3
    mystery = replace(story.mysteries[0], beats=long_beats)
    book = replace(case_book, story=replace(story, mysteries=(mystery, story.mysteries[1])))
    assert _plan(book, timings).note_s == pytest.approx(12.0)  # 30 words at 180 a minute, + 2
    assert _plan(book, replace(timings, note_extra_s=0)).note_s == pytest.approx(10.0)


def test_every_placed_word_is_revealed_exactly_and_the_missing_word_never(
    case_book, settings, timings
):
    plan = _plan(case_book, timings)
    sweeps = _state(plan, settings, plan.duration_s).sweeps
    assert [placement.display for placement, _ in sweeps] == [
        word for word in plan.words if word != plan.missing_word
    ]
    for placement, progress in sweeps:
        assert progress == 1.0
        assert plan.grid.spelled_by(placement) == placement.word
    assert _state(plan, settings, plan.reveal_start_s - 0.01).sweeps == ()


@pytest.mark.parametrize("position", range(1, 7))
@pytest.mark.parametrize("size", [12, 13, 15, 17])
def test_lit_cells_spell_the_shown_sentence_at_every_moment(
    case_book, settings, timings, position, size
):
    plan = _plan(case_book, timings, position=position, size=size)
    used = {cell for placement in plan.grid.placements for cell in placement.cells()}
    assert not used.intersection(plan.clue_cells)
    assert list(plan.clue_cells) == sorted(plan.clue_cells)  # reading order
    assert _state(plan, settings, plan.clue_start_s).clue_lit == 0
    before = 0
    for step in range(61):
        lit = _state(plan, settings, plan.clue_start_s + step / 10).clue_lit
        shown = clue_prefix(plan.clue, lit)
        assert plan.grid.letters_at(plan.clue_cells[:lit]) == clue_letters(shown)
        assert plan.clue.startswith(shown) and lit >= before
        before = lit
    assert before == len(plan.clue_cells)
    assert clue_prefix(plan.clue, before) == plan.clue


def test_clue_prefix_stops_at_a_letter_until_the_last_one():
    assert clue_prefix("Hi, ox.", 0) == ""
    assert clue_prefix("Hi, ox.", 2) == "Hi"
    assert clue_prefix("Hi, ox.", 3) == "Hi, o"
    assert clue_prefix("Hi, ox.", 4) == "Hi, ox."


def test_step_progress_moves_in_the_steps_with_nothing_else_moving(case_book, settings, timings):
    plan = _plan(case_book, timings)
    for start, length in (
        (plan.missing_start_s, plan.missing_s),
        (plan.clue_start_s, plan.clue_s),
        (plan.note_start_s, plan.note_s),
    ):
        assert _state(plan, settings, start + length / 2).step_progress == pytest.approx(0.5)


def test_plan_refuses_what_it_cannot_show(case_book, timings):
    plain = replace(case_book, puzzles=(replace(case_book.puzzles[0], case=None),))
    with pytest.raises(PackError, match="not a case file puzzle"):
        plan_case_round(plain, 1, None, timings)
    with pytest.raises(PackError, match="no matching grid"):
        plan_case_round(case_book, 1, "p9-print", timings)
    assert plan_case_round(case_book, 1, "p1-print", timings).grid.source == "print"
    with pytest.raises(PlanError, match="no solve_s for 12"):
        plan_case_round(case_book, 1, None, replace(timings, solve_s={13: 60.0}))
    for bad in (0, -1, 91, float("nan")):
        with pytest.raises(PlanError, match="solve time"):
            plan_case_round(case_book, 1, None, timings, solve_s=bad)
    story = case_book.story
    silent = replace(story.mysteries[0], opening=None, beats=None, reveal=None)
    book_without = replace(case_book, story=replace(story, mysteries=(silent,)))
    with pytest.raises(PackError, match="no narrative text"):
        plan_case_round(book_without, 1, None, timings)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("missing_s = 4.0", "", "missing"),
        ("missing_s = 4.0", "missing_s = 4.0\nextra = 1", "unknown"),
        ("missing_s = 4.0", "missing_s = 0", "above 0"),
        ("missing_s = 4.0", "missing_s = true", "above 0"),
        ("note_min_s = 6.0", "note_min_s = inf", "above 0"),
        ("note_extra_s = 2.0", "note_extra_s = -1", "0 or above"),
        ("note_extra_s = 2.0", "note_extra_s = false", "0 or above"),
        ("sweep_s = 1.0", "sweep_s = 2.0", "sweep_s"),
        ("clue_build_s = 4.5", "clue_build_s = 7.0", "clue_build_s"),
        ("12 = 60.0", "twelve = 60.0", "solve_s"),
        ("12 = 60.0", '12 = "60"', "solve_s"),
    ],
)
def test_bad_case_profile_is_refused(tmp_path, old, new, expected):
    text = PROFILE.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "case_file.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_case_profile(path)


def test_round_parts_join_into_the_whole_round(case_book, settings, timings):
    plan = _plan(case_book, timings)
    parts = round_parts(0, "case_round", plan.title, plan, 30, settings.render.max_segment_s)
    assert sum(part.frames for part in parts) == plan.duration_s * 30
    assert [part.start_frame for part in parts[1:]] == [
        part.start_frame + part.frames for part in parts[:-1]
    ]


def test_full_word_list_and_long_text_stay_inside_the_safe_zone(
    case_book, settings, theme, font_folder, timings
):
    small = _plan(case_book, timings)
    # The real books have 15 words of up to 13 characters and notes of up to 22 words.
    words = (*small.words, *(f"POTTED LAUREL{i}" for i in range(6)))
    plan = replace(
        small,
        words=words,
        note="Someone had carried the heavy lantern across the wet courtyard before midnight, "
        "and nobody in the whole house would admit it to the detective.",
    )
    layout = build_layout(settings)
    assert safe_zone_violations(layout.boxes(), settings) == []
    composer = CaseRoundComposer(
        plan,
        attribution_badge(case_book),
        settings,
        theme,
        FontRegistry(font_folder),
        layout,
    )
    long_clue = "The Stage Manager was not in the Gentleman's Smoking Room."
    assert " ".join(composer._wrap(long_clue, "heading", 56, layout.clue).lines) == long_clue
    with pytest.raises(PlanError, match="does not fit"):
        composer._wrap(long_clue * 20, "heading", 56, layout.clue)
    for t in (0, 30, plan.missing_start_s - 0.1, plan.missing_start_s + 1, plan.duration_s - 0.1):
        assert composer.frame(t).size == (settings.stage.width, settings.stage.height)
    names = {drawn.name for drawn in composer.drawn_text}
    assert {"badge", "word_bank", "callout", "clue", "note", "missing", "timer"} <= names
    safe = settings.safe_zone.area(settings.stage)
    for drawn in composer.drawn_text:
        assert drawn.box.inside(safe), drawn.name
        if drawn.name in {"word_bank", "callout", "clue", "note", "missing"}:
            assert drawn.box.inside(drawn.allowed), drawn
    for row, col in plan.clue_cells:
        assert composer.clue_mark(row, col).inside(composer.geometry.cell_rect(row, col))


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('clue_highlight = "#4fa3a5"', "", "lacks clue_highlight"),
        ('heading = "oswald-bold"', "", "lacks heading"),
        ("clue_highlight_alpha = 160", "clue_highlight_alpha = 300", "0 to 255"),
        ('clue_highlight = "#4fa3a5"', 'clue_highlight = "teal"', "#rrggbb"),
    ],
)
def test_incomplete_theme_is_refused(tmp_path, old, new, expected):
    text = (ROOT / "config" / "themes" / "cozy_mystery.toml").read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "other.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_theme(path)
