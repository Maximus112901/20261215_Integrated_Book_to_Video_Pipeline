"""The episode frame (docs/plans/spotlight-case-format.md): suspect cards, the who did it
countdown and the real counts of the book in the outro."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.book import attribution_badge
from kdp_longform.domain.case_screen import screen_state_at
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_screen_layout
from kdp_longform.domain.settings import NarrationSettings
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
PACK = ROOT / "tests" / "fixtures" / "video_pack" / "story_v2.video_pack.json"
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
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )


@pytest.fixture(scope="module")
def video():
    return load_video_settings(ROOT / "config" / "video.toml")


@pytest.fixture(scope="module")
def document(case_book, timings, screens, video):
    draft = draft_case_episode(
        case_book, 1, timings, screens, video, episode_id="case-001", seed=1,
        audience="general", style_id="cozy_mystery",
    )  # fmt: skip
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line.", "who": "Who did it? Think."}
    for choice in data["rounds"]:
        choice["lines"] = {}
    return data


def _plan(document, case_book, timings, screens, video, voice=None):
    spec = parse_case_spec(json.dumps(copy.deepcopy(document)), case_book)
    return spec, plan_case_episode(spec, case_book, timings, screens, video, voice)


def _screens_of(plan, kind):
    return [
        s.round_plan
        for s in plan.segments
        if s.kind == "case_screen" and s.round_plan.kind == kind and s.start_frame == 0
    ]


def test_the_who_did_it_countdown_comes_before_the_solution(
    document, case_book, timings, screens, video
):
    on = replace(screens, who_did_it_s=15.0)
    spec, plan = _plan(document, case_book, timings, on, video)
    titles = [chapter.title for chapter in plan.chapters]
    assert titles[titles.index("Solution") - 1] == "Who did it?"
    who = next(s for s in _screens_of(plan, "hint") if s.title == "Who did it?")
    assert who.duration_s == 15
    # The names on the countdown are the pack's suspects and nothing else.
    mystery = case_book.story.mysteries[0]
    assert who.text == " · ".join(mystery.suspects)
    assert screen_state_at(who, 5).remaining_s == 10
    _, off = _plan(document, case_book, timings, screens, video)
    assert "Who did it?" not in [chapter.title for chapter in off.chapters]
    assert plan.duration_s == pytest.approx(off.duration_s + 15, abs=0.1)


def test_the_host_says_the_who_line_as_the_countdown_starts(
    document, case_book, timings, screens, video
):
    on = replace(screens, who_did_it_s=15.0)
    voice = Voiceover(TIMING, lambda text: 2.0)
    _, plan = _plan(document, case_book, timings, on, video, voice)
    cue = next(item for item in plan.cues if item.text == "Who did it? Think.")
    start = next(c.start_s for c in plan.chapters if c.title == "Who did it?")
    assert cue.start_s == pytest.approx(start + TIMING.lead_s)


def test_the_opening_shows_one_card_for_each_suspect_of_the_pack(
    document, case_book, timings, screens, video, theme, font_folder
):
    _, plan = _plan(document, case_book, timings, screens, video)
    (opening,) = _screens_of(plan, "opening")
    suspects = case_book.story.mysteries[0].suspects
    assert opening.names == (suspects,)
    assert opening.duration_s >= timings.establish_s and opening.build_s == 5.0
    assert opening.duration_s >= 5.0 + 2.0
    state = lambda t: screen_state_at(opening, t).appeared  # noqa: E731
    assert not any(state(0)) and all(value == 1.0 for value in state(opening.build_s + 0.01))
    assert sum(value > 0 for value in state(opening.build_s / 2)) < len(suspects)
    composer = ScreenComposer(
        opening,
        attribution_badge(case_book),
        video,
        theme,
        FontRegistry(font_folder),
        build_screen_layout(video),
    )
    for t in (0.1, opening.build_s / 2, opening.duration_s - 0.1):
        assert composer.frame(t).size == (video.stage.width, video.stage.height)
    shown = [drawn for drawn in composer.drawn_text if drawn.name == "suspect"]
    assert shown
    safe = video.safe_zone.area(video.stage)
    body = build_screen_layout(video).body
    for drawn in composer.drawn_text:
        assert drawn.box.inside(safe), drawn.name
    for index in range(len(suspects)):
        card = composer.suspect_box(index)
        assert card.inside(body) and card.inside(safe)
    long_name = replace(opening, names=((*suspects[:-1], "Archibald Fotheringham-Smythe III"),))
    with pytest.raises(PlanError, match="suspect name does not fit"):
        ScreenComposer(
            replace(long_name, names=((*suspects[:-1], "W" * 80),)),
            attribution_badge(case_book),
            video,
            theme,
            FontRegistry(font_folder),
            build_screen_layout(video),
        )


def test_the_outro_states_the_real_counts_of_the_pack(
    document, case_book, timings, screens, video, theme, font_folder
):
    _, plan = _plan(document, case_book, timings, screens, video)
    (outro,) = _screens_of(plan, "outro")
    puzzles, mysteries = len(case_book.puzzles), len(case_book.story.mysteries)
    assert outro.text == f"{puzzles} puzzles · {mysteries} mysteries"
    composer = ScreenComposer(
        outro,
        attribution_badge(case_book),
        video,
        theme,
        FontRegistry(font_folder),
        build_screen_layout(video),
    )
    composer.frame(1.0)
    assert {"lead", "text"} <= {drawn.name for drawn in composer.drawn_text}
    safe = video.safe_zone.area(video.stage)
    assert all(drawn.box.inside(safe) for drawn in composer.drawn_text)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("who_did_it_s = 15.0", "who_did_it_s = -1", "who_did_it_s"),
        ("who_did_it_s = 15.0", "who_did_it_s = true", "who_did_it_s"),
        ("opening_cards_s = 5.0", "opening_cards_s = 0", "above 0"),
        ("opening_cards_s = 5.0", "", "opening_cards_s"),
    ],
)
def test_a_bad_frame_setting_is_refused(tmp_path, old, new, expected):
    text = PROFILE.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "case_file.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_case_episode(path)


def test_a_zero_countdown_leaves_it_out(tmp_path):
    text = PROFILE.read_text(encoding="utf-8")
    path = tmp_path / "case_file.toml"
    path.write_text(text.replace("who_did_it_s = 15.0", "who_did_it_s = 0"), encoding="utf-8")
    assert load_case_episode(path).who_did_it_s == 0
