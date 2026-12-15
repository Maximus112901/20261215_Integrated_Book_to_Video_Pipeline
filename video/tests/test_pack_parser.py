import copy
import json
import re
from pathlib import Path

import pytest

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.book import attribution_badge
from kdp_longform.domain.errors import PackError, PackErrors

FIXTURE = Path(__file__).parent / "fixtures" / "pack" / "video_pack.json"
SIZES = frozenset({12, 13, 15, 17})


def load_fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def parse(data) -> object:
    return parse_pack(json.dumps(data), video_grid_sizes=SIZES)


def test_valid_pack_maps_grid_words_to_display_words():
    book = parse(load_fixture())
    placement = book.puzzles[0].grids[0].placements[1]
    assert (placement.word, placement.display) == ("OLDMAN", "OLD MAN")
    assert attribution_badge(book) == "From: Synthetic Demo Book on Amazon"


def test_valid_pack_covers_diagonal_and_upward_words():
    grid = parse(load_fixture()).puzzles[0].grids[0]
    by_word = {item.word: item for item in grid.placements}
    assert by_word["BIRD"].cells() == [(2, 0), (3, 1), (4, 2), (5, 3)]
    assert by_word["DOG"].cells() == [(5, 5), (4, 5), (3, 5)]


def test_placement_may_end_on_the_last_cell():
    data = load_fixture()
    data["puzzles"][0]["grids"][0]["placements"][1]["col"] = 0  # OLDMAN fills row 1 to col 5
    assert parse(data).puzzles[0].grids[0].placements[1].cells()[-1] == (1, 5)


def mutate(change):
    def apply(data):
        change(data)
        return data

    return apply


def first_grid(data):
    return data["puzzles"][0]["grids"][0]


def first_placement(data):
    return first_grid(data)["placements"][0]


def set_key(target, key, value):
    def change(data):
        target(data)[key] = value

    return change


def drop_key(target, key):
    def change(data):
        del target(data)[key]

    return change


def move_placement(data):
    first_placement(data)["col"] = 5  # CAT would run off the right edge


def wrong_letters(data):
    first_grid(data)["rows"][0] = "DATXXX"


def lowercase_word(data):
    first_placement(data)["word"] = "cat"


def swap_video_size(data):
    data["puzzles"][0]["grids"][1]["size"] = 10
    data["puzzles"][0]["grids"][1]["rows"] = ["X" * 10] * 10


def two_print_grids(data):
    data["puzzles"][0]["grids"][1]["source"] = "print"
    data["puzzles"][0]["grids"][1]["size"] = 6
    data["puzzles"][0]["grids"][1]["rows"] = first_grid(data)["rows"]


def duplicate_grid_id(data):
    data["puzzles"][1]["grids"][0]["grid_id"] = "p1-print"


def short_row(data):
    first_grid(data)["rows"][2] = "XXX"


def digit_in_row(data):
    first_grid(data)["rows"][5] = "XXXXX1"


def missing_row(data):
    first_grid(data)["rows"].pop()


def duplicate_word(data):
    data["puzzles"][0]["words"].append("C AT")


def no_motion(data):
    first_placement(data)["dr"] = first_placement(data)["dc"] = 0


def root(data):
    return data


REJECTED = {
    "wrong format version": (mutate(set_key(root, "format_version", 6)), "$.format_version"),
    "missing title": (mutate(drop_key(lambda data: data["book"], "title")), "$.book.title"),
    "bad slug": (mutate(set_key(lambda data: data["book"], "slug", "../evil")), "$.book.slug"),
    "bad puzzle type": (
        mutate(set_key(lambda data: data["puzzles"][0], "type", "x")),
        "$.puzzles[0].type",
    ),
    "bad grid source": (mutate(set_key(first_grid, "source", "x")), "source"),
    "boolean as integer": (mutate(set_key(first_grid, "seed", True)), "expected an integer"),
    "string as integer": (mutate(set_key(first_placement, "row", "0")), "expected an integer"),
    "no puzzles": (mutate(set_key(root, "puzzles", [])), "at least one puzzle"),
    "placement off grid": (mutate(move_placement), "outside the grid"),
    "cells do not spell word": (mutate(wrong_letters), "cells spell"),
    "lowercase placement word": (mutate(lowercase_word), "not a word of this puzzle"),
    "unknown placement word": (mutate(set_key(first_placement, "word", "ZZZ")), "not a word"),
    "no motion": (mutate(no_motion), "must not both be 0"),
    "video size not in config": (mutate(swap_video_size), "video grid must be one of"),
    "two print grids": (mutate(two_print_grids), "exactly one print grid"),
    "duplicate grid id": (mutate(duplicate_grid_id), "duplicate grid_id"),
    "short row": (mutate(short_row), "$.puzzles[0].grids[0].rows[2]"),
    "digit in row": (mutate(digit_in_row), "letters only"),
    "missing row": (mutate(missing_row), "has 5 rows, expected 6"),
    "duplicate word": (mutate(duplicate_word), "duplicate word"),
    "absolute asset path": (
        mutate(set_key(lambda data: data["assets"]["cover_art"], "path", "C:/secret.txt")),
        "relative path",
    ),
    "parent asset path": (
        mutate(set_key(lambda data: data["assets"]["cover_art"], "path", "../secret.txt")),
        "'..'",
    ),
    "backslash asset path": (
        mutate(set_key(lambda data: data["assets"]["cover_art"], "licence", "a\\b")),
        "forward slashes",
    ),
    "bad sha256": (
        mutate(set_key(lambda data: data["assets"]["cover_art"], "sha256", "abc")),
        "sha256",
    ),
}


