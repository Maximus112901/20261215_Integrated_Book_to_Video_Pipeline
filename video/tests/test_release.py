"""The release step: QA checks, captions, title rules, the packaging log and the thumbnail."""

from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import Grid, Placement
from pack_contract.errors import PackError
from PIL import Image

from kdp_longform.application import packaging as pack
from kdp_longform.application import release_qa as qa
from kdp_longform.application.captions import srt_text, srt_timestamp
from kdp_longform.application.release_settings import LAYOUTS, SETTING_CUES
from kdp_longform.application.release_text import ReleaseFacts, review_readme, upload_text
from kdp_longform.application.thumbnail_grid import crop_around, find_placement, words_shown
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.narration import Cue
from kdp_longform.domain.settings import ChapterSettings
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.media_probe import keyframe_args, parse_silences
from kdp_longform.infrastructure.release_config import ReleaseConfigError, load_release_settings
from kdp_longform.infrastructure.release_runner import _screen_frames, _spread
from kdp_longform.infrastructure.thumbnail_composer import (
    ThumbnailComposer,
    ThumbnailLook,
    keyword_index,
    save_png,
)
from kdp_longform.infrastructure.thumbnail_detective import (
    match_brows,
    path_box,
    skin_under,
    split_svg,
)

ROOT = Path(__file__).resolve().parents[1]
RULES = load_release_settings(ROOT / "config" / "release.toml")
QA = RULES.qa
CHAPTER_RULES = ChapterSettings(min_count=3, min_length_s=10)
ROUNDS = [
    {
        "type": "puzzle",
        "spotlights": [
            {"start_s": 10.0, "timing_s": {"prompt": 2.0, "countdown": 10.0, "reveal": 4.0}},
            {"start_s": 26.0, "timing_s": {"prompt": 2.0, "countdown": 10.0, "reveal": 4.0}},
        ],
    }
]


# --- QA checks -----------------------------------------------------------------------------------


def test_runtime_loudness_and_peak_have_edges():
    assert qa.runtime_check(1462, QA).status == qa.PASS
    assert qa.runtime_check(1079, QA).status == qa.FAIL
    assert qa.runtime_check(1681, QA).status == qa.FAIL
    assert qa.loudness_check(-14.9, QA).status == qa.PASS
    assert qa.loudness_check(-12.9, QA).status == qa.FAIL
    assert qa.true_peak_check(-1.0, QA).status == qa.PASS
    assert qa.true_peak_check(-0.9, QA).status == qa.FAIL


def test_silence_is_excused_only_inside_a_countdown():
    inside = qa.Silence(14.0, 6.0)  # the countdown of the first word is 12 to 22 s
    outside = qa.Silence(100.0, 5.0)
    short = qa.Silence(100.0, 3.9)
    assert qa.silence_check((inside, short), ROUNDS, QA).status == qa.PASS
    assert qa.silence_check((outside,), ROUNDS, QA).status == qa.FAIL
    assert qa.silence_check((qa.Silence(500.0, float("inf")),), ROUNDS, QA).status == qa.FAIL


def test_reveal_must_follow_the_countdown():
    assert qa.reveal_check(ROUNDS, QA).status == qa.PASS
    early = [
        {
            **ROUNDS[0],
            "spotlights": [
                ROUNDS[0]["spotlights"][0],
                {**ROUNDS[0]["spotlights"][1], "start_s": 15.0},
            ],
        }
    ]
    assert qa.reveal_check(early, QA).status == qa.FAIL
    assert qa.reveal_check([], QA).status == qa.FAIL


def test_chapters_follow_youtubes_rules_and_hours_parse():
    good = "00:00 Opening\n00:44 One\n02:38 Two\n"
    assert qa.chapters_check(good, 300, CHAPTER_RULES).status == qa.PASS
    assert (
        qa.chapters_check("00:05 Opening\n00:44 One\n02:38 Two\n", 300, CHAPTER_RULES).status
        == qa.FAIL
    )
    assert qa.chapters_check("00:00 A\n00:05 B\n02:38 C\n", 300, CHAPTER_RULES).status == qa.FAIL
    assert qa.chapters_check("00:00 A\n00:44 B\n", 300, CHAPTER_RULES).status == qa.FAIL
    assert qa.parse_chapters("1:02:03 Late")[0].start_s == 3723
    with pytest.raises(PackError):
        qa.parse_chapters("nonsense")


def test_a_misspelt_suspect_is_caught_but_other_words_are_not():
    suspects = ["Gideon Marsh", "Lady Quillfeather"]
    assert qa.caption_names_check("Gideon Marsh was near.", suspects, QA).status == qa.PASS
    assert qa.caption_names_check("Gideon Marshe was near.", suspects, QA).status == qa.FAIL
    assert qa.caption_names_check("The marsh was wet.", suspects, QA).status == qa.PASS
    possessive = "Gideon Marsh's coat. Lady Quillfeather's key."
    assert qa.caption_names_check(possessive, suspects, QA).status == qa.PASS


