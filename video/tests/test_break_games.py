"""Break games (docs/plans/spotlight-case-format.md): the odd one out and the leftover guess."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import attribution_badge
from pack_contract.clue import clue_letters
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.case_break import decoy_candidates, odd_one_out_index
from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_round import plan_case_round
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.domain.case_round import case_state_at
from kdp_longform.domain.case_screen import CaseScreenPlan, screen_state_at
from kdp_longform.domain.clue import clue_prefix, leftover_shown, leftover_text
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_layout, build_screen_layout
from kdp_longform.domain.narration import CHIME, CLOCK
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.config import (
    ConfigError,
    load_case_episode,
    load_case_profile,
    load_video_settings,
)
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.screen_composer import ScreenComposer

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
        spotlights_per_puzzle=0,
        odd_one_out_after_puzzles=(2,),
        leftover_guess_puzzles=(2,),
    )


@pytest.fixture(scope="module")
def video():
    return load_video_settings(ROOT / "config" / "video.toml")


def _grid(book, position=1):
    puzzle = book.puzzles[position - 1]
    return puzzle, next(g for g in puzzle.grids if g.source == "video")


def _options(book, position=1):
    """Three placed words of the puzzle and a valid decoy, in the order A to D."""
    puzzle, grid = _grid(book, position)
    own = [placement.display for placement in grid.placements[:3]]
    return [*own, decoy_candidates(book, puzzle)[0]]


def test_the_decoy_is_the_one_word_outside_the_puzzle(case_book):
    puzzle, grid = _grid(case_book)
    options = _options(case_book)
    assert odd_one_out_index(case_book, puzzle, grid, tuple(options), "x") == 3
    shuffled = (options[3], *options[:3])
    assert odd_one_out_index(case_book, puzzle, grid, shuffled, "x") == 0


def test_decoys_are_pack_words_that_hide_no_clue(case_book):
    puzzle, _ = _grid(case_book)
    candidates = decoy_candidates(case_book, puzzle)
    every_word = {word for other in case_book.puzzles for word in other.words}
    missing = {other.case.missing_word for other in case_book.puzzles}
    assert candidates and set(candidates) <= every_word
    assert not set(candidates) & (set(puzzle.words) | missing)


def test_a_bad_option_set_is_refused(case_book):
    puzzle, grid = _grid(case_book)
    own, decoy = _options(case_book)[:3], _options(case_book)[3]
    missing = puzzle.case.missing_word
    other_missing = case_book.puzzles[1].case.missing_word
    other_word = next(w for w in case_book.puzzles[1].words if w != other_missing)
    bad = {
        "three words": (*own, decoy)[:3],
        "twice": (own[0], own[0], own[1], decoy),
        "two decoys": (own[0], own[1], decoy, decoy + "S"),
        "no decoy": (*own, case_book.puzzles[0].words[-1]),
        "the puzzle's own missing word": (*own, missing),
        "another puzzle's missing word": (*own, other_missing),
        "a word that is in no puzzle": (*own, "INVENTED"),
    }
    for name, options in bad.items():
        with pytest.raises(PackError):
            odd_one_out_index(case_book, puzzle, grid, tuple(options), name)
    # A word that is in the list of this puzzle is no decoy, even when it is not placed.
    assert other_word not in puzzle.words


def _document(case_book, timings, screens, video):
    draft = draft_case_episode(
        case_book,
        1,
        timings,
        screens,
        video,
        episode_id="case-001",
        seed=5,
        audience="general",
        style_id="cozy_mystery",
    )
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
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


def test_the_drafter_puts_the_breaks_where_the_config_says(
    case_book, document, timings, screens, video
):
    assert document == _document(case_book, timings, screens, video)  # same seed, same draft
    spec = _parse(document, case_book)
    assert [(item.type, item.after_puzzle) for item in spec.breaks] == [("odd_one_out", 2)]
    assert [choice.leftover_guess for choice in spec.rounds] == [False, True, False]
    # An entry beyond the mystery's puzzles is skipped, and an empty list drafts none.
    far = replace(screens, odd_one_out_after_puzzles=(9,), leftover_guess_puzzles=())
    data = _document_without_breaks(case_book, timings, far, video)
    assert "breaks" not in data


def _document_without_breaks(case_book, timings, screens, video):
    draft = draft_case_episode(
        case_book, 1, timings, screens, video, episode_id="a", seed=1, audience="general",
        style_id="cozy_mystery",
    )  # fmt: skip
    return json.loads(draft.text)


def test_the_drafter_needs_a_free_decoy(case_book, timings, screens, video):
    # With every other puzzle's words copied into this one, no word is free to be a decoy.
    first = case_book.puzzles[0]
    every = tuple({word for other in case_book.puzzles for word in other.words})
    crowded = replace(case_book, puzzles=(replace(first, words=every), *case_book.puzzles[1:]))
    with pytest.raises(PlanError, match="no word is free"):
        draft_case_episode(
            crowded, 1, timings, replace(screens, odd_one_out_after_puzzles=(1,)), video,
            episode_id="a", seed=1, audience="general", style_id="cozy_mystery",
        )  # fmt: skip


@pytest.mark.parametrize(
    ("change", "match"),
    [
        (lambda d: d["breaks"][0].update(after_puzzle=9), "no puzzle 9"),
        (lambda d: d["breaks"][0].update(type="quiz"), "must be one of"),
        (lambda d: d["breaks"][0].update(options=d["breaks"][0]["options"][:3]), "4 different"),
        (lambda d: d["breaks"][0].update(options=["NOPE", "A", "B", "C"]), "exactly 3 words"),
        (lambda d: d["breaks"].append(copy.deepcopy(d["breaks"][0])), "two odd_one_out"),
        (lambda d: d["breaks"][0].update(extra=1), "unknown key"),
        (lambda d: d["breaks"][0].update(lines={"nudge": "x"}), "unknown key"),
        (lambda d: d["breaks"][0].update(lines={"prompt": "TODO: x"}), "TODO"),
        (lambda d: d["rounds"][0].update(lines={"guess": "Guess."}), "needs leftover_guess"),
        (lambda d: d["rounds"][1].update(leftover_guess="yes"), "true or false"),
    ],
)
def test_a_bad_break_is_refused(case_book, document, change, match):
    with pytest.raises(PackError, match=match):
        _parse(document, case_book, change)


def test_a_made_for_kids_spec_has_no_comment_prompt_in_a_break_line(case_book, document):
    def change(data):
        data["audience"] = "made_for_kids"
        data["breaks"][0]["lines"] = {"prompt": "Comment the letter."}

    with pytest.raises(PackError, match="comment prompt"):
        _parse(document, case_book, change)


def _is_odd(segment) -> bool:
    return segment.kind == "case_screen" and segment.round_plan.kind == "odd_one_out"


def _plan(spec, case_book, timings, screens, video, voice=None):
    return plan_case_episode(spec, case_book, timings, screens, video, voice)


def test_the_odd_one_out_follows_its_puzzle_as_its_own_chapter(
    case_book, document, timings, screens, video
):
    plan = _plan(_parse(document, case_book), case_book, timings, screens, video)
    titles = [chapter.title for chapter in plan.chapters]
    assert titles.index("Odd one out") == titles.index("Puzzle 3") - 1
    screens_of_kind = [
        s.round_plan
        for s in plan.segments
        if s.kind == "case_screen" and s.round_plan.kind == "odd_one_out"
    ]
    (odd,) = {id(s): s for s in screens_of_kind}.values()
    assert odd.duration_s == 2 + 6 + 4  # appear, answer, reveal
    assert odd.answer_at_s == 8
    assert odd.options[odd.odd_index] not in case_book.puzzles[1].words
    assert sum(w in case_book.puzzles[1].words for w in odd.options) == 3


def test_odd_one_out_options_appear_one_by_one_and_the_clock_ends_at_the_answer():
    plan = CaseScreenPlan(
        "odd_one_out", "t", "s", 12, build_s=2, appear_s=0.5, options=("A", "B", "C", "D"),
        odd_index=1, answer_at_s=8,
    )  # fmt: skip
    assert screen_state_at(plan, 0).appeared == (0, 0, 0, 0)
    assert screen_state_at(plan, 1.2).appeared == pytest.approx((1.0, 1.0, 0.4, 0.0))
    assert all(value == 1.0 for value in screen_state_at(plan, 2.5).appeared)


def test_the_prompt_must_end_before_the_clock_and_the_comment_stretches_the_reveal(
    case_book, document, timings, screens, video
):
    def lined(data):
        data["breaks"][0]["lines"] = {"prompt": "Pick the odd one.", "reveal": "That one."}

    spec = _parse(document, case_book, lined)

    def long_voice(seconds):
        return Voiceover(TIMING, lambda text: seconds)

    quick = _plan(spec, case_book, timings, screens, video, long_voice(2.0))
    odd = next(s.round_plan for s in quick.segments if _is_odd(s))
    assert odd.duration_s == 12  # a short comment fits in the 4 s reveal
    slow = _plan(spec, case_book, timings, screens, video, long_voice(7.0))
    odd = next(s.round_plan for s in slow.segments if _is_odd(s))
    assert odd.duration_s == pytest.approx(8 + 0.5 + 7 + 0.5)
    with pytest.raises(PlanError, match="odd one out prompt is too long"):
        _plan(spec, case_book, timings, screens, video, long_voice(9.0))
    chimes = [e for e in slow.sounds if e.sound == CHIME]
    assert chimes  # the answer chimes when the odd word shows


def test_the_odd_one_out_screen_fits_the_safe_zone_and_a_long_word_is_refused(
    case_book, document, timings, screens, video, theme, font_folder
):
    plan = _plan(_parse(document, case_book), case_book, timings, screens, video)
    odd = next(s.round_plan for s in plan.segments if _is_odd(s))
    layout = build_screen_layout(video)
    composer = ScreenComposer(
        odd, attribution_badge(case_book), video, theme, FontRegistry(font_folder), layout
    )
    for t in (0.2, 1.0, 3.0, 7.9, 8.1, 11.9):
        assert composer.frame(t).size == (video.stage.width, video.stage.height)
    safe = video.safe_zone.area(video.stage)
    assert {"option", "countdown"} <= {drawn.name for drawn in composer.drawn_text}
    for drawn in composer.drawn_text:
        assert drawn.box.inside(safe), drawn.name
    wide = replace(odd, options=(*odd.options[:3], "W" * 120))
    with pytest.raises(PlanError, match="does not fit its card"):
        ScreenComposer(
            wide, attribution_badge(case_book), video, theme, FontRegistry(font_folder), layout
        )


def _guess_plan(case_book, timings, position=1):
    grid_id = _grid(case_book, position)[1].grid_id
    return plan_case_round(case_book, position, grid_id, timings, leftover_guess=True)


def test_a_leftover_guess_lights_the_cells_then_waits_then_shows_the_sentence(
    case_book, timings, video
):
    plan = _guess_plan(case_book, timings)
    free = plan_case_round(case_book, 1, plan.grid.grid_id, timings)
    assert plan.lit_start_s == free.clue_start_s
    assert plan.guess_start_s == plan.lit_start_s + timings.clue_build_s
    assert plan.clue_start_s == plan.guess_start_s + timings.guess_s
    # The cells light first, then the guess, then the sentence has its own step.
    assert plan.duration_s == free.duration_s + timings.guess_s + timings.clue_build_s

    def state(t):
        return case_state_at(plan, t, video.camera, video.layout.board_size)

    assert state(plan.lit_start_s).phase == "leftover"
    assert state(plan.guess_start_s).phase == "guess"
    assert state(plan.clue_start_s).phase == "clue"
    assert state(plan.guess_start_s - 0.01).clue_lit < len(plan.clue_cells)
    assert state(plan.guess_start_s).clue_lit == len(plan.clue_cells)  # all lit before the guess
    assert state(plan.guess_start_s).timer_remaining_s == timings.guess_s
    assert state(plan.clue_start_s - 1).timer_remaining_s == pytest.approx(1.0)
    assert state(plan.guess_start_s).countdown_s == timings.guess_s


@pytest.mark.parametrize("position", range(1, 7))
def test_the_leftover_letters_are_the_clue_letters_in_reading_order(
    case_book, timings, video, position
):
    plan = _guess_plan(case_book, timings, position)
    lit = [
        case_state_at(plan, plan.lit_start_s + step / 10, video.camera, 888).clue_lit
        for step in range(0, 46)
    ]
    assert lit == sorted(lit) and lit[0] == 0 and lit[-1] == len(plan.clue_cells)
    for count in (0, 1, 7, len(plan.clue_cells)):
        letters = plan.grid.letters_at(plan.clue_cells[:count])
        assert letters == clue_letters(plan.clue)[:count]
        assert leftover_text(letters).replace(" ", "") == letters
    # The sentence itself never shows before the guess window closes.
    assert clue_prefix(plan.clue, len(plan.clue_cells)) == plan.clue


def test_leftover_text_groups_letters_and_counts_what_shows():
    assert leftover_text("ABCDEFGHIJKL") == "ABCDE FGHIJ KL"
    assert [leftover_shown(n) for n in (0, 1, 5, 6, 10, 11)] == [0, 1, 5, 7, 11, 13]
    text = leftover_text("ABCDEFGHIJKL")
    assert text[: leftover_shown(6)] == "ABCDE F"


def test_the_guess_line_must_fit_the_window_and_the_clock_ticks_at_its_end(
    case_book, document, timings, screens, video
):
    def lined(data):
        data["rounds"][1]["lines"] = {"guess": "What does it say?"}

    spec = _parse(document, case_book, lined)

    def voice(seconds):
        return Voiceover(TIMING, lambda text: seconds)

    plan = _plan(spec, case_book, timings, screens, video, voice(3.0))
    guess = next(cue for cue in plan.cues if cue.text == "What does it say?")
    guessed = [
        s.round_plan
        for s in plan.segments
        if s.kind == "case_round" and s.start_frame == 0 and s.round_plan.guess_s
    ]
    assert len(guessed) == 1
    begin = sum(s.frames for s in plan.segments if s.index < _first_of(plan, guessed[0])) / 30
    assert guess.start_s == pytest.approx(begin + guessed[0].guess_start_s + TIMING.lead_s)
    ticks = [
        e.start_s - begin
        for e in plan.sounds
        if e.sound == CLOCK and abs(e.start_s - begin - guessed[0].clue_start_s) < 3.5
    ]
    assert ticks == pytest.approx([guessed[0].clue_start_s - i for i in (3, 2, 1)])
    with pytest.raises(PlanError, match="puzzle 2: the guess line does not fit"):
        _plan(spec, case_book, timings, screens, video, voice(11.0))


def _first_of(plan, round_plan) -> int:
    return next(s.index for s in plan.segments if s.round_plan is round_plan)


def test_leftover_and_guess_frames_stay_inside_the_safe_zone(
    case_book, timings, video, theme, font_folder
):
    plan = _guess_plan(case_book, timings)
    composer = CaseRoundComposer(
        plan,
        attribution_badge(case_book),
        video,
        theme,
        FontRegistry(font_folder),
        build_layout(video),
    )
    for t in (plan.lit_start_s + 1, plan.guess_start_s + 1, plan.clue_start_s - 0.5):
        assert composer.frame(t).size == (video.stage.width, video.stage.height)
    safe = video.safe_zone.area(video.stage)
    assert {"leftover", "timer", "missing"} <= {drawn.name for drawn in composer.drawn_text}
    for drawn in composer.drawn_text:
        assert drawn.box.inside(safe), drawn.name
        if drawn.name in {"leftover", "timer"}:
            assert drawn.box.inside(drawn.allowed), drawn


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        (
            "odd_one_out_after_puzzles = [2, 6, 10]",
            "odd_one_out_after_puzzles = [0]",
            "puzzle numbers",
        ),
        ("leftover_guess_puzzles = [4, 8]", "leftover_guess_puzzles = [1.5]", "puzzle numbers"),
        ("leftover_guess_puzzles = [4, 8]", 'leftover_guess_puzzles = "4"', "puzzle numbers"),
        ("odd_one_out_answer_s = 6.0", "odd_one_out_answer_s = 0", "above 0"),
        ("odd_one_out_build_s = 2.0", "", "odd_one_out_build_s"),
    ],
)
def test_a_bad_break_setting_is_refused(tmp_path, old, new, expected):
    text = PROFILE.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "case_file.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_case_episode(path)


def test_an_empty_break_list_is_allowed(tmp_path):
    text = PROFILE.read_text(encoding="utf-8")
    path = tmp_path / "case_file.toml"
    path.write_text(
        text.replace("odd_one_out_after_puzzles = [2, 6, 10]", "odd_one_out_after_puzzles = []"),
        encoding="utf-8",
    )
    assert load_case_episode(path).odd_one_out_after_puzzles == ()
