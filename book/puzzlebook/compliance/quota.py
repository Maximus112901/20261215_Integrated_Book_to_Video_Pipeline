"""KDP's weekly title limit, as pure functions of dates and config (ADR 0017).

Nothing here reads the database or the clock; the caller passes both. The window is the week
that starts at the configured weekday and hour in UTC. A publication is placed by its UTC date at
00:00, which matches KDP's stated reset (Sunday 00:00 UTC). A config with a reset hour above 0
would put a date's first hours in the earlier window; KDP states hour 0, so that is not handled.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from puzzlebook.config import QuotaRules

WEEK = timedelta(days=7)


@dataclass(frozen=True)
class Publication:
    """One book's record in force for one format."""

    book_id: int
    format: str
    published_on: date


def _utc(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        raise ValueError("A moment must carry a time zone; pass UTC or a zone-aware time")
    return moment.astimezone(UTC)


def window_start(moment: datetime, rules: QuotaRules) -> datetime:
    """The latest reset at or before `moment`, in UTC."""
    moment = _utc(moment)
    days_back = (moment.weekday() - rules.reset_weekday) % 7
    start = (moment - timedelta(days=days_back)).replace(
        hour=rules.reset_hour_utc, minute=0, second=0, microsecond=0
    )
    return start if start <= moment else start - WEEK


def next_reset(moment: datetime, rules: QuotaRules) -> datetime:
    return window_start(moment, rules) + WEEK


def _window_of(day: date, rules: QuotaRules) -> datetime:
    return window_start(datetime(day.year, day.month, day.day, tzinfo=UTC), rules)


def slots_used(
    publications: Iterable[Publication],
    format: str,
    moment: datetime,
    rules: QuotaRules,
    *,
    except_book_id: int | None = None,
) -> int:
    """Distinct books in `format` whose date falls in the window holding `moment`.

    `except_book_id` leaves one book out, so moving or re-recording a book is not counted twice."""
    window = window_start(moment, rules)
    books = {
        publication.book_id
        for publication in publications
        if publication.format == format
        and publication.book_id != except_book_id
        and _window_of(publication.published_on, rules) == window
    }
    return len(books)


def slots_left(
    publications: Iterable[Publication],
    format: str,
    moment: datetime,
    rules: QuotaRules,
    *,
    except_book_id: int | None = None,
) -> int:
    used = slots_used(publications, format, moment, rules, except_book_id=except_book_id)
    return max(rules.per_format_per_week - used, 0)