def test_report_lists_a_fail_and_the_human_checklist():
    measured = qa.Measured(1462.0, -14.2, -3.8, ())
    failed = qa.report_text(
        "book", "case-1", measured, [qa.Check("Runtime", qa.FAIL, "x")], kids=False
    )
    assert "FAIL: fix" in failed and "headphones" in failed
    passed = qa.report_text(
        "book", "case-1", measured, [qa.Check("Runtime", qa.PASS, "x")], kids=True
    )
    assert "No FAIL" in passed and "made_for_kids" in passed


# --- captions ------------------------------------------------------------------------------------


def test_srt_timestamps_and_blocks_never_overlap():
    assert srt_timestamp(3723.5) == "01:02:03,500"
    cues = [Cue(0.0, "First line.", 5.0), Cue(3.0, "Second line.", 2.0)]
    blocks = srt_text(cues).strip().split("\n\n")
    assert blocks[0].splitlines()[1] == "00:00:00,000 --> 00:00:02,999"
    assert blocks[1].splitlines()[2] == "Second line."


def _srt_blocks(cues):
    """(seconds on screen, text lines) of each block."""

    def seconds(stamp):
        hours, minutes, rest = stamp.split(":")
        return int(hours) * 3600 + int(minutes) * 60 + float(rest.replace(",", "."))

    parsed = []
    for block in srt_text(cues).strip().split("\n\n"):
        lines = block.splitlines()
        start, end = lines[1].split(" --> ")
        parsed.append((seconds(end) - seconds(start), lines[2:]))
    return parsed


def test_no_word_is_left_alone_at_the_end_of_a_long_line():
    text = (
        "I'm Auburn Curls, and somebody here is fibbing. Ten word searches, ten clues, one culprit."
    )
    blocks = _srt_blocks([Cue(0.6, text, 5.737)])
    assert " ".join(line for _, lines in blocks for line in lines) == text
    assert blocks[0][1][-1].endswith("fibbing.")  # cut at the end of the sentence
    for length, lines in blocks:
        assert length >= 0.999
        assert len(" ".join(lines).split()) >= 3
        assert len(lines) <= 2 and all(len(line) <= 42 for line in lines)
    assert qa.captions_check(srt_text([Cue(0.6, text, 5.737)])).status == qa.PASS


def test_a_short_line_lasts_a_second_and_a_squeezed_one_joins_the_line_before():
    alone = _srt_blocks([Cue(0.0, "Find oboe.", 0.6)])
    assert alone[0][0] == pytest.approx(1.0)
    squeezed = _srt_blocks(
        [Cue(0.0, "Row and direction.", 2.0), Cue(2.0, "Go.", 0.4), Cue(2.5, "Find it now.", 2.0)]
    )
    assert [" ".join(lines) for _, lines in squeezed] == ["Row and direction. Go.", "Find it now."]


def test_the_caption_check_catches_a_loose_word_and_a_short_cue():
    loose = (
        "1\n00:00:00,000 --> 00:00:05,000\nGood evening to you\n\n"
        "2\n00:00:05,000 --> 00:00:07,000\nall.\n"
    )
    short = "1\n00:00:00,000 --> 00:00:00,500\nGood evening to you\n"
    assert qa.captions_check(loose).status == qa.FAIL
    assert qa.captions_check(short).status == qa.FAIL
    assert qa.captions_check("nonsense").status == qa.FAIL


def test_the_board_must_show_one_clue_for_each_puzzle():
    board = {"type": "case_board", "start_s": 90.0, "built_s": 10.0, "duration_s": 20.0}
    puzzles = [{"type": "puzzle"}] * 2
    assert qa.board_check([*puzzles, {**board, "clues": 2}]).status == qa.PASS
    assert qa.board_check([*puzzles, {**board, "clues": 1}]).status == qa.FAIL
    assert qa.board_check([*puzzles, {**board, "clues": 2, "built_s": 20.0}]).status == qa.FAIL
    assert qa.board_check(puzzles).status == qa.FAIL
    assert _screen_frames([{**board, "clues": 2}]) == [("case-board-all-clues", 101.0)]


def test_a_long_line_splits_into_blocks_of_two_lines():
    text = "word " * 40
    blocks = srt_text([Cue(1.0, text, 10.0)]).strip().split("\n\n")
    assert len(blocks) > 1
    assert all(len(block.splitlines()) <= 4 for block in blocks)  # number, time, two lines
    assert blocks[-1].splitlines()[1].endswith("00:00:11,000")


# --- titles --------------------------------------------------------------------------------------

FACTS = pack.TitleFacts(1462.0, 10, 5, "Gideon Marsh", "Gong Mallet")
TITLE_A = pack.TitleOption(
    "A", "Can You Solve This Murder? | Hard Word Search Mystery", "challenge", None
)


def _status(title: pack.TitleOption) -> str:
    return pack.title_checks(title, RULES.title, FACTS)[0].status


