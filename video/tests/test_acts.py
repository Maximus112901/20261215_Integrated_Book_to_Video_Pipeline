"""The acts structure (ADR 0027). The fixture is the owner's case-004 sample, with the part of
the case 2 pack that it needs, renumbered to mystery 1 as a single-file pack requires."""

import copy
import json
import shutil
from pathlib import Path

import pytest
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_contract.story import ClueFact

from kdp_longform.application.acts_draft import acts_draft
from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.episode_outputs import round_list
from kdp_longform.application.fair_play_report import fair_play_checks
from kdp_longform.application.release_qa import (
    FAIL,
    PASS,
    WARN,
    runtime_check,
    with_runtime_band,
)
from kdp_longform.application.script_lint import script_checks
from kdp_longform.application.speech import estimated_speech_s
from kdp_longform.domain.deduction import reveal_order
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.narration import TICK
from kdp_longform.infrastructure.art_library import ArtBuild
from kdp_longform.infrastructure.config import (
    load_audio_settings,
    load_case_episode,
    load_case_profile,
)
from kdp_longform.infrastructure.release_config import load_release_settings
from kdp_longform.infrastructure.script_files import load_script_rules
from kdp_longform.main import main

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures" / "acts"
PACK = FIXTURES / "greyfinch.video_pack.json"
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"


