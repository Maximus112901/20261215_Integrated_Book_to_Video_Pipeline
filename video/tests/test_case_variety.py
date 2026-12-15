"""Per-case looks, mini games and the book rules (ADR 0016)."""

import json
import re
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS
from PIL import Image

from kdp_longform.application import packaging as pack
from kdp_longform.application.case_drafter import draft_case_episode, pick_game_types
from kdp_longform.application.case_planner import plan_case_episode, spoken_texts
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.case_theme import (
    CaseTheme,
    case_skin,
    choose_theme,
    contrast,
    contrast_results,
    parse_book_themes,
    parse_palettes,
    parse_theme,
    pick_palette,
    theme_text,
)
from kdp_longform.application.case_variety import (
    book_checks,
    game_check,
    palette_check,
    rotation_check,
)
from kdp_longform.application.mini_games import build_game, changed_crop, scrambled, with_blanks
from kdp_longform.domain.case_look import CaseLook
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.mini_game import GAME_TITLES, MAX_GAME_S
from kdp_longform.domain.pose import motif_puzzles, pose_sequence
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure import case_art, portraits
from kdp_longform.infrastructure.case_files import (
    RigFace,
    ThemeConfig,
    load_case_look,
    load_theme_config,
    write_notes_templates,
    write_theme,
)
from kdp_longform.infrastructure.config import load_case_episode, load_case_profile
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.segment_renderer import frame_source

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = PACKS / "story_v2.video_pack.json"
TIMING = NarrationSettings(lead_s=0.5, gap_s=0.3, tail_s=0.5, nudge_at=0.5)
SLUG = "synthetic-case"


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
    return replace(load_case_episode(PROFILE), game_after_puzzles=(1, 2, 3))


@pytest.fixture(scope="module")
def config():
    return load_theme_config(ROOT)


def _draft(book, timings, screens, settings, *, themed=True, mystery=1):
    return draft_case_episode(
        book,
        mystery,
        timings,
        screens,
        settings,
        episode_id="case-009",
        seed=3,
        audience="general",
        style_id="cozy_mystery",
        themed=themed,
    )


def _filled(text: str) -> str:
    count = iter(range(10_000))
    return re.sub(r'"TODO:[^"]*"', lambda match: f'"Line number {next(count)}."', text)


@pytest.fixture(scope="module")
def spec(case_book, timings, screens, settings):
    draft = _draft(case_book, timings, screens, settings)
    return parse_case_spec(_filled(draft.text), case_book)


def _project(tmp_path: Path) -> tuple[Path, ThemeConfig]:
    """A project root with the real palettes and a theme entry for the synthetic book."""
    folder = tmp_path / "config"
    folder.mkdir()
    palettes = (ROOT / "config" / "palettes.json").read_text(encoding="utf-8")
    (folder / "palettes.json").write_text(palettes, encoding="utf-8")
    themes = json.loads((ROOT / "config" / "book-themes.json").read_text(encoding="utf-8"))
    themes["books"][SLUG] = {
        "family": "historical",
        "case_prefix": "synthetic",
        "max_video_cases": 1,
        "video_mysteries": [1],
    }
    (folder / "book-themes.json").write_text(json.dumps(themes), encoding="utf-8")
    return tmp_path, load_theme_config(tmp_path)


# ----- themes ----------------------------------------------------------------------------------


def test_every_palette_passes_contrast_and_keeps_the_grid_card(config, settings):
    library = config.library
    assert 8 <= len(library.palettes) <= 10
    look = settings.case_look
    cards = set()
    for name in library.palettes:
        skin = case_skin(library, name)
        results = contrast_results(skin, look)
        assert [item for item in results if not item.passes] == [], name
        cards.add((skin.colors["board_paper"], skin.colors["letter"]))
    assert cards == {("#fbf3e4", "#1e1b4d")}
    assert contrast("#000000", "#ffffff") == pytest.approx(21.0)


def test_two_cases_of_a_book_get_different_looks(case_book, config, tmp_path):
    _root, local = _project(tmp_path)
    first, _ = choose_theme(
        case_book, case_book.story.mysteries[0], ["Boats", "Bread", "Roof"], local.themes, "", ""
    )
    second, _ = choose_theme(
        case_book,
        case_book.story.mysteries[1],
        ["Wheel", "Cloth", "Horses"],
        local.themes,
        "",
        first.palette,
    )
    assert first.palette != second.palette
    assert first.puzzle_props != second.puzzle_props
    assert parse_theme(theme_text(first), local.library, local.themes) == first