def test_a_good_option_a_passes():
    assert _status(TITLE_A) == qa.PASS


@pytest.mark.parametrize(
    "text",
    [
        "Can You Solve the Quillfeather Murder Mystery Tonight? | Word Search Mystery",  # too long
        "Can You Solve This? | Word Search Mystery",  # no mystery noun
        "Can You Solve the Quillfeather Murder?",  # no tail
        "Can You Solve the Quillfeather Murder? | Random Tail",  # tail not allowed
        "Can You Solve the Gideon Marsh Murder? | Word Search Mystery",  # names the culprit
        "Can You Solve the 7 Murders? | Word Search Mystery",  # a number that is not a fact
        "Can You Solve the Quillfeather Murder? 🔍🔍",  # two emoji
        "Can You Solve the Quillfeather Murder? | Detective Puzzle Game LIVE",  # banned
        "SOLVE THE MURDER TODAY? | Word Search Mystery",  # not the formula
    ],
)
def test_bad_option_a_fails(text):
    assert _status(replace(TITLE_A, text=text)) == qa.FAIL


def test_variants_match_their_template_and_state_true_numbers():
    genius = pack.TitleOption(
        "B", "Only a Genius Can Solve the Quillfeather Murder | Tough", "challenge", "genius"
    )
    assert _status(genius) == qa.PASS
    assert _status(replace(genius, text="Only a Genius Can Solve It")) == qa.FAIL
    minutes = pack.TitleOption(
        "C", "Solve the Quillfeather Murder in 25 Minutes | Hard", "time-stakes", "in-minutes"
    )
    assert _status(minutes) == qa.PASS  # the video runs 24.4 minutes
    assert (
        _status(replace(minutes, text="Solve the Quillfeather Murder in 20 Minutes | Hard"))
        == qa.FAIL
    )


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Who Is the Killer?", "never ends on"),
        ("Who Is the Hard Killer? \U0001f50d", "never ends on"),
        ("Who Is the Killer? | Word Search Mystery", "difficulty word"),
        ("Who Is the Hard Killer? | Word Search Mystery", "after a question"),
        ("Hard or Tricky? | Impossible Detective Puzzle", "exactly one"),
        ("A Hard Word Search Murder Mystery", "only in the tail"),
        ("Can You Really Catch This Very Clever Killer? | Hard", "first 40"),
    ],
)
def test_the_flop_rate_title_rules(text, reason):
    title = pack.TitleOption("B", text, "challenge", None)
    result = pack.title_checks(title, RULES.title, FACTS)[0]
    assert result.status == qa.FAIL and reason in result.detail


@pytest.mark.parametrize(
    "text",
    [
        "Only 1% Solve This Hard Murder",
        "10 Clues, 1 Killer | Tricky Detective Puzzle",
        "Who Is the Killer? | Extreme Mystery Play Along",
    ],
)
def test_titles_that_follow_the_flop_rate_rules(text):
    assert _status(pack.TitleOption("B", text, "challenge", None)) == qa.PASS


def test_the_difficulty_word_does_not_follow_itself():
    packaging = _packaging()
    last = _row(packaging, "c1", opener="free", variant_b="", variant_c="", expression="smug")
    last |= {"overlay_text": "1 CLUE LEFT", "layout": "grid-right"}
    result = pack.variety_checks(packaging, [last], RULES.title)[0]
    assert result.status == qa.FAIL and "difficulty word" in result.detail


def test_elite_tags_are_limited_and_only_warn():
    one = _packaging()  # option B is "Only a Genius", the default is A
    assert pack.elite_check(one, [], RULES.title).status == qa.PASS
    genius_default = _packaging(default_option="B")
    used = _row(genius_default, "c1")
    assert (used["elite_tag"], used["difficulty_word"]) == ("yes", "Tough")
    free = _row(one, "c2")
    assert pack.elite_check(genius_default, [used, free], RULES.title).status == qa.WARN
    assert pack.elite_check(genius_default, [used, free, free], RULES.title).status == qa.PASS
    two = _packaging(
        titles=[
            *PACKAGING["titles"][:2],
            {"option": "C", "text": "Only 1% Solve This Hard Case", "hook_type": "challenge"},
        ]
    )
    assert pack.elite_check(two, [], RULES.title).status == qa.WARN


def test_every_configured_variant_has_a_template():
    assert set(RULES.title.variants) <= set(pack.VARIANTS)


# --- packaging file and log ----------------------------------------------------------------------

PACKAGING = {
    "format_version": 2,
    "titles": [
        {"option": "A", "text": TITLE_A.text, "hook_type": "challenge"},
        {
            "option": "B",
            "text": "Only a Genius Can Solve the Quillfeather Murder | Tough",
            "hook_type": "challenge",
            "variant": "genius",
        },
        {
            "option": "C",
            "text": "Find the Clues. Name the Killer. | Tricky",
            "hook_type": "open-loop",
            "variant": "find-clues",
        },
    ],
    "default_option": "A",
    "pinned_comment": "Who did it?",
    "thumbnail": {
        "puzzle": 1,
        "word": "hinges",
        "setting": "curtain",
        "overlay_text": "WHO DID IT?",
        "layout": "grid-left",
        "expression": "gasp",
        "bg_hue": "night_purple",
        "alt_bg_hue": "teal",
    },
}


