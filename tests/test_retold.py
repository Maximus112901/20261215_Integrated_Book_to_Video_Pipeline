"""First-person retelling of pack text (ADR 0014): the parser check, the plan and the review."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.case_spec import parse_case_spec, retold_sources
from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.application.retold_review import review_text
from kdp_longform.domain.errors import PackError
from kdp_longform.infrastructure.config import (
    load_audio_settings,
    load_case_episode,
    load_case_profile,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = ROOT / "tests" / "fixtures" / "video_pack" / "story_v2.video_pack.json"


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
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )


@pytest.fixture(scope="module")
def sources(case_book):
    mystery, puzzles = find_mystery(case_book, 1)
    return retold_sources(mystery, puzzles)


@pytest.fixture
def document(case_book, timings, screens, settings):
    """A silent spec for mystery 1 with a retelling of every pack text. A retelling here is the
    pack text with a first-person lead, so it keeps every name."""
    text = draft_case_episode(
        case_book,
        1,
        timings,
        screens,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="cozy_mystery",
    ).text
    data = json.loads(text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
    return data


def _with_retold(document, retold):
    return json.dumps({**document, "retold": retold})


def test_the_sources_are_the_pack_text_the_narrator_reads(case_book, sources):
    mystery, puzzles = find_mystery(case_book, 1)
    assert sources["opening"] == mystery.opening
    assert sources["beat_1"] == mystery.beats[0]
    assert sources["answer"] == mystery.hints[-1]
    assert sources["reveal"] == mystery.reveal
    assert [key for key in sources if key.startswith("beat_")] == [
        f"beat_{i}" for i in range(1, len(puzzles) + 1)
    ]


def test_a_retelling_that_keeps_every_name_is_accepted(case_book, document, sources):
    retold = {key: f"I note this: {text}" for key, text in sources.items()}
    spec = parse_case_spec(_with_retold(document, retold), case_book)
    assert spec.retold == retold


def test_a_spec_without_a_retelling_has_none(case_book, document):
    assert parse_case_spec(json.dumps(document), case_book).retold == {}


def test_a_retelling_that_drops_a_name_is_refused(case_book, document, sources):
    # The answer hint of the fixture names the Captain, the Cellar and the Anchor.
    assert sources["answer"] == "The Captain, in the Cellar, with the Anchor."
    retold = {"answer": "I know who it was, and where, and with what."}
    with pytest.raises(PackError, match=r"retold\.answer.*drops Captain, Cellar, Anchor"):
        parse_case_spec(_with_retold(document, retold), case_book)
    kept = {"answer": "I say it was the Captain, in the Cellar, with the Anchor."}
    assert parse_case_spec(_with_retold(document, kept), case_book).retold == kept


def test_an_unknown_retold_key_is_refused(case_book, document):
    with pytest.raises(PackError, match="beat_99"):
        parse_case_spec(_with_retold(document, {"beat_99": "I saw it."}), case_book)


def test_a_placeholder_retelling_is_refused(case_book, document, sources):
    retold = {"opening": "TODO: retell the opening"}
    with pytest.raises(PackError, match="placeholder"):
        parse_case_spec(_with_retold(document, retold), case_book)


def test_a_retelling_longer_than_the_limit_is_refused(case_book, document):
    with pytest.raises(PackError, match="at most 600"):
        parse_case_spec(_with_retold(document, {"opening": "I " * 400}), case_book)


def test_the_narrator_says_the_retelling_and_the_screen_keeps_the_pack_text(
    case_book, document, sources, timings, screens, settings
):
    retold = {key: f"I note this: {text}" for key, text in sources.items()}
    spec = parse_case_spec(_with_retold(document, retold), case_book)
    narration = load_audio_settings(ROOT / "config" / "audio.toml").narration
    plan = plan_case_episode(
        spec, case_book, timings, screens, settings, Voiceover(narration, lambda text: 1.0)
    )
    said = {cue.text for cue in plan.cues}
    assert set(retold.values()) <= said
    assert not set(sources.values()) & said
    # The text on screen is the pack's. A retelling reaches no screen plan.
    shown = " ".join(
        f"{segment.round_plan.text} {segment.round_plan.lead}"
        for segment in plan.segments
        if getattr(segment.round_plan, "text", None) is not None
    )
    assert sources["opening"] in shown
    assert not any(line in shown for line in retold.values())


def test_the_review_puts_each_retelling_beside_its_pack_text(case_book, document, sources):
    retold = {key: f"I note this: {text}" for key, text in sources.items() if key != "hint_1"}
    spec = parse_case_spec(_with_retold(document, retold), case_book)
    mystery, puzzles = find_mystery(case_book, 1)
    text = review_text(spec, mystery, puzzles)
    for key, source in sources.items():
        assert f"## {key}" in text
        assert f"- Pack: {source}" in text or key == "hint_1"
    assert f"- Retold: I note this: {sources['opening']}" in text
    assert "Not retold. The narrator reads the pack text" in text