def test_a_palette_never_repeats_the_previous_video(config):
    family = config.themes.books["historical_murder_mystery_word_search"].family
    first = pick_palette(family, "castle", "")
    assert pick_palette(family, "castle", first) != first


def test_the_theme_does_not_depend_on_the_solution(case_book, config, tmp_path):
    """Nothing the art is drawn from may point at the culprit."""
    _root, local = _project(tmp_path)
    mystery = case_book.story.mysteries[0]
    other = replace(mystery, solution=replace(mystery.solution, culprit="Baker"))
    titles = ["Boats", "Bread", "Roof"]
    assert choose_theme(case_book, mystery, titles, local.themes, "", "") == choose_theme(
        case_book, other, titles, local.themes, "", ""
    )
    assert motif_puzzles(10, 4) == motif_puzzles(10, 4)


@pytest.mark.parametrize(
    "change",
    [
        {"surprise": 1},
        {"palette": "no_such_palette"},
        {"motif": "../../secret"},
        {"book_slug": "../up"},
        {"format_version": 2},
    ],
)
def test_a_bad_theme_file_is_refused(config, change):
    theme = CaseTheme("book", 1, "manor", "sepia_ink", "wood", "", ("desk",), (("desk",),), {})
    document = {**json.loads(theme_text(theme)), **change}
    with pytest.raises(PackError):
        parse_theme(json.dumps(document), config.library, config.themes)


def test_palettes_with_an_unknown_key_are_refused():
    document = json.loads((ROOT / "config" / "palettes.json").read_text(encoding="utf-8"))
    document["extra"] = 1
    with pytest.raises(PackError):
        parse_palettes(json.dumps(document))
    themes = json.loads((ROOT / "config" / "book-themes.json").read_text(encoding="utf-8"))
    themes["extra"] = 1
    library = parse_palettes((ROOT / "config" / "palettes.json").read_text(encoding="utf-8"))
    with pytest.raises(PackError):
        parse_book_themes(json.dumps(themes), library)


def test_the_previous_videos_palette_stops_the_render(case_book, tmp_path):
    root, local = _project(tmp_path)
    folder, theme, _guesses = write_theme(root, local, case_book, 1)
    assert (folder / "missing-inputs.md").is_file()
    with pytest.raises(PlanError):
        write_theme(root, local, case_book, 1)  # it never overwrites without --force
    row = dict.fromkeys(pack.RELEASE_LOG_COLUMNS, "")
    row.update(slug="another", episode="case-001", palette=theme.palette)
    (root / "output").mkdir()
    (root / "output" / "release-log.csv").write_text(
        pack.log_text([], row, pack.RELEASE_LOG_COLUMNS, keep=()), encoding="utf-8"
    )
    with pytest.raises(PlanError, match="previous video"):
        load_case_look(
            root,
            local,
            case_book,
            1,
            episode="case-009",
            seed=1,
            stage_size=(1920, 1080),
            rig=None,
            face=RigFace({}, (0, 0, 1, 1), "#000000"),
            date="2026-01-01",
        )


def test_notes_templates_are_written_once(case_book, tmp_path):
    root, local = _project(tmp_path)
    written = write_notes_templates(root, local, case_book)
    assert len(written) == 2
    written[0].write_text("my notes", encoding="utf-8")
    assert write_notes_templates(root, local, case_book) == []
    assert written[0].read_text(encoding="utf-8") == "my notes"


# ----- poses and games -------------------------------------------------------------------------


@pytest.mark.parametrize("seed", range(20))
def test_no_two_scenes_in_a_row_have_one_pose(seed):
    poses = pose_sequence(["neutral"] * 10, seed)
    for first, second in zip(poses, poses[1:], strict=False):
        assert first.label != second.label
        assert first.side != second.side


def test_the_clue_games_read_only_a_clue_already_seen(case_book):
    mystery = case_book.story.mysteries[0]
    puzzles = list(case_book.puzzles[:3])
    grid = puzzles[2].grids[0]
    game = build_game("lineup", mystery, puzzles, 2, grid, seed=1, clue_puzzle=3)
    assert "Baker" not in game.sentence and "_____" in game.sentence
    assert game.cards[game.answer_index] == game.answer == "Baker"
    room = build_game("which_room", mystery, puzzles, 2, grid, seed=1, clue_puzzle=1)
    assert room.answer == "Cellar" and "Cellar" not in room.sentence
    with pytest.raises(PackError):  # puzzle 3 is not solved yet
        build_game("lineup", mystery, puzzles, 1, grid, seed=1, clue_puzzle=3)
    with pytest.raises(PackError):  # that clue clears nobody
        build_game("lineup", mystery, puzzles, 2, grid, seed=1, clue_puzzle=2)