def _packaging(**changes):
    import json

    data = {**PACKAGING, **changes}
    return pack.parse_packaging(json.dumps(data))


def test_packaging_file_is_strict():
    import json

    parsed = _packaging()
    assert parsed.thumbnail.word == "HINGES" and parsed.title("B").variant == "genius"
    for bad in (
        {**PACKAGING, "extra": 1},
        {**PACKAGING, "format_version": 1},
        {**PACKAGING, "thumbnail": {**PACKAGING["thumbnail"], "object_tag": "candle"}},
        {**PACKAGING, "default_option": "D"},
        {**PACKAGING, "titles": PACKAGING["titles"][:2]},
        {
            **PACKAGING,
            "titles": [{**PACKAGING["titles"][0], "variant": "genius"}, *PACKAGING["titles"][1:]],
        },
    ):
        with pytest.raises(PackError):
            pack.parse_packaging(json.dumps(bad))


ANSWERS = ("Gideon Marsh", "Gong Mallet", "Orchestra Pit")


def _plan_status(**changes):
    thumb = {**PACKAGING["thumbnail"], **changes}
    return pack.thumbnail_checks(_packaging(thumbnail=thumb), RULES.thumbnail, ANSWERS)[0].status


def test_thumbnail_plan_rules():
    assert _plan_status() == qa.PASS
    assert _plan_status(overlay_text="ONE TWO THREE FOUR") == qa.FAIL
    assert _plan_status(overlay_text="SOLVE MURDER") == qa.FAIL  # repeats the title
    assert _plan_status(alt_bg_hue="night_purple") == qa.FAIL
    assert _plan_status(bg_hue="amber") == qa.FAIL
    assert _plan_status(expression="neutral") == qa.FAIL
    assert _plan_status(setting="candle") == qa.FAIL
    assert _plan_status(layout="middle") == qa.FAIL
    assert _plan_status(banner="red-yellow") == qa.PASS
    assert _plan_status(banner="plaid") == qa.FAIL
    assert _plan_status(banner="red-yellow", overlay_text="") == qa.FAIL  # a bar needs words
    assert _packaging().thumbnail.banner == ""  # older plan files have no banner key
    assert _packaging(
        thumbnail={**PACKAGING["thumbnail"], "banner": "teal-yellow"}
    ).thumbnail.banner


@pytest.mark.parametrize("word", ["GIDEON", "MARSH", "MALLET", "mallets", "ORCHESTRA", "PIT"])
def test_the_circled_word_never_gives_the_answer_away(word):
    assert _plan_status(word=word) == qa.FAIL


def test_a_word_that_only_looks_like_the_answer_passes():
    assert _plan_status(word="MARSHMALLOW") == qa.PASS


def test_words_shown_are_the_spotlights_and_the_sweep_of_that_grid():
    rounds = [
        {"type": "puzzle", "grid_id": "g1", "spotlights": [{"target": "POWDER PUFF"}],
         "sweep": ["CRIMSON"]},
        {"type": "puzzle", "grid_id": "g2", "spotlights": [], "sweep": ["ALIBI"]},
        {"type": "break"},
    ]  # fmt: skip
    assert words_shown(rounds, "g1") == {"powderpuff", "crimson"}
    assert words_shown(rounds, "g3") == set()


def _row(packaging, episode, **changes):
    row = pack.log_row("2026-12-07", "book", episode, packaging, grid_size=12, rules=RULES.title)
    return {**row, **changes}


def test_log_keeps_the_owners_columns_and_replaces_its_own_row():
    packaging = _packaging()
    first = pack.log_text([], _row(packaging, "case-1"))
    edited = first.replace(",,,Hard,no\n", ",kept-winner,my note,Hard,no\n")  # the owner fills two
    rows = pack.parse_log(edited)
    again = pack.parse_log(pack.log_text(rows, _row(packaging, "case-1")))
    assert len(again) == 1 and again[0]["test_winner"] == "kept-winner"
    assert len(pack.parse_log(pack.log_text(again, _row(packaging, "case-2")))) == 2
    with pytest.raises(PackError):
        pack.parse_log("a,b\n1,2\n")


def test_release_log_keeps_the_hunch_and_opinion_columns():
    columns = pack.RELEASE_LOG_COLUMNS
    blank = dict.fromkeys(columns, "") | {"slug": "book", "episode": "case-1"}
    filled = blank | {"hunch_suspect": "Gardener", "hunch_correct": "no", "opinion_topic": "tea"}
    keep = pack.RELEASE_LOG_OWNER_COLUMNS
    again = pack.parse_log(pack.log_text([filled], blank, columns, keep), columns)
    assert again == [filled]


