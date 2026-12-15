import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import attribution_badge
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_contract.story import FACT_SLOTS, ClueFact
from pack_fixtures import PACKS

from kdp_longform.application.case_drafter import draft_case_episode, pick_grid_id
from kdp_longform.application.case_planner import plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.spec_header import read_spec_header
from kdp_longform.domain.case_board import BoardClue, board_clues
from kdp_longform.domain.case_screen import screen_state_at
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_screen_layout, safe_zone_violations
from kdp_longform.infrastructure.config import ConfigError, load_case_episode, load_case_profile
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.screen_composer import ScreenComposer
from kdp_longform.main import main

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


@pytest.fixture(scope="module")
def screens():
    # These tests cover the free solve, which a spec without spotlights keeps.
    return replace(
        load_case_episode(PROFILE),
        spotlights_per_puzzle=0,
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )


def _draft(case_book, timings, screens, settings, mystery=1):
    return draft_case_episode(
        case_book,
        mystery,
        timings,
        screens,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="cozy_mystery",
    )


@pytest.fixture(scope="module")
def document(case_book, timings, screens, settings):
    """A filled spec for mystery 1, as a dict."""
    data = json.loads(_draft(case_book, timings, screens, settings).text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}  # every narration line is optional: this spec is silent
    return data


@pytest.fixture(scope="module")
def episode(case_book, timings, screens, settings, document):
    spec = parse_case_spec(json.dumps(document), case_book)
    return plan_case_episode(spec, case_book, timings, screens, settings)


def _plans(episode):
    """The round and screen plans in video order, without the cut into parts."""
    return [segment.round_plan for segment in episode.segments if segment.start_frame == 0]


def test_draft_picks_grids_in_config_order(case_book, timings, screens, settings):
    first = _draft(case_book, timings, screens, settings, mystery=2)
    assert first.text == _draft(case_book, timings, screens, settings, mystery=2).text
    assert [(r.puzzle, r.grid_id) for r in first.spec.rounds] == [
        (4, "p4-v12-easy"),
        (5, "p5-v15-hard"),
        (6, "p6-v13-medium"),
    ]
    # Title, hook and outro, 7 episode narration lines, and 3 narration lines in each of 3 rounds.
    assert first.placeholder_count == 3 + 9 + 3 * 3
    with pytest.raises(PackError, match="placeholder"):
        parse_case_spec(first.text, case_book)
    ten = replace(screens, grid_by_puzzle=(17, 15, 13))
    grids = [r.grid_id for r in _draft(case_book, timings, ten, settings).spec.rounds]
    assert grids == ["p1-v17-hard", "p2-v15-hard", "p3-v13-medium"]


def test_a_skipped_grid_falls_back_to_the_nearest_smaller_size(case_book):
    puzzle = case_book.puzzles[0]
    without_15 = replace(puzzle, grids=tuple(g for g in puzzle.grids if g.grid_id != "p1-v15-hard"))
    assert pick_grid_id(without_15, 15) == "p1-v13-medium"
    assert pick_grid_id(without_15, 30) == "p1-v17-hard"


def test_without_a_smaller_grid_the_nearest_larger_one_is_used(case_book):
    puzzle = case_book.puzzles[0]
    large_only = replace(
        puzzle, grids=tuple(g for g in puzzle.grids if g.size >= 15 or g.source == "print")
    )
    assert pick_grid_id(large_only, 12) == "p1-v15-hard"
    print_only = replace(puzzle, grids=tuple(g for g in puzzle.grids if g.source == "print"))
    with pytest.raises(PlanError, match="no video grid"):
        pick_grid_id(print_only, 12)  # the print grid never counts


