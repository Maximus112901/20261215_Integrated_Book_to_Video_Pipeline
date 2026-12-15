import pytest
from sqlmodel import Session

from puzzlebook.config import load_config
from puzzlebook.core.books import book_fill, create_book, resize_book, slugify, suggest_slug
from puzzlebook.core.db import open_db

GOOD = {
    "slug": "garden",
    "title": "Garden",
    "author": "A",
    "theme": "Garden",
    "seed": 1,
    "puzzles": 16,
    "solutions_per_page": 4,
    "grid_size": 15,
    "min_grid_size": 4,
}


@pytest.fixture
def session(tmp_path):
    with Session(open_db(tmp_path / "t.db")) as session:
        yield session


def test_a_valid_book_is_saved_trimmed(session):
    book = create_book(session, load_config(), **{**GOOD, "slug": " garden ", "title": " T "})
    assert (book.slug, book.title, book.page_count) == ("garden", "T", 24)


@pytest.mark.parametrize(
    "overrides",
    [
        {"slug": "../evil"},
        {"slug": "Garden_Birds"},
        {"title": " "},
        {"seed": -1},
        {"seed": 2**63},
        {"puzzles": 0},
        {"puzzles": 401},  # above the cap that stops a typo from asking for a huge book
        {"grid_size": 3},
    ],
)
def test_bad_values_are_refused_and_nothing_is_saved(session, overrides):
    with pytest.raises(ValueError):
        create_book(session, load_config(), **{**GOOD, **overrides})
    create_book(session, load_config(), **GOOD)  # the slug is still free


def test_a_taken_slug_is_refused(session):
    create_book(session, load_config(), **GOOD)
    with pytest.raises(ValueError, match="already exists"):
        create_book(session, load_config(), **GOOD)


def test_resize_refuses_below_saved_lists_and_recomputes_pages(session):
    config = load_config()
    book = create_book(session, config, **{**GOOD, "puzzles": 60})
    assert book.page_count == 80
    with pytest.raises(ValueError, match="already saved"):
        resize_book(session, config, book, puzzles=3, solutions_per_page=4, saved_lists=5)
    resize_book(session, config, book, puzzles=20, solutions_per_page=4, saved_lists=5)
    assert book.page_count == 30


def test_fill_gauge_shows_missing_lists_and_spine_text():
    fill = book_fill(80, 4, 5, load_config())
    assert (fill["capacity"], fill["missing"], fill["spine_text"]) == (60, 55, True)
    assert book_fill(24, 4, 16, load_config())["spine_text"] is False


@pytest.mark.parametrize(
    "title, slug",
    [
        ("Camping Word Search!", "camping_word_search"),
        ("Café Crème", "cafe_creme"),
        ("--A  B--", "a_b"),
        ("!!!", "book"),
        ("word " * 20, "word_" * 11 + "word"),  # cut at 60, no trailing underscore
    ],
)
def test_slugify(title, slug):
    assert slugify(title) == slug


def test_suggest_slug_skips_taken_and_reserved_names(session):
    assert suggest_slug(session, "Con") == "con_2"
    create_book(session, load_config(), **GOOD)
    assert suggest_slug(session, "Garden") == "garden_2"
    create_book(session, load_config(), **{**GOOD, "slug": "garden_2"})
    assert suggest_slug(session, "Garden") == "garden_3"
    long_title = "x" * 80
    create_book(session, load_config(), **{**GOOD, "slug": "x" * 60})
    assert suggest_slug(session, long_title) == "x" * 58 + "_2"


def test_slug_accepts_underscore_refuses_reserved_and_blank_uses_the_title(session):
    config = load_config()
    assert create_book(session, config, **{**GOOD, "slug": "my_book"}).slug == "my_book"
    with pytest.raises(ValueError, match="reserved"):
        create_book(session, config, **{**GOOD, "slug": "nul"})
    assert (
        create_book(session, config, **{**GOOD, "slug": "", "title": "Fun Book"}).slug == "fun_book"
    )
