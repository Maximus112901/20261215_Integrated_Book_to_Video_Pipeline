"""Records that the owner submitted a book to KDP, and counts the weekly slots (ADR 0017).

The app cannot see KDP, so a record is the owner's word. The quota check is never bypassed:
there is no override, and a past date is held to the limit of its own week.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlmodel import Session, select

from puzzlebook.compliance.quota import Publication, next_reset, slots_left, slots_used
from puzzlebook.config import QuotaRules
from puzzlebook.core.models import Book, PublishEvent

# KDP's ASIN for a paperback is its 10-character ISBN-10 form, digits and capital letters.
ASIN_PATTERN = re.compile(r"[A-Z0-9]{10}")


class QuotaFull(ValueError):
    """No slot is left in the week that holds the date."""


def latest_events(session: Session) -> dict[tuple[int, str], PublishEvent]:
    """The row in force for each (book, format); a correction is a newer row."""
    events = session.exec(select(PublishEvent).order_by(PublishEvent.id)).all()
    return {(event.book_id, event.format): event for event in events}


def publications(session: Session) -> list[Publication]:
    return [
        Publication(event.book_id, event.format, event.published_on)
        for event in latest_events(session).values()
    ]


def latest_publish(session: Session, book_id: int, format: str) -> PublishEvent | None:
    return latest_events(session).get((book_id, format))


@dataclass(frozen=True)
class PublishState:
    """What `status` and the book page say about a book's slot, from one place."""

    format: str
    event: PublishEvent | None  # None: not recorded as submitted
    used: int  # slots taken this week, by any book
    limit: int
    reset: datetime  # when this week's count starts again, UTC

    @property
    def blocked(self) -> bool:
        return self.event is None and self.used >= self.limit


def publish_state(
    session: Session, book: Book, rules: QuotaRules, now: datetime | None = None
) -> PublishState:
    now = now or datetime.now(UTC)
    format = rules.formats[0]  # one format today; the limit is still counted per format
    used = slots_used(publications(session), format, now, rules)
    return PublishState(
        format=format,
        event=latest_publish(session, book.id, format),
        used=used,
        limit=rules.per_format_per_week,
        reset=next_reset(now, rules),
    )


def record_published(
    session: Session,
    book: Book,
    format: str,
    published_on: date,
    asin: str | None,
    rules: QuotaRules,
    now: datetime | None = None,
) -> PublishEvent:
    now = now or datetime.now(UTC)
    if format not in rules.formats:
        raise ValueError(f"Unknown format {format!r}; this tool tracks: {', '.join(rules.formats)}")
    if published_on > now.astimezone(UTC).date():
        raise ValueError(f"{published_on} is in the future (UTC); record it once it has happened")
    if asin is not None:
        asin = asin.strip().upper()
        if not ASIN_PATTERN.fullmatch(asin):
            raise ValueError(f"{asin!r} is not an ASIN (10 letters and digits)")
    moment = datetime(published_on.year, published_on.month, published_on.day, tzinfo=UTC)
    current = publications(session)
    # Leave this book out: re-recording it (to add the ASIN, or fix the date) is not a second slot.
    if slots_left(current, format, moment, rules, except_book_id=book.id) == 0:
        raise QuotaFull(
            f"No {format} slot left in the week of {published_on} "
            f"({rules.per_format_per_week} per format per week; "
            f"resets {next_reset(moment, rules):%Y-%m-%d %H:%M} UTC)"
        )
    earlier = latest_publish(session, book.id, format)
    if asin is None and earlier is not None:
        asin = earlier.asin  # a re-record without an ASIN must not lose the one already stored
    event = PublishEvent(book_id=book.id, format=format, published_on=published_on, asin=asin)
    session.add(event)
    session.commit()
    return event
