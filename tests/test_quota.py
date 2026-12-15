"""The weekly slot count (ADR 0017): window edges, counting, and the record that uses a slot."""

from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from sqlmodel import Session

from puzzlebook.cli import main
from puzzlebook.compliance import (
    Publication,
    QuotaFull,
    publish_state,
    record_published,
    slots_left,
    window_start,
)
from puzzlebook.config import load_config
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book

RULES = load_config().kdp.quota
SATURDAY_NIGHT = datetime(2026, 11, 21, 23, 59, tzinfo=UTC)
SUNDAY_RESET = datetime(2026, 11, 22, 0, 0, tzinfo=UTC)
THIS_WEEK = datetime(2026, 11, 15, tzinfo=UTC)  # the Sunday that opened the week of 2026-11-21


def test_window_changes_exactly_at_sunday_midnight_utc():
    assert window_start(SATURDAY_NIGHT, RULES) == THIS_WEEK
    assert window_start(SUNDAY_RESET, RULES) == SUNDAY_RESET


def test_window_uses_utc_whatever_zone_the_moment_is_in():
    # 20:00 on Saturday in UTC-5 is already 01:00 Sunday UTC.
    assert window_start(
        datetime(2026, 11, 21, 20, tzinfo=timezone(timedelta(hours=-5))), RULES
    ) == (SUNDAY_RESET)
    with pytest.raises(ValueError, match="time zone"):
        window_start(datetime(2026, 11, 21, 12), RULES)


def test_only_the_same_format_and_week_count():
    books = [
        Publication(1, "paperback", date(2026, 11, 15)),  # first day of the week: counts
        Publication(2, "paperback", date(2026, 11, 14)),  # last week
        Publication(3, "hardcover", date(2026, 11, 18)),  # another format
    ]
    assert slots_left(books, "paperback", SATURDAY_NIGHT, RULES) == 1
    assert slots_left(books, "paperback", SUNDAY_RESET, RULES) == 2
    assert slots_left(books, "paperback", SATURDAY_NIGHT, RULES, except_book_id=1) == 2


@pytest.fixture
def session(tmp_path):
    with Session(open_db(tmp_path / "t.db")) as session:
        yield session


def _book(session, slug: str) -> Book:
    book = Book(slug=slug, title="T", author="A", theme="x", seed=1, page_count=80)
    session.add(book)
    session.commit()
    return book


def test_third_book_in_a_week_is_refused_and_nothing_is_stored(session):
    first, second, third = (_book(session, name) for name in ("a", "b", "c"))
    now = SATURDAY_NIGHT
    record_published(session, first, "paperback", date(2026, 11, 16), None, RULES, now)
    record_published(session, second, "paperback", date(2026, 11, 19), None, RULES, now)
    with pytest.raises(QuotaFull, match="resets 2026-11-22 00:00 UTC"):
        record_published(session, third, "paperback", date(2026, 11, 21), None, RULES, now)
    assert publish_state(session, third, RULES, now).blocked
    # The next week is free again.
    record_published(session, third, "paperback", date(2026, 11, 22), None, RULES, SUNDAY_RESET)


def test_re_recording_a_book_adds_the_asin_without_a_second_slot(session):
    book, other = _book(session, "a"), _book(session, "b")
    now = SATURDAY_NIGHT
    record_published(session, book, "paperback", date(2026, 11, 16), None, RULES, now)
    record_published(session, other, "paperback", date(2026, 11, 17), None, RULES, now)
    record_published(session, book, "paperback", date(2026, 11, 16), "b0abc12345", RULES, now)
    record_published(session, book, "paperback", date(2026, 11, 16), None, RULES, now)
    state = publish_state(session, book, RULES, now)
    assert (state.used, state.event.asin) == (2, "B0ABC12345")  # upper-cased, and kept


def test_moving_a_book_into_a_full_week_is_refused(session):
    one, two, mover = (_book(session, name) for name in ("a", "b", "c"))
    now = SATURDAY_NIGHT
    record_published(session, one, "paperback", date(2026, 11, 16), None, RULES, now)
    record_published(session, two, "paperback", date(2026, 11, 17), None, RULES, now)
    record_published(session, mover, "paperback", date(2026, 11, 10), None, RULES, now)
    with pytest.raises(QuotaFull):
        record_published(session, mover, "paperback", date(2026, 11, 18), None, RULES, now)


@pytest.mark.parametrize(
    ("format", "day", "asin", "message"),
    [
        ("ebook", date(2026, 11, 16), None, "Unknown format"),
        ("paperback", date(2026, 11, 22), None, "in the future"),
        ("paperback", date(2026, 11, 16), "12345", "not an ASIN"),
    ],
)
def test_bad_input_is_refused(session, format, day, asin, message):
    with pytest.raises(ValueError, match=message):
        record_published(session, _book(session, "a"), format, day, asin, RULES, SATURDAY_NIGHT)


def test_mark_published_and_status_through_the_cli(tmp_path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    for slug in ("a", "b", "c"):
        new = ["new-book", "--slug", slug, "--title", "T", "--author", "A", "--theme", "X"]
        assert main([*db, *new, "--seed", "1"]) == 0
    mark = ["mark-published", "--format", "paperback"]
    assert main([*db, *mark, "--book", "a", "--on", "2026-11-16", "--asin", "B0ABC12345"]) == 0
    assert main([*db, *mark, "--book", "b", "--on", "2026-11-17"]) == 0
    capsys.readouterr()

    assert main([*db, *mark, "--book", "c", "--on", "2026-11-18"]) == 1
    assert "No paperback slot left" in capsys.readouterr().err
    assert main([*db, "status", "--book", "a", "--out", str(tmp_path / "out")]) == 0
    assert "Publish: submitted 2026-11-16 (paperback, ASIN B0ABC12345)" in capsys.readouterr().out