def test_can_you_solve_opens_at_most_two_of_three_videos():
    packaging = _packaging()
    old = {"opener": "can-you-solve", "layout": "grid-right", "variant_b": "", "variant_c": ""}
    old |= {"overlay_text": "1 CLUE LEFT", "expression": "smug", "difficulty_word": "Extreme"}
    streak = [_row(packaging, "c1", **old), _row(packaging, "c2", **old)]
    assert pack.variety_checks(packaging, [], RULES.title)[0].status == qa.PASS
    assert pack.variety_checks(packaging, streak[:1], RULES.title)[0].status == qa.PASS
    assert pack.variety_checks(packaging, streak, RULES.title)[0].status == qa.FAIL
    as_b = _packaging(default_option="B")
    assert pack.variety_checks(as_b, streak, RULES.title)[0].status == qa.PASS


def test_variants_and_thumbnail_looks_do_not_repeat():
    packaging = _packaging()
    last = _row(packaging, "c1", opener="only-genius", difficulty_word="Tough")
    result = pack.variety_checks(packaging, [last], RULES.title)[0]
    assert result.status == qa.FAIL and "variant" in result.detail and "layout" in result.detail
    other = _packaging(
        thumbnail={
            **PACKAGING["thumbnail"],
            "bg_hue": "deep_blue",
            "overlay_text": "1 CLUE LEFT",
            "layout": "grid-low",
        },
        titles=[
            PACKAGING["titles"][0],
            {
                **PACKAGING["titles"][1],
                "variant": "looks-easy",
                "text": "This Mystery Looks Easy (But It Isn't) | Tough",
            },
            {
                **PACKAGING["titles"][2],
                "variant": "catch-killer",
                "text": "Can You Catch the Killer Before I Do? | Tough",
            },
        ],
    )
    assert pack.variety_checks(other, [last], RULES.title)[0].status == qa.PASS


def test_the_last_videos_face_and_hue_cannot_follow_itself():
    packaging = _packaging()
    base = {"opener": "free", "variant_b": "", "variant_c": "", "overlay_text": "1 CLUE LEFT"}
    base["difficulty_word"] = "Tough"
    same = _row(packaging, "c1", **base, layout="grid-right")  # only the layout differs
    result = pack.variety_checks(packaging, [same], RULES.title)[0]
    assert result.status == qa.FAIL and "last video" in result.detail
    later = _row(packaging, "c2", **base, expression="smug", layout="grid-right")
    assert pack.variety_checks(packaging, [same, later], RULES.title)[0].status == qa.PASS


def test_the_last_videos_layout_cannot_follow_itself():
    packaging = _packaging()
    base = {"opener": "free", "variant_b": "", "variant_c": "", "overlay_text": "1 CLUE LEFT"}
    base |= {"difficulty_word": "Tough", "bg_hue": "teal", "expression": "smug"}
    same = _row(packaging, "c1", **base, layout=packaging.thumbnail.layout)
    result = pack.variety_checks(packaging, [same], RULES.title)[0]
    assert (
        result.status == qa.FAIL
        and "same layout" in result.detail
        and "last video" in result.detail
    )
    other = _row(packaging, "c2", **base, layout="evidence-close")
    assert pack.variety_checks(packaging, [other], RULES.title)[0].status == qa.PASS


def test_the_log_row_names_the_word_hue_and_face():
    row = _row(_packaging(), "c1")
    assert (row["circled_word"], row["bg_hue"], row["expression"]) == (
        "HINGES",
        "night_purple",
        "gasp",
    )
    assert row["pose"] == "gasp-edit" and row["focal_object"] == "curtain"


# --- thumbnail -----------------------------------------------------------------------------------


def _grid() -> Grid:
    rows = tuple("".join(chr(ord("A") + (r * 7 + c) % 26) for c in range(12)) for r in range(12))
    across = Placement(rows[5][4:9], "FIVEL", 5, 4, 0, 1)
    diagonal = Placement("".join(rows[r][r] for r in range(2, 6)), "DIAG", 2, 2, 1, 1)
    return Grid("g", "video", 12, "easy", 1, rows, (across, diagonal))


def test_crop_holds_the_whole_word_and_the_circle_spells_it():
    grid = _grid()
    placement = find_placement(grid, "fivel")
    crop = crop_around(grid, placement, 7, 6)
    spelled = "".join(crop.letters[row][col] for row, col in crop.circled)
    assert (len(crop.letters[0]), len(crop.letters)) == (7, 6) and spelled == placement.word
    assert crop.letters[0] == grid.rows[crop.row][crop.col : crop.col + 7]


