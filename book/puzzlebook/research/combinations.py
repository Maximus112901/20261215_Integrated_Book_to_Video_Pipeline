"""Find and score keyword combinations among stored snapshots (ADR 0014 amendment). Pure.

A keyword C is a combination of A and B when A and B are each a strict part of C's words and
neither contains the other: "murder mystery" + "word search" -> "cozy murder mystery word search".
Nothing is stored for this; it is read off the keywords. The score is an owner heuristic like the
single-niche one: it ranks combinations against each other and predicts no sales.
"""

from dataclasses import dataclass

from puzzlebook.config import ResearchRules
from puzzlebook.research.scoring import score_snapshot
from puzzlebook.research.snapshot import Snapshot, keyword_key


@dataclass(frozen=True)
class ComboScore:
    """Each signal runs 0 to 1, higher meaning a better combination to make; None if unreadable."""

    parent_proof: float | None  # the weaker parent's demand: both topics must already sell
    combo_gap: float | None  # the combination's competition score: how open the shelf is
    combo_traction: float | None  # the combination's demand: high means it already sells
    total: float | None
    # The combination's result count over the smaller parent's. Shown, never scored.
    crowding: float | None
    # The combination's own opening (page 1 ranks well on few reviews). Shown, not scored here.
    combo_opening: float | None = None


@dataclass(frozen=True)
class Combination:
    parent_a: Snapshot
    parent_b: Snapshot
    combo: Snapshot
    score: ComboScore


def _words(keyword: str) -> frozenset[str]:
    return frozenset(keyword_key(keyword).split())


def find_combinations(snapshots: list[Snapshot]) -> list[tuple[Snapshot, Snapshot, Snapshot]]:
    """Every (parent A, parent B, combination C) among the snapshots, in a stable order."""
    ordered = sorted(snapshots, key=lambda snapshot: keyword_key(snapshot.keyword))
    triples = []
    for combo in ordered:
        combo_words = _words(combo.keyword)
        parts = [
            snapshot
            for snapshot in ordered
            if _words(snapshot.keyword) < combo_words  # a strict subset, so never C itself
        ]
        for i, first in enumerate(parts):
            for second in parts[i + 1 :]:
                first_words, second_words = _words(first.keyword), _words(second.keyword)
                if first_words <= second_words or second_words <= first_words:
                    continue  # nested parents: one is only a narrower form of the other
                triples.append((first, second, combo))
    return triples


def _crowding(parent_a: Snapshot, parent_b: Snapshot, combo: Snapshot) -> float | None:
    counts = [parent_a.result_count, parent_b.result_count]
    if combo.result_count is None or any(count is None for count in counts):
        return None
    smaller = min(counts)
    return combo.result_count / smaller if smaller else None


def score_combination(
    parent_a: Snapshot, parent_b: Snapshot, combo: Snapshot, rules: ResearchRules
) -> ComboScore:
    score_a, score_b, score_c = (
        score_snapshot(snapshot, rules) for snapshot in (parent_a, parent_b, combo)
    )
    parent_demand = [score.demand for score in (score_a, score_b)]
    signals = {
        "parent_proof": None if None in parent_demand else min(parent_demand),
        "combo_gap": score_c.competition,
        "combo_traction": score_c.demand,
    }
    weights = {
        "parent_proof": rules.weight_parent_proof,
        "combo_gap": rules.weight_combo_gap,
        "combo_traction": rules.weight_combo_traction,
    }
    used = {name: weights[name] for name, value in signals.items() if value is not None}
    weight_total = sum(used.values())
    total = (
        sum(signals[name] * weight for name, weight in used.items()) / weight_total
        if weight_total > 0
        else None
    )
    return ComboScore(
        **signals,
        total=total,
        crowding=_crowding(parent_a, parent_b, combo),
        combo_opening=score_c.opening,
    )


def ranked_combinations(snapshots: list[Snapshot], rules: ResearchRules) -> list[Combination]:
    rows = [
        Combination(first, second, combo, score_combination(first, second, combo, rules))
        for first, second, combo in find_combinations(snapshots)
    ]
    # Unscored last; ties fall back to the keywords so the order is stable.
    return sorted(
        rows,
        key=lambda row: (
            row.score.total is None,
            -(row.score.total or 0.0),
            keyword_key(row.combo.keyword),
            keyword_key(row.parent_a.keyword),
        ),
    )


def parents_of(keyword: str, snapshots: list[Snapshot]) -> list[tuple[str, str]]:
    """The parent keyword pairs of `keyword`, for `status`; empty if it is no combination."""
    key = keyword_key(keyword)
    return [
        (first.keyword, second.keyword)
        for first, second, combo in find_combinations(snapshots)
        if keyword_key(combo.keyword) == key
    ]


__all__ = [
    "ComboScore",
    "Combination",
    "find_combinations",
    "parents_of",
    "ranked_combinations",
    "score_combination",
]
