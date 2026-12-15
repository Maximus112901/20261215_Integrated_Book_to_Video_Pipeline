import dataclasses
import json
import shutil
from pathlib import Path

import pytest
from pack_contract.errors import PackError
from pack_fixtures import PACKS

from kdp_longform.application.episode_spec import parse_episode_spec
from kdp_longform.application.quiz_drafter import draft_episode
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.round_plan import LEVELS
from kdp_longform.infrastructure.config import ConfigError, load_profile
from kdp_longform.main import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def profile():
    return load_profile(ROOT / "config" / "profiles" / "scanning_standard.toml")


def _draft(book, profile, settings, **overrides):
    options = {"episode_id": "quiz-001", "seed": 7, "audience": "general", "style_id": "cozy"}
    return draft_episode(book, profile, settings, **{**options, **overrides})


def test_draft_is_in_the_band_and_rises_through_the_acts(book, profile, settings):
    draft = _draft(book, profile, settings)
    assert profile.min_s <= draft.plan.duration_s <= profile.max_s
    assert [act.level for act in draft.spec.acts] == list(LEVELS)
    assert draft.placeholder_count == 8  # title, hook, 4 bumpers, 2 prompts


def test_same_seed_gives_the_same_draft_and_another_seed_differs(book, profile, settings):
    assert _draft(book, profile, settings).text == _draft(book, profile, settings).text
    assert _draft(book, profile, settings, seed=8).text != _draft(book, profile, settings).text


def test_every_target_is_a_book_word_and_no_grid_repeats(book, profile, settings):
    spec = _draft(book, profile, settings).spec  # the parser has already checked each word
    grids = [round_.grid_id for act in spec.acts for round_ in act.rounds]
    assert len(grids) == len(set(grids))
    for act in spec.acts:
        for round_ in act.rounds:
            assert len(round_.targets) == profile.targets[act.level]


def test_made_for_kids_draft_has_no_comment_prompt(book, profile, settings):
    spec = _draft(book, profile, settings, audience="made_for_kids").spec
    assert all(act.engagement_kind is None for act in spec.acts)


def test_book_with_too_few_grids_fails_clearly(book, profile, settings):
    short = dataclasses.replace(book, puzzles=book.puzzles[:1])
    with pytest.raises(PlanError, match="too few video grids"):
        _draft(short, profile, settings)


def test_book_without_a_grid_size_fails_clearly(book, profile, settings):
    odd = dataclasses.replace(profile, grid_size={**profile.grid_size, "hard": 19})
    with pytest.raises(PlanError, match="no video grid of 19"):
        _draft(book, odd, settings)


def test_draft_over_the_limit_fails(book, profile, settings):
    tight = dataclasses.replace(profile, min_s=100.0, max_s=200.0)
    with pytest.raises(PlanError, match="over"):
        _draft(book, tight, settings)


def test_placeholders_block_the_normal_parse(book, profile, settings):
    text = _draft(book, profile, settings).text
    with pytest.raises(PackError, match="placeholder"):
        parse_episode_spec(text, book)


def test_bad_episode_id_is_rejected_before_any_write(book, profile, settings):
    with pytest.raises(PackError):
        _draft(book, profile, settings, episode_id="../evil")


def test_profile_with_a_missing_level_is_rejected(tmp_path):
    path = tmp_path / "bad.toml"
    path.write_text(
        "[length]\nmin_s = 1\nmax_s = 2\n"
        "[acts]\ngrid_size = {normal = 12}\ntargets = {normal = 4}\n"
    )
    with pytest.raises(ConfigError):
        load_profile(path)


def test_plan_command_writes_a_draft_and_never_overwrites(book, tmp_path, capsys):
    folder = tmp_path / "input" / "books" / book.slug
    folder.mkdir(parents=True)
    pack = PACKS / "quiz_book_v2.video_pack.json"
    (folder / "video_pack.json").write_bytes(pack.read_bytes())
    shutil.copytree(ROOT / "config", tmp_path / "config")
    args = ["--root", str(tmp_path), "plan", "--book", book.slug, "--seed", "7"]
    assert main(args) == 0
    written = tmp_path / "input" / "episodes" / book.slug / "quiz-001.json"
    assert json.loads(written.read_text(encoding="utf-8"))["episode_id"] == "quiz-001"
    assert main([*args, "--episode", "quiz-001"]) == 1  # the file exists
    assert "min" in capsys.readouterr().out