def test_crop_is_clamped_at_the_grid_edge():
    grid = _grid()
    corner = Placement(grid.rows[0][0:3], "COR", 0, 0, 0, 1)
    crop = crop_around(grid, corner, 7, 6)
    assert (crop.row, crop.col) == (0, 0)
    far = Placement(grid.rows[11][9:12], "FAR", 11, 9, 0, 1)
    edge = crop_around(grid, far, 7, 6)
    assert (edge.row, edge.col) == (6, 5)


def test_crop_refuses_a_wrong_or_oversize_word():
    grid = _grid()
    with pytest.raises(PlanError, match="not a placed word"):
        find_placement(grid, "missing")
    with pytest.raises(PlanError, match="spell"):
        crop_around(grid, Placement("WRONG", "WRONG", 5, 4, 0, 1), 7, 6)
    with pytest.raises(PlanError, match="fit"):
        crop_around(grid, find_placement(grid, "fivel"), 4, 6)


def test_composer_draws_a_small_png_and_refuses_bad_looks(font_folder, tmp_path):
    composer = ThumbnailComposer(RULES.thumbnail, FontRegistry(font_folder))
    grid = _grid()
    crop = crop_around(grid, find_placement(grid, "fivel"), 7, 6)
    detective = Image.new("RGBA", (400, 800), (120, 60, 140, 255))
    look = ThumbnailLook("night_purple", "curtain", "WHO DID IT?", False, "grid-left")
    image = composer.compose(crop, detective, look)
    assert image.size == (1280, 720)
    save_png(image, tmp_path / "t.png", RULES.thumbnail.max_bytes)
    with pytest.raises(PlanError, match="over the"):
        save_png(image, tmp_path / "big.png", 100)
    for bad in (
        replace(look, layout="middle"),
        replace(look, hue="pink"),
        replace(look, setting="candle"),
    ):
        with pytest.raises(PlanError):
            composer.compose(crop, detective, bad)
    for setting in SETTING_CUES:
        diagonal = crop_around(grid, find_placement(grid, "diag"), 7, 6)
        mirrored = composer.compose(
            diagonal, detective, replace(look, setting=setting, text="", badge=True,
                                         layout="grid-right")
        )  # fmt: skip
        assert mirrored.tobytes() != image.tobytes()


def test_every_layout_draws_its_own_picture_for_across_and_diagonal_words(font_folder):
    assert set(RULES.thumbnail.layouts) == set(LAYOUTS)
    composer = ThumbnailComposer(RULES.thumbnail, FontRegistry(font_folder))
    grid = _grid()
    detective = Image.new("RGBA", (400, 1500), (120, 60, 140, 255))
    seen = set()
    for layout in LAYOUTS:
        for word in ("fivel", "diag"):
            crop = crop_around(grid, find_placement(grid, word), 7, 6)
            look = ThumbnailLook("teal", "fog", "", True, layout)
            image = composer.compose(crop, detective, look)
            assert image.size == (1280, 720)
        seen.add(image.tobytes())
    assert len(seen) == len(LAYOUTS)


def _luminance(colour: str) -> float:
    def channel(index: int) -> float:
        value = int(colour[index : index + 2], 16) / 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)


def _contrast(first: str, second: str) -> float:
    high, low = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_every_banner_text_reads_on_its_bar():
    assert RULES.thumbnail.banners
    for name, style in RULES.thumbnail.banners.items():
        # 3.0 is the WCAG floor for large text. The words are far larger than "large".
        assert _contrast(style.text_colour, style.fill) >= 3.0, name
        assert _contrast(style.keyword_colour, style.fill) >= 3.0, name


def test_the_keyword_is_the_longest_word_and_a_tie_takes_the_later_one():
    assert keyword_index(["WHO", "IS", "GUILTY?"]) == 2
    assert keyword_index(["WHO", "DID", "IT?"]) == 1
    assert keyword_index(["WHOSE", "FOOTPRINTS?"]) == 1
    assert keyword_index(["SNOWED", "IN", "SUSPECTS?"]) == 2


def test_composer_draws_each_banner_and_refuses_an_unknown_one(font_folder):
    composer = ThumbnailComposer(RULES.thumbnail, FontRegistry(font_folder))
    grid = _grid()
    crop = crop_around(grid, find_placement(grid, "fivel"), 7, 6)
    detective = Image.new("RGBA", (400, 1500), (120, 60, 140, 255))
    plain = ThumbnailLook("teal", "fog", "WHO DID IT?", False, "grid-left")
    base = composer.compose(crop, detective, plain)
    height = RULES.thumbnail.banner_height_px
    for name, style in RULES.thumbnail.banners.items():
        image = composer.compose(crop, detective, replace(plain, banner=name))
        assert image.size == (1280, 720) and image.tobytes() != base.tobytes()
        middle_row = height // 2 if style.position == "top" else 720 - height // 2
        inner = image.getpixel((8, middle_row))
        assert inner == tuple(int(style.fill[i : i + 2], 16) for i in (1, 3, 5)), name
    badge = composer.compose(
        crop, detective, replace(plain, text="", badge=True, banner="red-yellow")
    )
    assert (
        badge.tobytes()
        == composer.compose(crop, detective, replace(plain, text="", badge=True)).tobytes()
    )  # a banner with no text is not drawn
    with pytest.raises(PlanError, match="banner"):
        composer.compose(crop, detective, replace(plain, banner="plaid"))


