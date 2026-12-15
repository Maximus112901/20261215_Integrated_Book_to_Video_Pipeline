"""The swipe file, borrowing from it and remixing our winners (ADR 0020)."""

import json
from pathlib import Path

import pytest

from kdp_longform.application import packaging as pack
from kdp_longform.application.outliers import (
    SWIPE_COLUMNS,
    borrow_check,
    parse_swipe,
    read_swipe,
    remix_check,
    winners,
)
from kdp_longform.application.release_qa import PASS, WARN
from kdp_longform.domain.errors import PackError
from kdp_longform.infrastructure.release_config import load_release_settings

HEADER = ",".join(SWIPE_COLUMNS)
ROW = '2026-01-01,"A title, with a comma",Channel,10,500,2.5,riddles,title shape,note'
WEAK = "2026-01-01,Another,Channel,10,500,1.2,riddles,layout,"


def test_the_swipe_file_reads_with_row_numbers():
    first, second = parse_swipe(f"{HEADER}\n{ROW}\n{WEAK}\n")
    assert (first.row, first.title, first.score) == (1, "A title, with a comma", 2.5)
    assert second.row == 2


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", "header"),
        (f"{HEADER},extra\n", "header"),
        (f"{HEADER}\n{ROW},more\n", "cells"),
        (f"{HEADER}\n{ROW.replace(',500,', ',many,')}\n", "views"),
        (f"{HEADER}\n{ROW.replace(',2.5,', ',high,')}\n", "outlier_score"),
        (f'{HEADER}\n2026,"open,Channel\n', "not a CSV"),
    ],
)
def test_a_bad_swipe_file_is_refused(text, reason):
    with pytest.raises(PackError, match=reason):
        parse_swipe(text)


def test_borrowed_rows_must_exist_and_be_outliers():
    swipe = parse_swipe(f"{HEADER}\n{ROW}\n{WEAK}\n")
    assert borrow_check([1], swipe, RULES).status == PASS
    assert borrow_check([1, 2], swipe, RULES).status == WARN
    assert borrow_check([], swipe, RULES).status == WARN
    with pytest.raises(PackError, match="no row"):
        borrow_check([3], swipe, RULES)


RULES = load_release_settings(Path(__file__).parents[1] / "config" / "release.toml").outliers


def test_a_swipe_file_in_another_encoding_is_refused():
    with pytest.raises(PackError, match="not UTF-8"):
        read_swipe("title – dash".encode("cp1252"))


def test_log_rows_with_missing_cells_do_not_crash():
    short = [{"slug": "book", "episode": "case-1", "views_7d": None, "borrowed_from": None}]
    assert winners(short, RULES) == {}
    assert remix_check("", {}, short, RULES).status == PASS


def test_a_semicolon_cannot_fake_a_log_entry():
    borrowed = [{"row": 1, "took": "layout; winner book/case-1"}, {"row": 2, "took": "mood"}]
    with pytest.raises(PackError, match="semicolon"):
        pack.parse_packaging(_packaging_file(borrowed_from=borrowed))


def _release_rows(*views):
    return [
        {"slug": "book", "episode": f"case-{number}", "views_7d": value}
        for number, value in enumerate(views, 1)
    ]


def test_a_winner_beats_the_five_videos_before_it():
    marked = winners(
        _release_rows("100", "200", "", "1,000", "100", "100", "100", "100", "420"), RULES
    )
    assert marked["book/case-1"] is False  # nothing to compare with
    assert marked["book/case-2"] is True  # 200 is 2 x 100
    assert "book/case-3" not in marked  # no number yet
    assert marked["book/case-4"] is True
    # The five before case-9 are 1000 and four times 100: 420 is 1.5 times 280.
    assert marked["book/case-9"] is True


def test_a_waiting_winner_asks_for_a_remix_once():
    marked = {"book/case-2": True, "book/case-3": False}
    assert remix_check("", marked, [], RULES).status == WARN
    assert remix_check("book/case-2", marked, [], RULES).status == PASS
    done = [{"borrowed_from": "row 1: layout; winner book/case-2"}]
    assert remix_check("", marked, done, RULES).status == PASS
    with pytest.raises(PackError, match="not a winner"):
        remix_check("book/case-3", marked, [], RULES)


def _packaging_file(**changes):
    data = {
        "format_version": 3,
        "titles": [
            {"option": "A", "text": "Can You Solve It?", "hook_type": "challenge"},
            {"option": "B", "text": "Who Is the Killer?", "hook_type": "challenge"},
            {"option": "C", "text": "Another One", "hook_type": "challenge"},
        ],
        "default_option": "A",
        "pinned_comment": "",
        "thumbnail": {
            "puzzle": 1,
            "word": "MIST",
            "setting": "fog",
            "overlay_text": "",
            "layout": "grid-left",
            "expression": "gasp",
            "bg_hue": "teal",
            "alt_bg_hue": "deep_blue",
        },
        "borrowed_from": [{"row": 1, "took": "title shape"}, {"row": 2, "took": "layout"}],
    }
    return json.dumps({**data, **changes})


def test_packaging_format_3_names_what_it_borrows():
    parsed = pack.parse_packaging(_packaging_file(remix="book/case-2"))
    assert pack.borrowed_text(parsed) == "row 1: title shape; row 2: layout; winner book/case-2"


@pytest.mark.parametrize(
    "borrowed",
    [
        [{"row": 1, "took": "x"}],
        [{"row": 1, "took": "x"}, {"row": 1, "took": "y"}],
        [{"row": 0, "took": "x"}, {"row": 2, "took": "y"}],
        [{"row": 1, "took": ""}, {"row": 2, "took": "y"}],
        [{"row": 1, "took": "x", "title": "all of it"}, {"row": 2, "took": "y"}],
    ],
)
def test_a_bad_borrow_list_is_refused(borrowed):
    with pytest.raises(PackError):
        pack.parse_packaging(_packaging_file(borrowed_from=borrowed))


def test_a_packaging_log_from_before_the_new_columns_still_reads():
    older = [name for name in pack.LOG_COLUMNS if name not in pack.NEW_LOG_COLUMNS]
    text = ",".join(older) + "\n" + ",".join("x" for _ in older) + "\n"
    (row,) = pack.parse_log(text)
    assert row["borrowed_from"] == "" and row["winner"] == ""


def test_a_packaging_log_from_before_the_title_columns_still_reads():
    newest = pack.LOG_GENERATIONS[-1]
    older = [name for name in pack.LOG_COLUMNS if name not in newest]
    text = ",".join(older) + "\n" + ",".join("x" for _ in older) + "\n"
    (row,) = pack.parse_log(text)
    assert row["winner"] == "x" and row["difficulty_word"] == "" and row["elite_tag"] == ""


def test_the_stored_swipe_file_reads():
    stored = Path(__file__).parents[1] / "metadata" / "outlier-swipe.csv"
    assert len(parse_swipe(stored.read_text(encoding="utf-8"))) >= 26