@pytest.mark.parametrize("name", REJECTED)
def test_invalid_pack_is_rejected_with_a_path(name):
    change, expected = REJECTED[name]
    with pytest.raises(PackError, match=re.escape(expected)):
        parse(change(copy.deepcopy(load_fixture())))


@pytest.mark.parametrize(
    "text, expected",
    [
        ("not json", "invalid JSON"),
        ("[]", "expected an object"),
        ('{"a": 1, "a": 2}', "duplicate key"),
        ('{"format_version": NaN}', "NaN"),
        ("[" * 100000, "too deeply"),
    ],
)
def test_malformed_json_is_rejected(text, expected):
    with pytest.raises(PackError, match=expected):
        parse_pack(text, video_grid_sizes=SIZES)


def test_unknown_keys_warn_and_do_not_fail():
    data = load_fixture()
    data["extra"] = 1
    data["book"]["extra"] = 1
    first_grid(data)["extra"] = 1
    first_placement(data)["extra"] = 1
    warnings = parse(data).warnings
    assert any("$: unknown key 'extra'" in text for text in warnings)
    assert any("$.book: unknown key" in text for text in warnings)
    assert any(".grids[0]: unknown key" in text for text in warnings)
    assert any(".placements[0]: unknown key" in text for text in warnings)


@pytest.mark.parametrize("version", [0, 1, 3, "2"])
def test_other_format_version_still_fails(version):
    data = load_fixture()
    data["format_version"] = version
    with pytest.raises(PackError):
        parse(data)


def test_skipped_grids_are_absent_not_an_error():
    data = load_fixture()
    skipped = {"grid_id": "p1-video-17", "size": 17, "difficulty": "hard", "reason": "no room"}
    data["skipped"] = [skipped]
    book = parse(data)
    assert book.skipped_grid_ids == ("p1-video-17",)
    assert not any("unknown key" in warning for warning in book.warnings)


def test_cover_art_is_optional():
    data = load_fixture()
    del data["assets"]["cover_art"]
    assert [asset.role for asset in parse(data).assets] == ["cover_pdf"]


def test_cover_pdf_licence_may_be_null_and_warns():
    data = load_fixture()
    data["assets"]["cover_pdf"]["licence"] = None
    book = parse(data)
    assert book.assets[0].licence_path is None
    assert any("no licence record" in warning for warning in book.warnings)
    assert not any("unknown key" in warning for warning in book.warnings)


@pytest.mark.parametrize("role", ["cover_art", "case_art"])
def test_only_the_cover_pdf_may_have_a_null_licence(role):
    data = load_fixture()
    unlicensed = {**data["assets"]["cover_art"], "licence": None}
    data["assets"][role] = [unlicensed] if role == "case_art" else unlicensed
    with pytest.raises(PackError, match=r"licence: expected a string"):
        parse(data)


@pytest.mark.parametrize("role", ["cover_pdf", "cover_art"])
def test_a_missing_licence_key_is_rejected(role):
    data = load_fixture()
    del data["assets"][role]["licence"]
    with pytest.raises(PackError, match=rf"{role}\.licence: required field is missing"):
        parse(data)


def test_grid_that_is_skipped_and_present_is_rejected():
    data = load_fixture()
    data["skipped"] = [{"grid_id": first_grid(data)["grid_id"]}]
    with pytest.raises(PackError, match="both skipped and present"):
        parse(data)


def test_errors_name_the_grid_and_are_collected():
    data = load_fixture()
    first_grid(data)["rows"][0] = "DATXXX"
    data["puzzles"][1]["grids"][0]["rows"][0] = "XXXXXX"
    with pytest.raises(PackErrors) as error_info:
        parse(data)
    errors = error_info.value.errors
    assert len(errors) == 2
    assert errors[0].grid_id == first_grid(data)["grid_id"]
    assert f"grid_id {errors[1].grid_id}" in str(error_info.value)


def test_crlf_and_unsorted_keys_warn():
    data = load_fixture()
    reversed_data = dict(reversed(list(data.items())))
    text = json.dumps(reversed_data, indent=1).replace("\n", "\r\n")
    warnings = parse_pack(text, video_grid_sizes=SIZES).warnings
    assert any("CR characters" in warning for warning in warnings)
    assert any("not sorted" in warning for warning in warnings)