def test_the_circled_word_stays_clear_of_the_bar(font_folder):
    composer = ThumbnailComposer(RULES.thumbnail, FontRegistry(font_folder))
    grid = _grid()
    detective = Image.new("RGBA", (400, 1500), (120, 60, 140, 255))
    marker = (235, 30, 55)  # the loop's red, `marker_colour`
    for layout in LAYOUTS:
        crop = crop_around(grid, find_placement(grid, "fivel"), 7, 6)
        look = ThumbnailLook("teal", "fog", "WHO DID IT?", False, layout, "red-yellow")
        image = composer.compose(crop, detective, look)
        height = RULES.thumbnail.banner_height_px
        under_bar = image.crop((0, height, 1280, 720)).convert("RGB")
        counts = {colour: count for count, colour in under_bar.getcolors(maxcolors=1_000_000)}
        reds = counts.get(marker, 0)
        assert reds > 200, layout  # the marker loop of the word is still on the picture


def test_face_shapes_are_split_by_place_and_a_miss_is_an_error():
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        b'<path d="M10 10 L20 10 L20 15 Z" fill="#111111"/>'
        b'<path d="M0 0 L90 0 L90 90 Z" fill="#222222"/></svg>'
    )
    picked, rest = split_svg(svg, lambda element: element.get("fill") == "#111111")
    assert b"#111111" in picked and b"#222222" not in picked
    assert b"#222222" in rest and b"#111111" not in rest
    with pytest.raises(PlanError, match="not in the rig"):
        split_svg(svg, lambda element: False)
    assert path_box("M10 12.5 L20 10 L18 15 Z") == (10, 10, 20, 15)
    with pytest.raises(PlanError, match="curve"):
        path_box("M0 0 C1 1 2 2 3 3 Z")


def test_face_holes_are_backed_with_the_skin_colour_not_the_commonest_one():
    hair, skin = (130, 40, 10, 255), (254, 219, 191, 255)
    face = Image.new("RGBA", (100, 100), hair)
    face.paste(skin, (20, 20, 60, 60))
    brow, mouth = Image.new("RGBA", face.size), Image.new("RGBA", face.size)
    brow.paste((0, 0, 0, 255), (30, 30, 40, 34))
    mouth.paste((0, 0, 0, 255), (35, 70, 45, 74))
    layer = skin_under(face, [brow, mouth], (20, 20, 60, 60))
    assert layer.getpixel((35, 32)) == skin and layer.getpixel((40, 72)) == skin
    assert layer.getpixel((80, 80))[3] == 0


def test_both_brows_take_the_colour_of_the_right_one():
    brows = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        b'<path d="M10 10 L20 10 L20 15 Z" fill="#111111"/>'
        b'<path d="M60 10 L70 10 L70 15 Z" fill="#222222"/></svg>'
    )
    assert match_brows(brows, 50).count(b"#222222") == 2


# --- config, probe and texts ---------------------------------------------------------------------


def test_release_config_rejects_unknown_and_missing_keys(tmp_path):
    text = (ROOT / "config" / "release.toml").read_text(encoding="utf-8")
    bad = tmp_path / "release.toml"
    bad.write_text(
        text.replace("max_silence_s = 4.0", "max_silence_s = 4.0\nextra = 1"), encoding="utf-8"
    )
    with pytest.raises(ReleaseConfigError, match="unknown"):
        load_release_settings(bad)
    bad.write_text(text.replace("max_silence_s = 4.0\n", ""), encoding="utf-8")
    with pytest.raises(ReleaseConfigError, match="missing"):
        load_release_settings(bad)


def test_release_config_needs_one_plan_for_each_layout(tmp_path):
    text = (ROOT / "config" / "release.toml").read_text(encoding="utf-8")
    bad = tmp_path / "release.toml"
    bad.write_text(
        text.replace("[thumbnail.layouts.grid-low]", "[thumbnail.layouts.grid-mid]"), "utf-8"
    )
    with pytest.raises(ReleaseConfigError, match="layouts"):
        load_release_settings(bad)
    bad.write_text(text.replace("card_in_front = true", 'card_in_front = "yes"', 1), "utf-8")
    with pytest.raises(ReleaseConfigError, match="wrong type"):
        load_release_settings(bad)


def test_silence_scan_output_is_parsed_including_a_trailing_silence():
    log = (
        "[silencedetect @ x] silence_start: 10.5\n"
        "[silencedetect @ x] silence_end: 16.0 | silence_duration: 5.5\n"
        "[silencedetect @ x] silence_start: 99.0\n"
    )
    first, last = parse_silences(log)
    assert (first.start_s, first.length_s) == (10.5, 5.5)
    assert last.start_s == 99.0 and last.length_s == float("inf")