def test_the_word_games_use_a_word_of_the_grid(case_book):
    mystery = case_book.story.mysteries[0]
    puzzles = list(case_book.puzzles[:3])
    grid = puzzles[0].grids[0]
    word = grid.placements[0].display
    with pytest.raises(PackError):
        build_game("scrambled", mystery, puzzles, 0, grid, seed=1, word="ZEBRA")
    mixed = build_game("scrambled", mystery, puzzles, 0, grid, seed=1, word=word)
    letters = [letter for letter in word.upper() if letter.isalpha()]
    assert sorted(mixed.letters) == sorted(letters) and mixed.answer == word
    assert scrambled("ANCHOR", "k") != "ANCHOR"
    assert with_blanks("HARBOR", "k").count("_") == 3
    assert with_blanks("MIST", "k").count("_") == 2
    assert with_blanks("MIST", "k")[0] == "M"


def test_spot_the_difference_changes_three_letters_of_a_pack_crop(case_book):
    grid = case_book.puzzles[0].grids[0]
    rows, changed, cells = changed_crop(grid, "k")
    different = [
        (row, col)
        for row in range(len(rows))
        for col in range(len(rows[row]))
        if rows[row][col] != changed[row][col]
    ]
    assert different == list(cells) and len(cells) == 3
    pack_rows = [row.upper() for row in grid.rows]
    assert all(any(piece in row for row in pack_rows) for piece in rows)


@pytest.mark.parametrize("seed", ["a", "b", "c", "d"])
def test_the_changed_letters_spell_the_word_in_reading_order(case_book, seed):
    grid = case_book.puzzles[0].grids[0]
    rows, changed, cells = changed_crop(grid, seed, "MIST")
    different = [
        (row, col)
        for row in range(len(rows))
        for col in range(len(rows[row]))
        if rows[row][col] != changed[row][col]
    ]
    assert different == list(cells)  # reading order, and each cell really changed
    assert "".join(changed[row][col] for row, col in cells) == "MIST"


def test_the_spelled_word_is_a_short_placed_word_that_hides_the_answer(case_book):
    mystery = case_book.story.mysteries[0]
    puzzles = [item for item in case_book.puzzles if item.case]
    grid = puzzles[0].grids[0]
    placed = [placement.display for placement in grid.placements]
    short = next(word for word in placed if word.isalpha() and len(word) in (4, 5))
    game = build_game("spot_difference", mystery, puzzles, 0, grid, seed=1, word=short)
    assert game.answer == f"They spell {short}"
    long = next(word for word in placed if len(word) > 5)
    for word, reason in ((long, "4 or 5"), ("ZEBRA", "not a placed word")):
        with pytest.raises(PackError, match=reason):
            build_game("spot_difference", mystery, puzzles, 0, grid, seed=1, word=word)
    revealing = replace(mystery, solution=replace(mystery.solution, item=f"{short} knife"))
    with pytest.raises(PackError, match="part of the answer"):
        build_game("spot_difference", revealing, puzzles, 0, grid, seed=1, word=short)


def test_game_types_follow_the_rules_of_variety(case_book):
    mystery = case_book.story.mysteries[0]
    history = [["odd_one_out", "coordinate", "odd_one_out"]]
    for seed in range(10):
        picked = pick_game_types(mystery, [0, 1, 2], history, seed)
        assert len(set(picked)) == 3
        assert game_check(picked, [{"mini_games": ";".join(history[0])}]).status == "PASS"


@pytest.mark.parametrize(
    ("games", "history", "status"),
    [
        (["lineup", "scrambled", "coordinate"], [], "PASS"),
        (["lineup", "scrambled"], [], "FAIL"),  # too few types
        (["lineup", "scrambled", "coordinate"], ["lineup;scrambled;coordinate"], "FAIL"),
        (["coordinate", "lineup", "scrambled"], ["lineup;scrambled;coordinate"], "FAIL"),
        (["lineup", "scrambled", "which_room"], ["lineup;scrambled;coordinate"], "PASS"),
        # the same order as the video before last
        (["lineup", "scrambled", "which_room"], ["lineup;scrambled;which_room", "a;b"], "FAIL"),
    ],
)
def test_game_variety(games, history, status):
    assert game_check(games, [{"mini_games": item} for item in history]).status == status