def _set(path, value):
    def change(data):
        *parents, last = path
        for key in parents:
            data = data[key]
        data[last] = value

    return change


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (_set(["format_version"], 2), "format_version"),
        (_set(["mode"], "quiz_challenge"), "mode"),
        (_set(["book_slug"], "other"), "the spec is for"),
        (_set(["episode_id"], "../x"), "episode_id"),
        (_set(["profile"], "../video"), "profile"),
        (_set(["style_id"], "../../secrets"), "style_id"),
        (_set(["audience"], "adults"), "audience"),
        (_set(["seed"], -1), "seed"),
        (_set(["mystery"], 3), "no mystery 3"),
        (_set(["mystery"], 2), "must be the puzzles"),
        (_set(["extra"], 1), "unknown key"),
        (_set(["lines", "chat"], "Hi."), "unknown key"),
        (_set(["lines"], {}), "outro"),
        (_set(["rounds", 0, "lines"], {"chat": "Hi."}), "unknown key"),
        (_set(["rounds", 0, "words"], []), "unknown key"),
        (_set(["rounds", 0, "puzzle"], 4), "must be the puzzles"),
        (_set(["rounds", 0, "grid_id"], "p2-v12-easy"), "no grid"),
        (lambda data: data["rounds"].reverse(), "must be the puzzles"),
        (lambda data: data["rounds"].pop(), "must be the puzzles"),
        (lambda data: data["rounds"].append(data["rounds"][0]), "must be the puzzles"),
        (_set(["hook"], "x" * 201), "at most 200"),
        (_set(["hook"], ""), "empty"),
        (_set(["lines", "outro"], "dummy hook.  not for upload."), "used twice"),
        (_set(["title"], "TODO: video title"), "placeholder"),
        (_set(["lines", "outro"], "TODO: outro"), "placeholder"),
    ],
)
def test_bad_case_spec_is_refused(case_book, document, change, expected):
    data = json.loads(json.dumps(document))
    change(data)
    with pytest.raises(PackError, match=expected):
        parse_case_spec(json.dumps(data), case_book)


def test_spec_of_a_mystery_without_narrative_is_refused(case_book, document):
    story = case_book.story
    silent = replace(story.mysteries[0], opening=None, beats=None, reveal=None)
    book = replace(case_book, story=replace(story, mysteries=(silent, story.mysteries[1])))
    with pytest.raises(PackError, match="no narrative text"):
        parse_case_spec(json.dumps(document), book)


@pytest.mark.parametrize("kind", FACT_SLOTS)
def test_only_the_three_not_facts_cross_out_a_name(kind):
    fact = ClueFact(kind, ("Baker", "Loft")[: len(FACT_SLOTS[kind])])
    slot = {"not_culprit": "suspect", "not_weapon": "item", "not_scene": "place"}.get(kind)
    expected = None if slot is None else (slot, "Baker")
    (clue,) = board_clues([fact], ["A clue."])
    assert clue.crossed == expected  # a not_carried fact adds a card note, never a cross-out


def test_the_video_runs_in_the_planned_order_with_the_pack_text(case_book, episode, screens):
    plans = _plans(episode)
    kinds = [getattr(plan, "kind", "puzzle") for plan in plans]
    assert kinds == (["opening", "board"] + ["puzzle", "board"] * 3 + ["board", "hint", "hint"]) + [
        "solution",
        "outro",
    ]
    mystery = case_book.story.mysteries[0]
    opening, first_board = plans[0], plans[1]
    assert opening.text == mystery.opening
    assert first_board.clues == () and first_board.appearing == 9
    updates = [plans[3], plans[5], plans[7]]
    assert [(len(p.clues), p.first_new_clue, p.appearing) for p in updates] == [
        (1, 0, 1),
        (2, 1, 1),
        (3, 2, 1),
    ]
    assert all(p.highlight_new for p in updates)
    case_board = plans[8]
    assert not case_board.highlight_new
    assert [c.sentence for c in case_board.clues] == [p.case.clue for p in case_book.puzzles[:3]]
    assert [c.crossed for c in case_board.clues] == [
        None,
        ("item", "Ladle"),
        ("suspect", "Baker"),
    ]
    assert [plan.text for plan in plans[9:11]] == list(mystery.hints[:2])
    solution = plans[11]
    assert solution.lead == mystery.hints[2]
    assert solution.text == mystery.reveal
    assert [name for _, name in solution.answer] == ["Captain", "Cellar", "Anchor"]
    assert solution.duration_s == screens.solution_min_s
    assert plans[12].lead == "Dummy outro line."
    assert plans[12].culprit == mystery.solution.culprit
    assert not any(getattr(plan, "culprit", "") for plan in plans[:12])


