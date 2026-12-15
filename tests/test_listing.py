import pytest

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.core.story_shape import StoryMystery, StoryShape
from puzzlebook.listing import (
    ListingInputs,
    build_listing,
    render_categories,
    render_listing_md,
    render_print_setup,
)
from tests.demo_words import word_lists

RULES = load_config().kdp.listing


def _book(title="Winter Camping Word Search", puzzles=3) -> BookSpec:
    return BookSpec(
        title=title,
        author="A",
        seed=1,
        page_count=90,
        params={"size": 15},
        puzzles=[PuzzleContent(subtheme=f"Set {n}", words=["X"]) for n in range(1, puzzles + 1)],
    )


def _inputs(**changes) -> ListingInputs:
    values = {"keyword": "Camping", "related": ["Hiking", "Campfire"], "backend": []}
    return ListingInputs(**{**values, **changes})


def _no_acme(entry):
    return "is on the trademark list" if entry.grid == "ACME" else None


def _build(book=None, inputs=None, screens=(_no_acme,)):
    return build_listing(book or _book(), 15, inputs or _inputs(), RULES, list(screens))


def test_counts_in_the_description_and_subtitle_come_from_the_book():
    listing = _build(_book(puzzles=4))
    assert "<b>4 word search puzzles</b>, each on a <b>15 x 15 grid</b>" in listing.description
    assert "<li><b>90 pages</b></li>" in listing.description
    assert listing.subtitle.startswith("4 Camping Word Search Puzzles for Adults")
    assert listing.subtitle.endswith("Solutions Included")
    assert "Hiking and Campfire" in listing.subtitle


def _story_book(mysteries=2, puzzles_each=2) -> BookSpec:
    ports = ["Lisbon", "Kotor", "Bergen"]
    shape = StoryShape(
        mysteries=[
            StoryMystery(
                port=ports[number],
                suspects=["A"],
                places=["B"],
                items=["C"],
                hints=["n", "s", "a"],
                first_puzzle=number * puzzles_each,
                puzzle_count=puzzles_each,
            )
            for number in range(mysteries)
        ],
        boxes=[(1, 1)] * (mysteries * puzzles_each),
        phrase="P",
        confession="C",
    )
    return _book(puzzles=mysteries * puzzles_each).model_copy(update={"story": shape})


def test_story_listing_counts_come_from_the_story_and_names_the_ports():
    listing = _build(_story_book(mysteries=3, puzzles_each=2))
    assert "6 Camping Word Search Puzzles for Adults in 3 Mysteries, Featuring" in listing.subtitle
    assert "<b>3 mysteries</b> through <b>6 word search puzzles</b>" in listing.description
    assert "<p><b>PORTS OF CALL:</b></p><ul><li>Lisbon</li><li>Kotor</li><li>Bergen</li></ul>" in (
        listing.description
    )
    assert "detective puzzles" in listing.keywords


def test_story_listing_uses_the_packs_own_settings_lead_in():
    book = _story_book(mysteries=3, puzzles_each=2)
    wording = book.story.wording.model_copy(update={"listing_settings": "Eras"})
    book = book.model_copy(update={"story": book.story.model_copy(update={"wording": wording})})
    assert "<b>ERAS:</b>" in _build(book).description


def test_plain_listing_has_no_story_wording():
    listing = _build()
    assert "Mysteries" not in listing.subtitle and "mystery" not in listing.description.lower()
    assert "detective puzzles" not in listing.keywords


def test_story_subtitle_still_obeys_the_length_limit():
    long_inputs = _inputs(related=["A" * RULES.title_subtitle_max_chars, "Hiking"])
    with pytest.raises(ValueError, match="Title plus subtitle"):
        _build(_story_book(), long_inputs)


def test_keywords_put_the_owner_first_fill_to_seven_and_never_repeat():
    listing = _build(inputs=_inputs(backend=["Camp Fun", "camping word search"]))
    assert listing.keywords[0] == "Camp Fun"
    assert len(listing.keywords) == RULES.keyword_count
    assert len({phrase.casefold() for phrase in listing.keywords}) == len(listing.keywords)


def test_subtitle_is_title_case_keeping_acronyms_and_minor_words():
    listing = _build(
        _book(title="camping word search"),
        _inputs(keyword="camping", related=["USA trails", "the campfire"]),
    )
    assert listing.subtitle == (
        "3 Camping Word Search Puzzles for Adults Featuring USA Trails and the Campfire, "
        "Solutions Included"
    )


