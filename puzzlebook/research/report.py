"""The ranked table for the owner, with the signals behind each score (ADR 0014)."""

from dataclasses import dataclass

from puzzlebook.config import ResearchRules
from puzzlebook.research.combinations import Combination
from puzzlebook.research.scoring import NicheScore, score_snapshot
from puzzlebook.research.snapshot import Snapshot

_HEADINGS = (
    "Rank",
    "Keyword",
    "Score",
    "Demand",
    "Competition",
    "Recency",
    "Cover gap",
    "Opening",
    "Indie",
    "Results",
    "Books read",
    "Captured",
)
_COMBINATION_HEADINGS = (
    "Rank",
    "Combination",
    "Parents",
    "Score",
    "Parent proof",
    "Combo gap",
    "Traction",
    "Opening",
    "Crowding",
)


@dataclass(frozen=True)
class ReportRow:
    snapshot: Snapshot
    score: NicheScore


def ranked_rows(snapshots: list[Snapshot], rules: ResearchRules) -> list[ReportRow]:
    rows = [ReportRow(snapshot, score_snapshot(snapshot, rules)) for snapshot in snapshots]
    # A niche with nothing readable goes last; ties fall back to the keyword so the order is stable.
    return sorted(
        rows,
        key=lambda row: (
            row.score.total is None,
            -(row.score.total or 0.0),
            row.snapshot.keyword.casefold(),
        ),
    )


def _number(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _combination_lines(combinations: list[Combination]) -> list[str]:
    lines = ["", "## Combinations", ""]
    if not combinations:
        return [
            *lines,
            "None found. Capture the two parent topics and the combined keyword as three",
            "keywords; a parent's words must all appear in the combined keyword.",
        ]
    lines += [
        "Parent proof is the weaker parent's demand; combo gap is how open the combined keyword",
        "looks; traction is whether it already sells (a low value means untested, not bad).",
        "Opening is the share of the combined keyword's books ranked under 50k with under 100",
        "reviews, shown and not scored. Crowding is the combined result count over the smaller",
        "parent's, shown and not scored.",
        "",
        "| " + " | ".join(_COMBINATION_HEADINGS) + " |",
        "|" + "---|" * len(_COMBINATION_HEADINGS),
    ]
    for position, row in enumerate(combinations, start=1):
        score = row.score
        crowding = "n/a" if score.crowding is None else f"{score.crowding:.1f}x"
        parents = f"{row.parent_a.keyword} + {row.parent_b.keyword}"
        cells = (
            str(position),
            _cell(row.combo.keyword),
            _cell(parents),
            _number(score.total),
            _number(score.parent_proof),
            _number(score.combo_gap),
            _number(score.combo_traction),
            _number(score.combo_opening),
            crowding,
        )
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def render_report(rows: list[ReportRow], combinations: list[Combination] | None = None) -> str:
    lines = [
        "# Niche research report",
        "",
        "Scores run 0 to 1 and only rank these niches against each other. They are an owner",
        "heuristic from counts and bands read off screenshots; no source links them to sales, so",
        "there is no sales estimate. `n/a` means nothing readable was left for that signal.",
        "Recency is the share of books with a known rank and age that are 12 months old or",
        "younger and rank under 50k. Opening is the share of books ranked under 50k with under",
        "100 reviews. Indie is the share of books from independent publishers, shown and not",
        "scored.",
        "",
    ]
    if not rows:
        return "\n".join([*lines, "No snapshots imported yet.", ""])
    lines.append("| " + " | ".join(_HEADINGS) + " |")
    lines.append("|" + "---|" * len(_HEADINGS))
    for position, row in enumerate(rows, start=1):
        snapshot, score = row.snapshot, row.score
        count = "n/a" if snapshot.result_count is None else f"{snapshot.result_count:,}"
        cells = (
            str(position),
            _cell(snapshot.keyword),
            _number(score.total),
            _number(score.demand),
            _number(score.competition),
            _number(score.recency),
            _number(score.cover_gap),
            _number(score.opening),
            _number(score.indie_share),
            count,
            str(score.organic_books),
            snapshot.captured.isoformat(),
        )
        lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "## Search suggestions seen", ""]
    for row in rows:
        phrases = ", ".join(_cell(phrase) for phrase in row.snapshot.autocomplete) or "none"
        lines.append(f"- {_cell(row.snapshot.keyword)}: {phrases}")
    if combinations is not None:
        lines += _combination_lines(combinations)
    return "\n".join([*lines, ""])