def test_nothing_gives_the_answer_away_and_no_other_story_enters(case_book, episode):
    plans = _plans(episode)
    mystery, other = case_book.story.mysteries
    before = repr(plans[:11])
    for secret in (mystery.reveal, mystery.hints[2]):
        assert secret not in before
    everything = repr(plans)
    for text in ("NEVER SHOWN", other.port, other.opening, other.reveal, *other.hints):
        assert text not in everything


def test_chapters_mark_the_puzzles_hints_and_solution(episode, screens, settings):
    assert [c.title for c in episode.chapters] == [
        "Opening",
        "Puzzle 1",
        "Puzzle 2",
        "Puzzle 3",
        "Case board",
        "Hint 1",
        "Hint 2",
        "Solution",
    ]
    starts = {c.title: round(c.start_s * episode.fps) for c in episode.chapters}
    first_frames = {}
    frame = 0
    for segment in episode.segments:
        first_frames[frame] = segment
        frame += segment.frames
    assert first_frames[starts["Puzzle 2"]].kind == "case_round"
    assert first_frames[starts["Hint 2"]].round_plan.title == "Hint 2"
    assert first_frames[starts["Solution"]].round_plan.kind == "solution"
    assert starts["Hint 2"] - starts["Hint 1"] == screens.hint_s * episode.fps
    assert frame == episode.total_frames
    limit = settings.render.max_segment_s * episode.fps
    assert all(0 < segment.frames <= limit for segment in episode.segments)


def test_long_texts_stay_longer_on_screen(case_book, document, timings, screens, settings):
    story = case_book.story
    long_text = " ".join(["word"] * 120)  # 40 s at 180 words a minute
    mystery = replace(story.mysteries[0], opening=long_text, reveal=long_text)
    book = replace(case_book, story=replace(story, mysteries=(mystery, story.mysteries[1])))
    spec = parse_case_spec(json.dumps(document), book)
    plans = _plans(plan_case_episode(spec, book, timings, screens, settings))
    assert plans[0].duration_s == pytest.approx((120 + 5) / 3 + 2)  # the hook is read too
    assert plans[11].duration_s == pytest.approx(8 + 40)


def test_new_things_appear_one_after_another_and_all_complete(episode):
    first_board, solution = _plans(episode)[1], _plans(episode)[11]
    for plan in (first_board, solution):
        assert not any(screen_state_at(plan, 0).appeared)
        middle = screen_state_at(plan, plan.build_s / 2).appeared
        assert list(middle) == sorted(middle, reverse=True) and 0 < sum(middle) < len(middle)
        assert set(screen_state_at(plan, plan.build_s + 0.001).appeared) == {1.0}
    case_board = _plans(episode)[8]  # a cross-out draws fast, then holds
    second = case_board.build_s / 3
    assert screen_state_at(case_board, second + case_board.appear_s / 2).appeared[
        1
    ] == pytest.approx(0.5)
    assert screen_state_at(case_board, second + case_board.appear_s).appeared[1] == pytest.approx(
        1.0
    )


