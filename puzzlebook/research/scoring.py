"""A deterministic score from one snapshot (ADR 0014). Pure: no database, no clock, no model.

It orders niches against each other and predicts nothing: no source links a rank, a result count or
a weight to sales, so there is no sales estimate here. Sponsored books are left out of every signal,
because a sponsored slot is an advert and not a position earned. A signal with nothing readable
behind it is None and is left out of the total, which re-weights the rest.
"""

from dataclasses import dataclass

from puzzlebook.config import ResearchRules
from puzzlebook.research.snapshot import BookSignal, Snapshot

_BSR_SCORE = {"under_10k": 1.0, "10k_to_50k": 2 / 3, "50k_to_200k": 1 / 3, "over_200k": 0.0}
# Deep review counts mean a rival is hard to catch, so fewer reviews score higher.
_REVIEW_SCORE = {"under_10": 1.0, "10_to_100": 2 / 3, "100_to_1k": 1 / 3, "over_1k": 0.0}
_NEW = {"under_6m", "6_to_12m"}
_WELL_RANKED = {"under_10k", "10k_to_50k"}
# A book that ranks well with few reviews is the "proven but still open" shape (ADR 0014,
# amendment of 2026-11-24). Our own coarse bands; no source gives these cut-offs.
_FEW_REVIEWS = {"under_10", "10_to_100"}
SIGNALS = ("demand", "competition", "recency", "cover_gap", "opening")


@dataclass(frozen=True)
class NicheScore:
    """Each signal runs 0 to 1, higher meaning a better niche to enter; None when unreadable."""

    demand: float | None
    competition: float | None
    recency: float | None
    cover_gap: float | None
    opening: float | None
    total: float | None
    organic_books: int  # books counted after the sponsored ones are dropped
    # Share of books with a readable publisher flag that are independent. Shown, never scored:
    # nothing ties it to anything.
    indie_share: float | None = None


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _result_count_score(count: int | None, edges: list[int]) -> float | None:
    if count is None:
        return None
    for position, edge in enumerate(edges):
        if count < edge:
            return 1 - position / 3
    return 0.0


def _recency(books: list[BookSignal]) -> float | None:
    """Of the books with both an age and a rank band, the share that are new and rank well."""
    # An unread rank is unknown, not poor: counting it as a miss lowered the score for reading more
    # cards. Saved ranks tend to come from the top positions, so this may read high (ADR 0014).
    known = [book for book in books if book.age_band is not None and book.bsr_band is not None]
    if not known:
        return None
    hits = [book for book in known if book.age_band in _NEW and book.bsr_band in _WELL_RANKED]
    return len(hits) / len(known)


def _cover_gap(books: list[BookSignal]) -> float | None:
    known = [book for book in books if book.cover_style is not None or book.low_effort is not None]
    if not known:
        return None
    weak = [book for book in known if book.cover_style == "ai-looking" or book.low_effort is True]
    return len(weak) / len(known)


def _opening(books: list[BookSignal]) -> float | None:
    """Of the books with both a rank and a review band, the share that rank well on few reviews."""
    known = [book for book in books if book.bsr_band is not None and book.review_band is not None]
    if not known:
        return None
    hits = [
        book for book in known if book.bsr_band in _WELL_RANKED and book.review_band in _FEW_REVIEWS
    ]
    return len(hits) / len(known)


def _indie_share(books: list[BookSignal]) -> float | None:
    known = [book for book in books if book.independent_publisher is not None]
    if not known:
        return None
    return sum(1 for book in known if book.independent_publisher) / len(known)


def _competition(
    count_score: float | None, depth: float | None, count_share: float
) -> float | None:
    # An unreadable half leaves the other half standing alone, as before the share was a setting.
    if count_score is None or depth is None:
        return count_score if depth is None else depth
    return count_share * count_score + (1 - count_share) * depth


def score_snapshot(snapshot: Snapshot, rules: ResearchRules) -> NicheScore:
    books = [book for book in snapshot.books if book.sponsored is not True]
    demand = _mean([_BSR_SCORE[book.bsr_band] for book in books if book.bsr_band])
    depth = _mean([_REVIEW_SCORE[book.review_band] for book in books if book.review_band])
    count_score = _result_count_score(snapshot.result_count, rules.result_count_edges)
    competition = _competition(count_score, depth, rules.result_count_share)
    signals = {
        "demand": demand,
        "competition": competition,
        "recency": _recency(books),
        "cover_gap": _cover_gap(books),
        "opening": _opening(books),
    }
    weights = {
        "demand": rules.weight_demand,
        "competition": rules.weight_competition,
        "recency": rules.weight_recency,
        "cover_gap": rules.weight_cover_gap,
        "opening": rules.weight_opening,
    }
    used = {name: weights[name] for name, value in signals.items() if value is not None}
    weight_total = sum(used.values())
    total = (
        sum(signals[name] * weight for name, weight in used.items()) / weight_total
        if weight_total > 0
        else None
    )
    return NicheScore(
        **signals, total=total, organic_books=len(books), indie_share=_indie_share(books)
    )