@pytest.mark.parametrize(
    "keyword, said",
    [
        ("camping word search", "Camping Word Search Puzzles for Adults"),
        ("Camping Word-Search Puzzle Book", "Camping Word Search Puzzles for Adults"),
        ("word search for adults", "Word Search Puzzles for Adults"),
    ],
)
def test_a_keyword_that_says_word_search_is_not_repeated(keyword, said):
    listing = _build(_book(title=keyword), _inputs(keyword=keyword))
    assert listing.subtitle.startswith(f"3 {said} Featuring")
    assert f"<p><b>3 {said.upper().removesuffix(' FOR ADULTS')}" in listing.description
    assert listing.description.upper().count("WORD SEARCH WORD SEARCH") == 0


@pytest.mark.parametrize(
    "inputs, message",
    [
        (_inputs(keyword="Fishing"), "does not contain the keyword"),
        (_inputs(related=["Hiking"]), "exactly 2"),
        (_inputs(backend=["Acme tent"]), "trademark"),
        (_inputs(keyword="Acme"), "trademark"),
        (_inputs(related=["Acme", "Hiking"]), "trademark"),
        (_inputs(backend=[str(n) for n in range(8)]), "up to 7"),
    ],
)
def test_bad_inputs_are_refused_with_the_reason(inputs, message):
    book = _book("Acme Camping Word Search") if inputs.keyword == "Acme" else _book()
    with pytest.raises(ValueError, match=message):
        _build(book, inputs)


def test_title_and_subtitle_over_the_kdp_limit_are_refused():
    with pytest.raises(ValueError, match="KDP allows"):
        _build(_book(title="Camping " + "x" * 190))


def test_a_trademark_in_a_suggestion_is_dropped_not_shown():
    book = _book()
    book.puzzles[0] = PuzzleContent(subtheme="Acme", words=["X"])
    assert not any("acme" in phrase.casefold() for phrase in _build(book).keywords)


def test_markdown_shows_numbered_keywords():
    text = render_listing_md(_build())
    assert "## Keywords\n1. " in text
    assert "no chatbot" in text


def test_print_setup_section_matches_the_config_and_page_count():
    setup = render_print_setup(load_config(), 98, "Pen Name")
    text = render_listing_md(_build(), setup)
    assert "| Trim size | 6 x 9 in (15.24 x 22.86 cm) |" in text
    assert "interior pages are 6.125 x 9.25 in" in text
    assert "| Paper | White |" in text
    # 12 in of trim + 98 pages x 0.002252 in + 2 x 0.125 in of bleed (same as the exported PDF).
    assert "| Full cover | 12.471 x 9.250 in, spine 0.221 in |" in text
    assert 'the cover prints "Pen Name"' in text


def test_categories_section_lists_puzzle_shelves_and_warns_off_fiction():
    plain = render_categories(load_config().kdp.listing, story=False)
    story = render_categories(load_config().kdp.listing, story=True)
    assert "KDP asks for 3." in plain
    for text in (plain, story):
        assert "Puzzles & Games > Word Search" in text
        assert "Do not pick genre fiction" in text
    assert "not a novel" in story and "not a novel" not in plain


def test_a_listing_without_print_setup_is_unchanged():
    assert "KDP print settings" not in render_listing_md(_build())


def test_cli_prints_a_listing_and_refuses_a_missing_keyword_in_the_title(tmp_path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    new = ["new-book", "--slug", "camp", "--author", "A", "--theme", "Camping", "--seed", "1"]
    assert main([*db, *new, "--title", "Camping Word Search", "--puzzles", "16"]) == 0
    words = ",".join(word_lists(1)[0])
    main([*db, "type-list", "--book", "camp", "--subtheme", "Set", "--words", words])
    command = [*db, "listing", "--book", "camp", "--related", "Hiking", "--related", "Fire"]
    assert main([*command, "--keyword", "Camping"]) == 0
    assert "## Description" in capsys.readouterr().out
    assert main([*command, "--keyword", "Fishing"]) == 1
    assert "does not contain" in capsys.readouterr().err


def test_a_suggested_keyword_never_repeats_a_title_word_but_the_owners_own_may():
    listing = _build(inputs=_inputs(backend=["Camping tips"]))
    assert "Camping tips" in listing.keywords
    title_words = {"winter", "camping", "word", "search"}
    for phrase in listing.keywords[1:]:
        assert not title_words & {word.casefold() for word in phrase.split()}, phrase


def test_an_empty_audience_leaves_it_out_of_the_subtitle():
    assert "for Adults" not in _build(inputs=_inputs(audience="")).subtitle