def _big_plans(case_book, episode):
    """Screens at the size of the real books: 10 clues, 15 names, long texts (synthetic)."""
    plans = _plans(episode)
    names = tuple(
        tuple(f"{prefix} Wwwwwwww {i}" for i in range(5))
        for prefix in ("Housemaid", "Music", "Ink")
    )
    sentence = "The Stage Manager was not in the Gentleman's Smoking Room."
    clues = tuple(BoardClue(sentence, ("suspect", names[0][i % 5])) for i in range(10))
    long_words = "Somebody carried the heavy lantern across the courtyard. "
    return [
        replace(plans[0], lead="Dummy hook " * 12, text=long_words * 9),
        replace(plans[8], names=names, clues=clues, board_rows=10),
        replace(plans[9], text=long_words * 3),
        replace(plans[11], lead=long_words * 2, text=long_words * 11),
        replace(plans[12], lead="Dummy outro line " * 10),
    ]


def test_screens_at_real_book_size_stay_inside_the_safe_zone(
    case_book, episode, settings, theme, font_folder
):
    layout = build_screen_layout(settings)
    assert safe_zone_violations(layout.boxes(), settings) == []
    safe = settings.safe_zone.area(settings.stage)
    keep_clear = settings.safe_zone.keep_clear(settings.stage)
    fonts = FontRegistry(font_folder)
    badge = attribution_badge(case_book)
    for plan in _big_plans(case_book, episode):
        composer = ScreenComposer(plan, badge, settings, theme, fonts, layout)
        assert composer.frame(plan.duration_s - 0.1).size == (1920, 1080)
        assert "badge" in {drawn.name for drawn in composer.drawn_text}
        for drawn in composer.drawn_text:
            assert drawn.box.inside(safe), (plan.kind, drawn)
            assert drawn.box.inside(drawn.allowed), (plan.kind, drawn)
            assert not any(drawn.box.intersects(zone) for zone in keep_clear), drawn
        # The bar alone keeps the picture moving once everything has appeared (ADR 0008).
        late = plan.duration_s - 1
        assert composer.frame(late).tobytes() != composer.frame(late + 0.5).tobytes()
    long_name = (("W" * 200,), ("Loft",), ("Rope",))
    for plan in (
        replace(_plans(episode)[0], text="word " * 600),
        replace(_plans(episode)[1], names=long_name),
    ):
        with pytest.raises(PlanError, match="does not fit"):
            ScreenComposer(plan, badge, settings, theme, fonts, layout)


def test_grid_sizes_may_rise_and_fall(tmp_path):
    text = PROFILE.read_text(encoding="utf-8")
    path = tmp_path / "case_file.toml"
    mixed = text.replace("grid_by_puzzle = [12, 15, 13,", "grid_by_puzzle = [17, 12, 15,")
    path.write_text(mixed, encoding="utf-8")
    assert load_case_episode(path).grid_by_puzzle[:3] == (17, 12, 15)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("outro_s = 12.0", "", "missing"),
        ("outro_s = 12.0", "outro_s = 0", "above 0"),
        ("grid_by_puzzle = [12, 15, 13,", "grid_by_puzzle = [0, 15, 13,", "whole sizes"),
        ("grid_by_puzzle = [12, 15, 13,", "grid_by_puzzle = [12.5, 15, 13,", "whole sizes"),
        ("update_build_s = 2.0", "update_build_s = 7.0", "update_build_s must fit"),
        ("length_max_s = 1800.0", "length_max_s = 100.0", "length_min_s"),
    ],
)
def test_bad_episode_profile_is_refused(tmp_path, old, new, expected):
    text = PROFILE.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "case_file.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_case_episode(path)