@pytest.fixture(scope="module")
def book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def sample():
    return json.loads((FIXTURES / "case-004-acts.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rules():
    return load_script_rules(ROOT / "config" / "script_lint.toml")


@pytest.fixture(scope="module")
def build(book, settings):
    """Parse and plan a raw spec with estimated speech."""
    audio = load_audio_settings(ROOT / "config" / "audio.toml")
    voice = Voiceover(
        audio.narration,
        lambda text: estimated_speech_s(text, audio.voice.speech_wpm, audio.voice.speed),
    )
    timings, screens = load_case_profile(PROFILE), load_case_episode(PROFILE)

    def run(raw):
        spec = parse_case_spec(json.dumps(raw), book)
        plan = plan_case_episode(
            spec, book, timings, screens, settings, voice, promote=True, scenes=True, themed=True
        )
        return spec, plan

    return run


def _checks(book, build, rules, raw, earlier=()):
    spec, plan = build(raw)
    mystery = book.story.mysteries[0]
    found = script_checks(spec, raw, mystery, plan, earlier, rules)
    return {check.name: check for check in found}


def test_the_reveal_order_comes_from_the_clues(book):
    mystery = book.story.mysteries[0]
    assert [step.deduction for step in reveal_order(mystery)] == [
        ("is", "place", "Boat Shed"),
        ("not", "suspect", "Young Apprentice"),
        ("not", "suspect", "Lamp Trimmer"),
        ("is", "suspect", "Weather Watcher"),
    ]


def test_clues_with_no_single_answer_have_no_reveal_order(book):
    mystery = book.story.mysteries[0]
    open_case = copy.replace(mystery, clues=(ClueFact("not_scene", ("Lamp Room",)),))
    with pytest.raises(PlanError, match="no reveal order"):
        reveal_order(open_case)


def test_the_sample_plays_as_recorded(build, sample):
    _spec, plan = build(sample)
    recorded = (FIXTURES / "case-004-script.txt").read_text(encoding="utf-8").splitlines()
    assert [str(cue.text) for cue in plan.cues] == recorded
    assert 16 * 60 <= plan.duration_s <= 24 * 60


def test_the_sample_passes_every_script_rule(book, build, rules, sample):
    checks = _checks(book, build, rules, sample)
    assert [check for check in checks.values() if check.status == FAIL] == []
    assert checks["Case board by 1:10"].status == PASS


def _set_line(key, value):
    return lambda raw: raw["lines"].__setitem__(key, value)


def _set_evidence(index, value):
    return lambda raw: raw["rounds"][index].__setitem__("evidence", [value])


@pytest.mark.parametrize(
    "change, name",
    [
        (_set_line("hint_1", "Welcome back, try the quiet places."), "Banned phrases and sign-off"),
        (_set_line("outro", "Goodbye for now."), "Banned phrases and sign-off"),
        (_set_line("hint_1", "Look " + "again " * 30 + "please."), "Sentence length"),
        (
            _set_line("hint_2", "Still here? The board is full. One last test before you decide."),
            "Repeated sentences",
        ),
        (_set_line("who", "Was it the Weather Watcher?"), "Culprit before the reveal"),
        (_set_evidence(0, "The Oil Store is cold."), "Beats match the book clues and the board"),
        (_set_evidence(0, "Nothing to see."), "Beats match the book clues and the board"),
        (lambda raw: raw["rounds"][0].__setitem__("timer_s", 30), "Timed words and silent timers"),
        (
            lambda raw: raw["rounds"][0]["spotlights"][0]["lines"].__setitem__("prompt", "Go."),
            "Timed words and silent timers",
        ),
        (_set_line("hint_2", "Stuck again? Ask which people the clues keep away."), "Line openers"),
        (lambda raw: raw["acts"]["opening"].__setitem__(0, "Dead " * 13), "Hook first line"),
        (
            lambda raw: raw["acts"].__setitem__(
                "contract", [f"{ordinal} " + "so " * 60 for ordinal in ("One", "Two", "Three")]
            ),
            "Promise, proof, plan, persona",
        ),
    ],
)
def test_each_rule_fails_its_own_break(book, build, rules, sample, change, name):
    raw = copy.deepcopy(sample)
    change(raw)
    assert _checks(book, build, rules, raw)[name].status == FAIL


def test_the_evidence_line_follows_the_last_timer_closely(build, sample):
    """Video puzzles 1, 5 and 10 light the other words one by one. The rest light them at once."""
    spec, plan = build(sample)
    rounds, at = [], 0.0
    for segment in plan.segments:
        if segment.kind == "case_round" and segment.start_frame == 0:
            rounds.append((at, segment.round_plan))
        at += segment.frames / plan.fps
    assert len(rounds) == len(spec.rounds)
    for number, ((start, round_plan), choice) in enumerate(
        zip(rounds, spec.rounds, strict=True), start=1
    ):
        timer_end = start + round_plan.found_times_s[len(round_plan.spotlights) - 1]
        said = next(
            cue
            for cue in plan.cues
            if str(cue.text) == str(choice.evidence[0]) and cue.start_s > timer_end
        )
        # A bridge line between the words and the clue adds its own length.
        assert said.start_s - timer_end <= 15.0, number
        assert said.start_s >= start + round_plan.clue_start_s + round_plan.clue_build_s, number
        assert (round_plan.reveal_per_word_s > 0) == (number in (1, 5, 10)), number
    for choice, following in zip(spec.rounds, spec.rounds[1:], strict=False):
        said = max(
            (cue for cue in plan.cues if str(cue.text) == str(choice.evidence[-1])),
            key=lambda cue: cue.start_s,
        )
        after = next(cue for cue in plan.cues if cue.start_s >= said.end_s)
        if str(after.text) == str(following.lines["intro"]):  # no game or act break between
            assert after.start_s - said.end_s <= 5.0, choice.puzzle
    ticks = [event.start_s for event in plan.sounds if event.sound == TICK]
    assert len(ticks) == len(set(ticks))


@pytest.mark.parametrize(
    "suspect, after_puzzle, status",
    [
        ("Supply Clerk", 2, PASS),  # cleared last, at puzzle 8
        ("Young Apprentice", 2, WARN),  # another suspect stays open longer
        ("Young Apprentice", 4, FAIL),  # cleared by puzzle 4, at the act break
        ("Weather Watcher", 9, PASS),  # a right hunch has nothing to survive
    ],
)
def test_the_hunch_must_outlive_the_act_break(
    book, build, rules, sample, suspect, after_puzzle, status
):
    raw = copy.deepcopy(sample)
    raw["hunch"] = {"suspect": suspect, "after_puzzle": after_puzzle}
    assert _checks(book, build, rules, raw)["Hunch survives"].status == status


def test_a_render_passes_the_fair_play_board_check(book, build):
    spec, plan = build(json.loads((FIXTURES / "case-004-acts.json").read_text(encoding="utf-8")))
    rules = load_release_settings(ROOT / "config" / "release.toml").qa
    checks = fair_play_checks(book.story.mysteries[0], round_list(plan), rules)
    assert [check for check in checks if check.status == FAIL] == []


def test_the_reveal_keeps_every_clue_on_the_board(book, build, sample):
    _spec, plan = build(sample)
    count = len(book.story.mysteries[0].clues)
    boards = [segment.round_plan for segment in plan.segments if segment.kind == "case_screen"]
    steps = [screen for screen in boards if screen.kind == "board" and screen.lit_clues]
    assert len(steps) == len(sample["acts"]["reveal"])
    assert all(len(screen.clues) == count for screen in steps)


def test_an_acts_video_is_released_against_its_own_length_band():
    rules = load_release_settings(ROOT / "config" / "release.toml").qa
    screens = load_case_episode(PROFILE)
    band = with_runtime_band(rules, screens.acts_length_min_s, screens.acts_length_max_s)
    seventeen_minutes = 17 * 60
    assert runtime_check(seventeen_minutes, rules).status == FAIL
    assert runtime_check(seventeen_minutes, band).status == PASS


def test_an_episode_must_differ_from_the_one_before(book, build, rules, sample):
    checks = _checks(book, build, rules, sample, earlier=[("book/case-001", sample)])
    for name in ("Shape card differs", "Slot phrasings", "Repeated sentences"):
        assert checks[name].status == FAIL, name


@pytest.mark.parametrize(
    "change, expected",
    [
        (lambda raw: raw["rounds"][0].pop("evidence"), "has a beat"),
        (lambda raw: raw["rounds"][0].__setitem__("grid_id", "p1-v12-easy"), "grid"),
        (_set_line("intro", "Hello."), "does not say this line"),
        (lambda raw: raw["acts"]["reveal"].pop(), "needs 4 lines"),
        (lambda raw: raw.pop("retold"), "retells the solution"),
        (lambda raw: raw.pop("structure"), "need structure"),
        (lambda raw: raw["acts"].__setitem__("extra", "x"), "extra"),
    ],
)
def test_bad_acts_spec_is_refused(book, sample, change, expected):
    raw = copy.deepcopy(sample)
    change(raw)
    with pytest.raises(PackError, match=expected):
        parse_case_spec(json.dumps(raw), book)


def test_a_draft_is_a_valid_spec_with_placeholders(book, settings):
    timings, screens = load_case_profile(PROFILE), load_case_episode(PROFILE)
    themed = draft_case_episode(
        book,
        1,
        timings,
        screens,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="ghost_dog",
        themed=True,
    )
    text = acts_draft(themed.text, book.story.mysteries[0])
    spec = parse_case_spec(text, book, allow_placeholders=True)
    assert spec.acts is not None and "TODO:" in text
    assert spec.hunch.suspect == "Supply Clerk"


def test_script_command_writes_the_script_and_approve_blocks_a_fail(
    tmp_path, sample, capsys, monkeypatch
):
    # The fixture pack names art files that do not exist. A script needs none of them.
    monkeypatch.setattr("kdp_longform.main._art", lambda *args: ArtBuild(None, ()))
    shutil.copytree(ROOT / "config", tmp_path / "config")
    slug = sample["book_slug"]
    folder = tmp_path / "input" / "books" / slug
    folder.mkdir(parents=True)
    shutil.copy(PACK, folder / "video_pack.json")
    spec = tmp_path / "input" / "episodes" / slug / "case-004-acts.json"
    spec.parent.mkdir(parents=True)
    spec.write_text(json.dumps(sample), encoding="utf-8")

    assert main(["--root", str(tmp_path), "script", str(spec)]) == 0
    out = tmp_path / "output" / slug / "case-004-acts" / "script"
    assert {path.name for path in out.iterdir()} == {"shape-card.md", "script.txt", "lint.md"}

    broken = copy.deepcopy(sample)
    _set_line("hint_1", "Welcome back, try the quiet places.")(broken)
    spec.write_text(json.dumps(broken), encoding="utf-8")
    assert main(["--root", str(tmp_path), "approve", str(spec)]) == 1
    assert "Banned phrases" in capsys.readouterr().err
    assert not spec.with_name("case-004-acts.approval.json").exists()