def test_keyframe_command_is_golden():
    args = keyframe_args(Path("v.mp4"), 12.5, Path("k.jpg"), RULES.review)
    assert args[:8] == ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "12.500", "-i"]
    assert "scale=960:-2" in args and args[-1] == "k.jpg"


def test_keyframes_are_spread_with_the_first_and_last_kept():
    chapters = list(range(22))
    chosen = _spread(chapters, 12)
    assert len(chosen) == 12 and chosen[0][0] == 1 and chosen[-1][0] == 22
    assert _spread(chapters[:5], 12) == list(enumerate(chapters[:5], start=1))


def test_upload_text_has_the_settings_and_the_after_upload_rules():
    facts = ReleaseFacts(
        "book", "case-1", "Book", 1462.0, "general", True, "A description.", "tag, tag",
        "00:00 Opening\n10:37 The book\n", "", "Who did it?", "case-1.mp4", "case-1.en.srt",
        ("a.png", "b.png", "c.png"),
    )  # fmt: skip
    text = upload_text(_packaging(), facts)
    assert "Made for kids: **No**" in text and "No book link is set" in text
    assert "Category: Entertainment" in text and "sort by Newest" in text
    assert "Upload as Private" in text and "Unlisted" not in text
    assert "Who did it?" in text
    assert "10:37" in text and "Do not change the title or the thumbnail for 48 hours" in text
    kids = upload_text(_packaging(), replace(facts, audience="made_for_kids"))
    assert "Made for kids: **Yes**" in kids
    readme = review_readme(facts, [("01-packaging.md", "titles")], 12)
    assert "no video file" in readme and "keyframes/" in readme and "NOT READY" not in readme
    assert "NOT READY" in review_readme(facts, [], 0, not_ready=True)


def _facts(**changes):
    facts = ReleaseFacts(
        "book", "case-1", "Book", 1462.0, "general", True, "A description.", "tag, tag",
        "00:00 Opening\n10:37 The book\n", "", "Who did it?", "case-1.mp4", "case-1.en.srt",
        ("a.png", "b.png", "c.png"),
    )  # fmt: skip
    return replace(facts, **changes)


def test_the_upload_sheet_shows_the_ai_use_answer_as_a_draft_with_four_items():
    text = upload_text(_packaging(), _facts())
    assert "AI use: **No (draft)**" in text
    assert text.count("  - [ ] ") == 4
    assert "A realistic scene that did not occur." in text
    assert "support.google.com/youtube/answer/14328491" in text
    assert "You give the final answer in YouTube" in text


def test_a_cloned_voice_or_realistic_art_flips_the_answer_to_check():
    cloned = upload_text(_packaging(), _facts(cloned_voice=True))
    assert "AI use: **Yes: check**" in cloned and "a cloned voice" in cloned
    real = upload_text(_packaging(), _facts(realistic_art=True))
    assert "AI use: **Yes: check**" in real and "art flagged realistic" in real


def test_the_designed_voice_flips_the_answer_to_check():
    text = upload_text(_packaging(), _facts(synthetic_voice=True))
    assert "AI use: **Yes: check**" in text and "a realistic synthetic voice" in text
    assert "a cloned voice" not in text


def test_the_end_screen_plan_has_no_first_video_text_and_no_link_card_before_ypp():
    text = upload_text(_packaging(), _facts())
    assert "This is the first video" not in text
    assert "waits until the channel is in the YouTube Partner Program" in text
    assert "Add a link card to the book" not in text


def test_the_upload_zip_holds_every_upload_file_and_nothing_else(tmp_path):
    import zipfile

    from kdp_longform.infrastructure.release_runner import upload_zip_name, write_upload_zip

    facts = _facts()
    names = [
        "case-1.mp4", "case-1.en.srt", "a.png", "b.png", "c.png", "upload.md",
        "description.md", "tags.txt", "chapters.txt", "packaging.md", "qa-report.md",
    ]  # fmt: skip
    for name in [*names, "keep-out.csv"]:
        (tmp_path / name).write_bytes(b"x")
    (tmp_path / upload_zip_name("case-1")).write_bytes(b"old zip")
    target = write_upload_zip(tmp_path, facts)
    with zipfile.ZipFile(target) as bundle:
        assert sorted(bundle.namelist()) == sorted(f"case-1/{name}" for name in names)
        assert bundle.getinfo("case-1/case-1.mp4").compress_type == zipfile.ZIP_STORED
        assert bundle.getinfo("case-1/upload.md").compress_type == zipfile.ZIP_DEFLATED


def test_the_upload_sheet_names_the_srt_and_the_zip_only_when_there_is_one():
    assert "case-1-youtube-upload.zip" not in upload_text(_packaging(), _facts())
    text = upload_text(_packaging(), _facts(zip_name="case-1-youtube-upload.zip"))
    assert "Bundle: `case-1-youtube-upload.zip`" in text and ".srt" in text
