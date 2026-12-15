"""The similarity warning (ADR 0018): theme, word overlap, and which books are compared."""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError
from sqlmodel import Session

from puzzlebook.cli import main
from puzzlebook.compliance import record_published, similarity_warnings
from puzzlebook.config import SimilarityRules, load_config
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ContentItem

RULES = load_config().similarity
NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
QUOTA = load_config().kdp.quota


@pytest.fixture
def session(tmp_path):
    with Session(open_db(tmp_path / "t.db")) as session:
        yield session


def _book(session, slug: str, theme: str, *lists: list[str], submitted: bool = False) -> Book:
    book = Book(slug=slug, title=slug.title(), author="A", theme=theme, seed=1, page_count=80)
    session.add(book)
    session.commit()
    for position, words in enumerate(lists, start=1):
        session.add(
            ContentItem(
                book_id=book.id,
                position=position,
                subtheme=f"s{position}",
                subtheme_key=f"s{position}",
                value=words,
            )
        )
    session.commit()
    if submitted:
        record_published(session, book, "paperback", date(2026, 11, 20), None, QUOTA, NOW)
    return book


def test_same_theme_warns_after_folding_case_and_spaces(session):
    _book(session, "old", "Garden  Birds", ["WREN"], submitted=True)
    new = _book(session, "new", "garden birds", ["OWL"])
    [match] = similarity_warnings(session, new, RULES)
    assert match.slug == "old" and match.same_theme and not match.words_close


def test_overlap_at_the_threshold_warns_and_just_below_does_not(session):
    _book(session, "old", "Cats", ["A", "B", "C", "D"], submitted=True)
    at_threshold = _book(session, "at", "Dogs", ["A", "B", "X", "Y"])
    # shared {A, B} of 4 words: containment 0.5, Jaccard 2/6
    [match] = similarity_warnings(session, at_threshold, RULES)
    assert match.words_close and not match.same_theme and match.containment == 0.5

    below = _book(session, "below", "Fish", ["A", "X", "Y", "Z"])  # containment 0.25
    assert similarity_warnings(session, below, RULES) == []


def test_a_small_book_inside_a_large_one_warns_through_containment(session):
    _book(session, "old", "Cats", [f"W{i}" for i in range(20)], submitted=True)
    small = _book(session, "small", "Dogs", [f"W{i}" for i in range(4)])  # Jaccard 4/20
    [match] = similarity_warnings(session, small, RULES)
    assert match.containment == 1.0 and match.jaccard == pytest.approx(0.2)


def test_the_grid_form_makes_spaced_and_joined_words_the_same(session):
    _book(session, "old", "Cats", ["CANDYCANE"], submitted=True)
    new = _book(session, "new", "Dogs", ["Candy Cane"])
    assert [match.slug for match in similarity_warnings(session, new, RULES)] == ["old"]


def test_drafts_and_the_book_itself_are_not_compared(session):
    _book(session, "draft", "Cats", ["A", "B"])  # same theme and words, never submitted
    own = _book(session, "own", "Cats", ["A", "B"], submitted=True)
    assert similarity_warnings(session, own, RULES) == []


def test_a_book_with_no_words_is_judged_on_theme_alone(session):
    _book(session, "old", "Cats", ["A"], submitted=True)
    assert similarity_warnings(session, _book(session, "other", "Dogs"), RULES) == []
    [match] = similarity_warnings(session, _book(session, "same", "Cats"), RULES)
    assert match.same_theme and not match.words_close


@pytest.mark.parametrize("value", [0, -0.1, 1.5])
def test_a_bad_threshold_is_refused(value):
    with pytest.raises(ValidationError):
        SimilarityRules(word_overlap=value)


def test_status_and_mark_published_print_the_warning_through_the_cli(tmp_path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    for slug in ("a", "b"):
        new = ["new-book", "--slug", slug, "--title", "T", "--author", "A", "--theme", "Birds"]
        assert main([*db, *new, "--seed", "1"]) == 0
    capsys.readouterr()

    assert main([*db, "status", "--book", "b"]) == 0
    assert "Similarity: no submitted book is close" in capsys.readouterr().out

    mark = ["mark-published", "--format", "paperback", "--on", "2026-11-16"]
    assert main([*db, *mark, "--book", "a"]) == 0
    out = capsys.readouterr().out
    assert "Similarity: no submitted book is close" in out  # a book is not compared with itself

    assert main([*db, "status", "--book", "b"]) == 0
    assert "Similarity warning: close to submitted book a (same theme" in capsys.readouterr().out
