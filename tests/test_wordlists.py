from pathlib import Path

from puzzlebook.config import DEFAULT_CONFIG_PATH, load_config
from puzzlebook.content import (
    load_profanity_screen,
    load_trademark_screen,
    to_entry,
    validate_book_lists,
    validate_puzzle_list,
)
from puzzlebook.puzzles.base import ContentSpec

SPEC = ContentSpec(kind="words", per_puzzle=3, min_len=4, max_len=12)


def entries(*words):
    return [to_entry(word) for word in words]


def test_multi_word_entry_keeps_display_and_grid_forms():
    entry = to_entry(" candy-cane ")
    assert (entry.display, entry.grid) == ("CANDY-CANE", "CANDYCANE")
    assert validate_puzzle_list(entries("candy cane", "tent", "lake"), SPEC, 15) == []


def test_puzzle_list_reports_every_problem():
    errors = validate_puzzle_list(entries("tent", "tent", "ab", "r2d2", "x" * 13), SPEC, 12)
    text = "\n".join(errors)
    assert "expected 3 words, got 5" in text
    assert "'AB': 2 letters" in text
    assert "'R2D2': letters A-Z only" in text
    assert "13 letters, needs 4-12" in text  # also capped by the 12-cell grid
    assert "'TENT' appears 2 times" in text


def test_word_longer_than_grid_is_rejected_even_if_spec_allows_it():
    errors = validate_puzzle_list(entries("tent", "lake", "mountain"), SPEC, 7)
    assert any("'MOUNTAIN'" in error and "4-7" in error for error in errors)


def test_repeat_cap_allows_the_limit_and_rejects_one_over():
    lists = [entries("tent", "lake", "moss"), entries("tent", "fern", "owl!")[:2] + entries("deer")]
    assert validate_book_lists(lists, SPEC, 15, max_word_repeats=2) == []
    lists.append(entries("tent", "rope", "boot"))
    errors = validate_book_lists(lists, SPEC, 15, max_word_repeats=2)
    assert errors == ["'TENT' is in 3 puzzles; the limit is 2"]


def test_book_errors_name_the_puzzle():
    errors = validate_book_lists([entries("tent", "lake", "moss"), entries("ab")], SPEC, 15, 2)
    assert any(error.startswith("puzzle 2:") for error in errors)


def test_trademark_screen_matches_whole_words_only(tmp_path: Path):
    blocklist = tmp_path / "marks.txt"
    blocklist.write_text("# comment\nCoca Cola\n\nLEGO\n", encoding="utf-8")
    screen = load_trademark_screen(blocklist)
    assert validate_puzzle_list(entries("coca cola", "lego", "legos"), SPEC, 15, [screen]) == [
        "'COCA COLA': is on the trademark list",
        "'LEGO': is on the trademark list",
    ]


def test_shipped_trademark_file_loads_from_config():
    config = load_config()
    screen = load_trademark_screen(DEFAULT_CONFIG_PATH.parent / config.content.trademark_file)
    assert screen(to_entry("LEGO")) and screen(to_entry("CAMPFIRE")) is None


def test_profanity_screen_checks_words_and_whole_words_only(tmp_path: Path):
    owner_file = tmp_path / "profanity.txt"
    owner_file.write_text("# owner\nsnickerdoodle\n-hell\n", encoding="utf-8")
    screen = load_profanity_screen(owner_file)
    flagged = ["poop", "snickerdoodle", "big poop", "big-poop"]
    assert all(screen(to_entry(word)) for word in flagged)  # library, owner extra, each phrase word
    assert not any(screen(to_entry(word)) for word in ["hell", "class", "assume", "campfire"])


def test_shipped_profanity_file_loads_from_config():
    config = load_config()
    screen = load_profanity_screen(DEFAULT_CONFIG_PATH.parent / config.content.profanity_file)
    assert screen(to_entry("poop")) and screen(to_entry("CAMPFIRE")) is None