def test_palette_and_rotation_checks():
    history = [{"slug": "a", "palette": "sepia_ink"}]
    assert palette_check("sepia_ink", history).status == "FAIL"
    assert palette_check("navy_teal", history).status == "PASS"
    assert rotation_check("a", history).status == "WARN"
    assert rotation_check("b", history).status == "PASS"


# ----- the book rules --------------------------------------------------------------------------


def _statuses(book, spec, book_theme, history, said):
    return {
        check.name: check.status for check in book_checks(book, spec, book_theme, history, said)
    }


def test_the_cap_the_book_only_words_and_the_teaser(case_book, spec, tmp_path):
    _root, local = _project(tmp_path)
    book_theme = local.themes.books[SLUG]
    said = replace(
        spec,
        lines={**spec.lines, "teaser_book": "One case stays in the book.", "teaser_close": "1."},
    )
    assert set(_statuses(case_book, said, book_theme, [], ["Hello."]).values()) == {"PASS"}
    # The other mystery's solution may not be said, and its case may not be filmed.
    leaked = _statuses(case_book, said, book_theme, [], ["Ask the Clerk."])
    assert leaked["Book-only cases"] == "FAIL"
    assert _statuses(case_book, spec, book_theme, [], [])["Book teaser"] == "FAIL"
    history = [{"slug": SLUG, "mystery": "2"}]
    assert _statuses(case_book, said, book_theme, history, [])["Book cap"] == "FAIL"
    other = replace(said, mystery=2)
    assert _statuses(case_book, other, book_theme, [], [])["Book cap"] == "FAIL"


def test_an_old_release_log_still_reads():
    # A log from before ADR 0016 also predates the cold open columns of ADR 0022.
    newer = (*pack.LOOK_COLUMNS, *pack.COLD_OPEN_COLUMNS)
    older = [name for name in pack.RELEASE_LOG_COLUMNS if name not in newer]
    text = ",".join(older) + "\n" + ",".join("x" for _ in older) + "\n"
    rows = pack.parse_release_log(text)
    assert rows[0]["palette"] == "" and rows[0]["notes"] == "x"
    assert rows[0]["retention_30s"] == ""
    with pytest.raises(PackError):
        pack.parse_release_log("date,something\n1,2\n")


def test_a_release_log_from_before_the_cold_open_still_reads():
    older = [name for name in pack.RELEASE_LOG_COLUMNS if name not in pack.COLD_OPEN_COLUMNS]
    text = ",".join(older) + "\n" + ",".join("x" for _ in older) + "\n"
    rows = pack.parse_release_log(text)
    assert rows[0]["palette"] == "x" and rows[0]["views_7d"] == "x"
    assert rows[0]["cold_open_type"] == rows[0]["cold_open_kind"] == ""
    assert rows[0]["retention_30s"] == ""
    # Only the look columns missing, with the cold open ones present, is no header we wrote.
    odd = [name for name in pack.RELEASE_LOG_COLUMNS if name not in pack.LOOK_COLUMNS]
    with pytest.raises(PackError):
        pack.parse_release_log(",".join(odd) + "\n" + ",".join("x" for _ in odd) + "\n")


def test_a_release_log_from_the_silhouette_cold_open_still_reads():
    # ADR 0022 logs named the outline's detail; the header word reads as the POV kind (ADR 0023).
    columns = [
        "silhouette_detail" if name == "cold_open_kind" else name
        for name in pack.RELEASE_LOG_COLUMNS
    ]
    values = ["prop" if name == "silhouette_detail" else "x" for name in columns]
    rows = pack.parse_release_log(",".join(columns) + "\n" + ",".join(values) + "\n")
    assert rows[0]["cold_open_kind"] == "prop" and rows[0]["palette"] == "x"


def test_a_video_is_compared_only_with_the_videos_before_it():
    rows = [{"slug": "a", "episode": str(number), "notes": ""} for number in (1, 2, 3)]
    assert pack.earlier_rows(rows, "a", "2") == rows[:1]
    assert pack.earlier_rows(rows, "a", "9") == rows
    again = pack.log_text(rows, dict(rows[1]), ("slug", "episode", "notes"), keep=())
    assert again.splitlines()[1:] == ["a,1,", "a,2,", "a,3,"]


# ----- the plan and the pictures ---------------------------------------------------------------


