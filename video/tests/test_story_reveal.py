"""Run E item 3: the crime scene opening, hints during timers and the step-by-step reveal."""

import json
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.errors import PackError
from pack_contract.mystery_solver import Step
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.config import load_case_episode, load_case_profile

TIMING = NarrationSettings(lead_s=0.5, gap_s=0.3, tail_s=0.5, nudge_at=0.5)
ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = PACKS / "story_v2.video_pack.json"


@pytest.fixture(scope="module")
def timings():
    return load_case_profile(PROFILE)


@pytest.fixture(scope="module")
def screens():
    return replace(
        load_case_episode(PROFILE),
        spotlights_per_puzzle=0,
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )


def _book_with_deductions():
    """The fixture pack, with a herring and two steps added to mystery 1. The planner trusts the
    reader for the solver check, so the deductions here only need the right shape."""
    book = parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )
    first = book.story.mysteries[0]
    deduced = replace(
        first,
        herrings=(0,),
        steps=(
            Step(("not", "suspect", first.suspects[0]), (0,)),
            Step(("is", "suspect", first.solution.culprit), (1, 2)),
        ),
    )
    story = replace(book.story, mysteries=(deduced, *book.story.mysteries[1:]))
    return replace(book, story=story)


@pytest.fixture(scope="module")
def book():
    return _book_with_deductions()


@pytest.fixture(scope="module")
def document(book, timings, screens, settings):
    draft = draft_case_episode(
        book,
        1,
        timings,
        screens,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="cozy_mystery",
    )
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
    return data


def _plan(book, document, timings, screens, settings, voiced=False):
    spec = parse_case_spec(json.dumps(document), book)
    voice = Voiceover(TIMING, lambda text: 1.0) if voiced else None
    return spec, plan_case_episode(spec, book, timings, screens, settings, voice)


def _with(document, **changes):
    data = json.loads(json.dumps(document))
    for key, value in changes.items():
        data[key] = value
    return data


REVEAL = {
    "words": "These words were hiding in plain sight.",
    "cleared": ["This clue clears the first suspect."],
    "steps": ["So the first suspect is out.", "Which leaves one name."],
    "rebuild": "Here is how it happened.",
}


def test_a_spec_without_a_reveal_plans_as_before(book, document, timings, screens, settings):
    _spec, plan = _plan(book, document, timings, screens, settings)
    assert "The reveal" not in [chapter.title for chapter in plan.chapters]


def test_the_reveal_follows_the_pack_order(book, document, timings, screens, settings):
    data = _with(document, reveal=REVEAL)
    spec, plan = _plan(book, data, timings, screens, settings, voiced=True)
    titles = [chapter.title for chapter in plan.chapters]
    assert titles.index("The reveal") == titles.index("Solution") - 1
    spoken = [cue.text for cue in plan.cues]
    order = [spoken.index(line) for line in (REVEAL["words"], *REVEAL["cleared"], *REVEAL["steps"])]
    assert order == sorted(order)
    assert spoken.index(REVEAL["rebuild"]) > order[-1]
    assert spec.reveal is not None


def test_a_reveal_needs_one_line_per_pack_herring_and_step(book, document, timings, screens):
    bad = dict(REVEAL, steps=["only one"])
    with pytest.raises(PackError, match="one per step"):
        parse_case_spec(json.dumps(_with(document, reveal=bad)), book)
    bad = dict(REVEAL, cleared=[])
    with pytest.raises(PackError, match="one per herring"):
        parse_case_spec(json.dumps(_with(document, reveal=bad)), book)


def test_a_reveal_is_refused_when_the_pack_has_no_deductions(document, timings):
    plain = parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )
    with pytest.raises(PackError, match="no steps and no herrings"):
        parse_case_spec(json.dumps(_with(document, reveal=REVEAL)), plain)


def test_an_unknown_reveal_key_is_refused(book, document):
    with pytest.raises(PackError):
        parse_case_spec(json.dumps(_with(document, reveal=dict(REVEAL, extra="x"))), book)


def test_the_crime_scene_opens_the_video(book, document, timings, screens, settings):
    data = json.loads(json.dumps(document))
    data["lines"]["discovery"] = "I tripped over the very first clue."
    data["lines"]["cold_open"] = "Who did it?"
    _spec, plan = _plan(book, data, timings, screens, settings, voiced=True)
    first = plan.segments[0]
    assert first.kind == "case_screen"
    assert first.round_plan.subtitle == "The crime scene"
    spoken = [cue.text for cue in plan.cues]
    assert "I tripped over the very first clue." in spoken
    # The story is told once, not again after the roadmap.
    assert (
        sum(1 for s in plan.segments if s.kind == "case_screen" and s.round_plan.kind == "opening")
        == 1
    )


def test_a_discovery_with_a_pov_cold_open_is_refused(book, document):
    data = json.loads(json.dumps(document))
    data["lines"]["discovery"] = "Oops."
    data["pov_cold_open"] = {"lines": [], "detective_line": "x"}
    with pytest.raises(PackError):
        parse_case_spec(json.dumps(data), book)


def test_a_hint_is_said_during_the_timer_after_the_nudge(
    book, document, timings, screens, settings
):
    data = json.loads(json.dumps(document))
    data["rounds"][0]["lines"] = {"nudge": "Keep going.", "hint": "Look along the edge."}
    _spec, plan = _plan(book, data, timings, screens, settings, voiced=True)
    spoken = [cue.text for cue in plan.cues]
    assert spoken.index("Look along the edge.") == spoken.index("Keep going.") + 1


def test_a_hint_that_runs_past_the_timer_is_refused(book, document, timings, screens, settings):
    data = json.loads(json.dumps(document))
    data["rounds"][0]["lines"] = {"hint": "Look along the edge."}
    spec = parse_case_spec(json.dumps(data), book)
    slow = Voiceover(TIMING, lambda text: 200.0)
    with pytest.raises(PlanError, match="puzzle 1"):
        plan_case_episode(spec, book, timings, screens, settings, slow)


def test_a_clue_name_the_narrator_never_says_is_a_leap(book, document):
    from kdp_longform.application.case_variety import leap_check

    spec = parse_case_spec(json.dumps(document), book)
    check = leap_check(book, spec)
    mystery = book.story.mystery(1)
    unsaid = [name for name in mystery.clues[0].names if name not in (mystery.beats[0] or "")]
    if unsaid:
        assert check.status == "WARN" and "clue 1" in check.detail
    said = dict(document["rounds"][0], lines={"intro": " ".join(mystery.clues[0].names)})
    data = _with(document, rounds=[said, *document["rounds"][1:]])
    again = leap_check(book, parse_case_spec(json.dumps(data), book))
    assert "clue 1 " not in again.detail
