"""Format 6: a null link, the index of held cases, and frozen packs (ADR 0002 and 0005)."""

import json

import pytest
from pack_contract.book_files import parse_book_files
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack, unexpected_warnings
from pack_data import PACKS, SIZES, case_pack, folder, text_of


def load(files):
    return parse_book_files(files, video_grid_sizes=SIZES)


def test_the_writers_fixtures_parse_with_only_the_known_warning():
    small = parse_pack(
        (PACKS / "small_v6.video_pack.json").read_text(encoding="utf-8"), video_grid_sizes=SIZES
    )
    story = parse_pack(
        (PACKS / "story_v6.video_pack.json").read_text(encoding="utf-8"), video_grid_sizes=SIZES
    )
    assert (small.format_version, story.format_version) == (6, 6)
    assert unexpected_warnings(small) == []
    # The fixture holds a figure whose name is no suspect, as a real figure may be (no screen asks).
    assert unexpected_warnings(story) == [
        "$.assets.characters: 'Cook' is not a suspect of the case"
    ]


def test_a_null_link_is_read_from_format_6_only():
    data = json.loads((PACKS / "small_v6.video_pack.json").read_text(encoding="utf-8"))
    data["book"]["amazon_url"] = None
    assert parse_pack(text_of(data), video_grid_sizes=SIZES).amazon_url == ""
    data["format_version"] = 5
    with pytest.raises(PackError, match="amazon_url"):
        parse_pack(text_of(data), video_grid_sizes=SIZES)


def test_a_link_that_is_not_amazons_is_still_refused_in_format_6():
    data = json.loads((PACKS / "small_v6.video_pack.json").read_text(encoding="utf-8"))
    data["book"]["amazon_url"] = "https://example.com/dp/B000000000"
    with pytest.raises(PackError, match="amazon_url"):
        parse_pack(text_of(data), video_grid_sizes=SIZES)


def test_an_unknown_key_is_a_warning_that_a_writer_must_not_produce():
    data = json.loads((PACKS / "story_v6.video_pack.json").read_text(encoding="utf-8"))
    data["book"]["invented"] = 1
    book = parse_pack(text_of(data), video_grid_sizes=SIZES)
    assert any("invented" in warning for warning in unexpected_warnings(book))


def test_new_packs_with_an_empty_index_load_as_before():
    book = load(folder(fresh=(1, 2, 3)))
    assert book.filmed == (1, 2, 3) and book.held_cases == ()


def test_a_held_case_with_no_pack_is_accepted():
    # Three cases are marked for video, and the third failed a check, so it has no pack.
    files = folder(fresh=(1, 2), held=(3,))
    book = load(files)
    assert book.filmed == (1, 2) and book.held_cases == (3,)


def test_a_marked_case_that_is_neither_new_nor_held_is_refused():
    with pytest.raises(PackError, match="3 cases are marked video, but 2 are here or held"):
        load(folder(fresh=(1, 2)))


def test_a_frozen_pack_from_an_older_export_does_not_block_the_import():
    book = load(folder(fresh=(2, 3), older=(1,)))
    assert book.held_cases == (1,)
    assert book.filmed == (1, 2, 3)
    # The values of the book come from the new packs, not from the frozen one.
    assert book.title == "Story Fixture" and book.format_version == 6
    assert book.amazon_url == "https://www.amazon.com/dp/B000000000"
    assert any("case 1 is held back" in warning for warning in book.warnings)


def test_a_frozen_pack_still_must_be_of_the_same_book():
    files = folder(fresh=(2, 3), older=(1,))
    data = json.loads(files["video_pack/case-001.json"])
    data["book"]["slug"] = "another_book"
    files["video_pack/case-001.json"] = text_of(data)
    with pytest.raises(PackError, match="another book"):
        load(files)


def test_a_new_pack_of_another_export_is_still_refused():
    files = folder(fresh=(1, 2))
    files["video_pack/index.json"] = text_of({"format_version": 6, "held_cases": [3]})
    data = json.loads(files["video_pack/case-002.json"])
    data["export"]["interior_sha256"] = "0" * 64
    files["video_pack/case-002.json"] = text_of(data)
    with pytest.raises(PackError, match="export"):
        load(files)


def test_a_frozen_case_alone_stands_for_the_book():
    files = folder(fresh=(), older=(1, 2, 3))
    assert load(files).held_cases == (1, 2, 3)


def test_a_new_pack_beside_an_index_must_be_format_6():
    files = folder(fresh=(1, 2, 3))
    data = json.loads(files["video_pack/case-002.json"])
    data["format_version"] = 5
    files["video_pack/case-002.json"] = text_of(data)
    with pytest.raises(PackError, match="must be format 6"):
        load(files)


def test_a_format_6_folder_needs_its_index():
    files = folder(fresh=(1, 2, 3))
    del files["video_pack/index.json"]
    with pytest.raises(PackError, match="needs its index.json"):
        load(files)


def test_older_formats_need_no_index():
    # Formats 2 to 5 are read as before, with every pack new.
    data = case_pack(1, mystery_count=1, marked=1)
    data["format_version"] = 5
    data["book"]["amazon_url"] = "https://www.amazon.com/dp/B000000000"
    assert load({"video_pack/case-001.json": text_of(data)}).filmed == (1,)


@pytest.mark.parametrize(
    ("index", "message"),
    [
        ({"format_version": 5, "held_cases": []}, "unsupported version"),
        ({"format_version": 6, "held_cases": [3, 2]}, "sorted"),
        ({"format_version": 6, "held_cases": [2, 2]}, "sorted"),
        ({"format_version": 6, "held_cases": [0]}, "held_cases"),
        ({"format_version": 6, "held_cases": [], "extra": 1}, "unknown key"),
        ({"format_version": 6}, "held_cases"),
    ],
)
def test_a_bad_index_is_refused(index, message):
    files = folder(fresh=(1, 2, 3))
    files["video_pack/index.json"] = text_of(index)
    with pytest.raises(PackError, match=message):
        load(files)


def test_a_held_case_beyond_the_book_is_refused():
    files = folder(fresh=(1, 2, 3))
    files["video_pack/index.json"] = text_of({"format_version": 6, "held_cases": [9]})
    with pytest.raises(PackError, match="the book has 4 cases"):
        load(files)


def test_two_packs_for_one_case_are_refused():
    files = folder(fresh=(1, 2, 3))
    files["video_pack/case-004.json"] = files["video_pack/case-001.json"]
    with pytest.raises(PackError, match="two packs"):
        load(files)