def test_a_themed_draft_has_printed_grids_games_a_hunch_and_teasers(case_book, spec):
    assert all(choice.grid_id.endswith("-print") for choice in spec.rounds)
    assert len({item.type for item in spec.breaks}) == 3
    assert spec.hunch is not None
    assert {"teaser_book", "teaser_close"} <= set(spec.lines)


def test_a_case_with_no_theme_plans_as_before(case_book, timings, screens, settings):
    draft = _draft(case_book, timings, screens, settings, themed=False)
    plan = plan_case_episode(draft.spec, case_book, timings, screens, settings)
    kinds = {segment.round_plan.kind for segment in plan.segments if segment.kind == "case_screen"}
    assert not kinds & {"clue", "game"}
    assert all(segment.backdrop >= 0 for segment in plan.segments)
    assert "hunch" not in draft.text and "teaser" not in draft.text


def test_the_themed_plan_adds_at_most_a_minute_and_short_games(
    case_book, timings, screens, settings, spec
):
    themed = plan_case_episode(spec, case_book, timings, screens, settings, themed=True)
    plain = plan_case_episode(spec, case_book, timings, screens, settings)
    assert themed.duration_s - plain.duration_s <= 60
    games = [
        segment.round_plan
        for segment in themed.segments
        if segment.kind == "case_screen" and segment.round_plan.kind == "game"
    ]
    assert games
    for game in games:
        assert game.duration_s < MAX_GAME_S and 0 < game.answer_at_s < game.duration_s
        assert GAME_TITLES[game.game.kind] in {chapter.title for chapter in themed.chapters}


def test_the_teaser_is_said_once_at_the_mention_after_the_reveal(
    case_book, timings, screens, settings, spec
):
    book_line, close_line = spec.lines["teaser_book"], spec.lines["teaser_close"]
    reveal = case_book.story.mystery(spec.mystery).reveal
    for promote in (True, False):  # with no cover the closing screen says it
        said = spoken_texts(
            spec, case_book, timings, screens, settings, TIMING, promote=promote, themed=True
        )
        assert said.count(book_line) == 1 and close_line not in said  # a description line
        assert said.index(reveal) < said.index(book_line) < said.index(spec.outro_line)
    plan = plan_case_episode(spec, case_book, timings, screens, settings, promote=True, themed=True)
    titles = [chapter.title for chapter in plan.chapters]
    assert titles.index("The book") == titles.index("Solution") + 1


def _look(tmp_path: Path, config, suspects) -> CaseLook:
    palette = config.library.palettes["storm_blue"]
    backdrops = []
    for number in range(4):
        path = tmp_path / f"backdrop-{number}.png"
        case_art.backdrop((1920, 1080), palette, ("waves", "gulls"), str(number), mist=True).save(
            path
        )
        backdrops.append(str(path))
    faces = {}
    for slot, name in enumerate(suspects):
        path = tmp_path / f"portrait-{slot}.png"
        portraits.portrait(palette, slot, "none").save(path)
        faces[name] = str(path)
    figure = tmp_path / "neutral.png"
    Image.new("RGBA", (500, 1400), (120, 40, 150, 255)).save(figure)
    dog = tmp_path / "motif.png"
    case_art.ghost_dog().save(dog)
    return CaseLook(
        "synthetic-1",
        "storm_blue",
        "harbour",
        "rope",
        tuple(backdrops),
        faces,
        str(dog),
        (1, 2),
        {"neutral": str(figure)},
    )


def test_every_themed_screen_draws_moves_and_keeps_text_in_place(
    case_book, timings, screens, settings, spec, config, font_folder, tmp_path
):
    plan = plan_case_episode(spec, case_book, timings, screens, settings, themed=True)
    look = _look(tmp_path, config, case_book.story.mysteries[0].suspects)
    skin = case_skin(config.library, look.palette)
    fonts = FontRegistry(font_folder)
    drawn = set()
    for segment in plan.segments:
        if segment.start_frame or segment.kind == "character_scene":
            continue
        make_frame = frame_source(segment, "From: A on Amazon", settings, skin, fonts, look=look)
        kind = segment.round_plan.kind if segment.kind == "case_screen" else segment.kind
        first = make_frame(30)
        assert first.size == (1920, 1080)
        if kind in ("clue", "game"):
            assert first.tobytes() != make_frame(60).tobytes()
        drawn.add(kind)
    assert {"case_round", "clue", "game", "board", "solution", "opening"} <= drawn