def test_plan_command_writes_a_spec_once_and_generate_wants_approval(tmp_path, capsys):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    book_folder = tmp_path / "input" / "books" / "synthetic-case"
    book_folder.mkdir(parents=True)
    shutil.copy(PACK, book_folder / "video_pack.json")
    command = [
        "--root",
        str(tmp_path),
        "plan",
        "--book",
        "synthetic-case",
        "--mystery",
        "1",
        "--no-art",
    ]
    assert main(command) == 0
    spec = tmp_path / "input" / "episodes" / "synthetic-case" / "case-001.json"
    written = spec.read_bytes()
    assert b"TODO:" in written
    assert "outside 9 to 30 min" in capsys.readouterr().err
    assert main([*command, "--episode", "case-001"]) == 1  # never overwrites
    assert spec.read_bytes() == written
    assert main(command) == 0 and spec.with_name("case-002.json").is_file()
    capsys.readouterr()
    assert main(["--root", str(tmp_path), "generate", str(spec)]) == 1
    assert "approv" in capsys.readouterr().err
    assert main(["--root", str(tmp_path), "generate", str(spec), "--draft"]) == 1
    assert "placeholder" in capsys.readouterr().err
    spec.write_text("[]", encoding="utf-8")
    assert main(["--root", str(tmp_path), "generate", str(spec), "--draft"]) == 1
    assert "expected an object" in capsys.readouterr().err
    assert main(["--root", str(tmp_path), "plan", "--book", "synthetic-case"]) == 1
    assert "--seed" in capsys.readouterr().err


def test_a_number_too_long_to_read_is_a_clean_error():
    with pytest.raises(PackError, match="too long"):
        read_spec_header(b'{"seed": ' + b"9" * 5000 + b"}")


def _draft_with(case_book, timings, screens, settings, **flags):
    return draft_case_episode(
        case_book, 1, timings, screens, settings, episode_id="case-001", seed=0,
        audience="general", style_id="cozy_mystery", **flags,
    )  # fmt: skip


def test_the_length_band_counts_the_book_mention_and_the_end_screen(
    case_book, timings, screens, settings
):
    plain = _draft_with(case_book, timings, screens, settings)
    promoted = _draft_with(case_book, timings, screens, settings, promote=True)
    extra = settings.art.mention_s + settings.art.end_screen_s
    assert promoted.plan.duration_s == pytest.approx(plain.plan.duration_s + extra, abs=0.2)
    assert promoted.text == plain.text  # the spec has no new field: only the plan is longer


@pytest.mark.parametrize(
    ("promote", "edge", "expected"),
    [
        (False, 0.0, True),  # a plan that ends exactly on the upper edge is inside
        (False, -0.04, False),  # a frame (1/30 s) over the upper edge is outside
        (True, 0.0, True),
        (True, -0.04, False),
    ],
)
def test_the_length_band_edges_are_inclusive(
    case_book, timings, screens, settings, promote, edge, expected
):
    seconds = _draft_with(case_book, timings, screens, settings, promote=promote).plan.duration_s
    top = replace(screens, length_min_s=1.0, length_max_s=seconds + edge)
    assert _draft_with(case_book, timings, top, settings, promote=promote).within_length is expected
    bottom = replace(screens, length_min_s=seconds - edge, length_max_s=seconds + 9999)
    inside = _draft_with(case_book, timings, bottom, settings, promote=promote).within_length
    assert inside is expected


def test_a_plan_that_fits_without_the_mention_can_miss_the_band_with_it(
    case_book, timings, screens, settings
):
    plain = _draft_with(case_book, timings, screens, settings).plan.duration_s
    tight = replace(screens, length_min_s=1.0, length_max_s=plain + 1.0)
    assert _draft_with(case_book, timings, tight, settings).within_length
    assert not _draft_with(case_book, timings, tight, settings, promote=True).within_length


def test_a_printed_grid_is_accepted_and_its_spotlights_are_checked(case_book, document):
    data = json.loads(json.dumps(document))
    data["rounds"][0]["grid_id"] = "p1-print"
    printed = next(g for g in case_book.puzzles[0].grids if g.grid_id == "p1-print")
    placed = {item.display for item in printed.placements}
    for spotlight in data["rounds"][0].get("spotlights", []):
        assert spotlight["word"] in placed  # the fixture's printed grid places the same words
    spec = parse_case_spec(json.dumps(data), case_book)
    assert spec.rounds[0].grid_id == "p1-print"
