"""Warns when a book is close to one already submitted (ADR 0018, FR-62).

A warning only: nothing here refuses an action, and there is no setting that turns it off.
Only submitted books are compared, so two near-identical drafts are not flagged against each
other before one of them is submitted.
"""

from dataclasses import dataclass

from sqlmodel import Session, select

from puzzlebook.compliance.publishing import latest_events
from puzzlebook.config import SimilarityRules
from puzzlebook.content.store import fold_name, saved_items
from puzzlebook.content.wordlists import to_entry
from puzzlebook.core.models import Book, ContentItem


@dataclass(frozen=True)
class Match:
    slug: str
    title: str
    same_theme: bool
    words_close: bool
    jaccard: float  # |A and B| / |A or B|, Broder's resemblance
    containment: float  # |A and B| / |A|: how much of this book's vocabulary the other holds


def word_set(items: list[ContentItem]) -> set[str]:
    """Every word of every saved list in its grid form, so 'Candy Cane' and 'CANDYCANE' agree."""
    return {to_entry(word).grid for item in items for word in item.value}


def compare(
    theme: str,
    words: set[str],
    other: Book,
    other_words: set[str],
    rules: SimilarityRules,
) -> Match | None:
    """None when the two books are not close. A book with no words is judged on theme alone."""
    shared = len(words & other_words)
    union = len(words | other_words)
    jaccard = shared / union if union else 0.0
    containment = shared / len(words) if words else 0.0
    same_theme = fold_name(theme) == fold_name(other.theme)
    words_close = max(jaccard, containment) >= rules.word_overlap
    if not (same_theme or words_close):
        return None
    return Match(other.slug, other.title, same_theme, words_close, jaccard, containment)


def similarity_warnings(session: Session, book: Book, rules: SimilarityRules) -> list[Match]:
    """Matches against every other submitted book, in slug order."""
    submitted = {book_id for book_id, _format in latest_events(session)} - {book.id}
    if not submitted:
        return []
    others = session.exec(select(Book).where(Book.id.in_(submitted)).order_by(Book.slug)).all()
    words = word_set(saved_items(session, book.id))
    matches = (
        compare(book.theme, words, other, word_set(saved_items(session, other.id)), rules)
        for other in others
    )
    return [match for match in matches if match is not None]
