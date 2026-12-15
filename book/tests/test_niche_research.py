"""Niche research (ADR 0014): the strict snapshot, the score, the store and the two commands."""

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlmodel import Session, select

from puzzlebook.cli import main
from puzzlebook.config import ResearchRules, load_config
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Niche
from puzzlebook.research import check_snapshot, save_snapshot, score_snapshot

FIXTURES = Path(__file__).parent / "fixtures" / "research"
RULES = load_config().research
TODAY = date(2026, 11, 22)


def _raw(name: str = "cozy_murder_mystery.json") -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _check(data: dict | str):
    return check_snapshot(data if isinstance(data, str) else json.dumps(data), RULES, TODAY)


def _score(data: dict):
    snapshot, problems = _check(data)
    assert not problems
    return score_snapshot(snapshot, RULES)


def _with_book(change: dict) -> dict:
    data = _raw()
    data["books"][0] = {**data["books"][0], **change}
    return data


@pytest.mark.parametrize("name", ["cozy_murder_mystery.json", "broad_word_search.json"])
def test_both_recorded_snapshots_pass(name):
    snapshot, problems = _check(_raw(name))
    assert problems == [] and snapshot is not None


def test_an_unreadable_value_is_null_and_still_passes():
    snapshot, problems = _check(_with_book({"bsr_band": None, "page_count": None}))
    assert problems == [] and snapshot.books[0].bsr_band is None


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda data: data.update(title="A Real Title"), "title: Extra inputs"),
        (lambda data: data["books"][0].update(price=9.99), "books.0.price: Extra inputs"),
        (lambda data: data["books"][0].update(asin="B0H7S181HY"), "books.0.asin: Extra inputs"),
        (lambda data: data["books"][0].pop("bsr_band"), "books.0.bsr_band: Field required"),
        (lambda data: data["books"][0].update(sponsored="yes"), "books.0.sponsored"),
        (lambda data: data["books"][0].update(bsr_band="#482"), "books.0.bsr_band"),
        (lambda data: data["books"][0].update(page_count=0), "books.0.page_count"),
        (lambda data: data.update(result_count="748"), "result_count"),
        (lambda data: data.update(schema_version=2), "schema_version"),
        (lambda data: data.update(keyword="two\nlines"), "keyword"),
        (lambda data: data.update(captured="2026-12-25"), "in the future"),
        (lambda data: data["books"].append({**data["books"][0]}), "share a rank_position"),
        (lambda data: data["autocomplete"].append("x" * 200), "autocomplete: Value error"),
    ],
)
def test_each_kind_of_bad_snapshot_is_refused(mutate, expected):
    data = _raw()
    mutate(data)
    snapshot, problems = _check(data)
    assert snapshot is None
    assert any(expected in problem for problem in problems), problems


def test_a_problem_never_repeats_the_rejected_value():
    data = _raw()
    data["books"][0]["title"] = "SECRET LISTING TITLE"
    _, problems = _check(data)
    assert problems and not any("SECRET LISTING TITLE" in problem for problem in problems)


def test_not_json_oversize_and_too_many_books_are_refused():
    assert _check("{not json")[0] is None
    assert "limit" in _check(" " * (RULES.max_snapshot_chars + 1))[1][0]
    data = _raw()
    data["books"] = [
        {**data["books"][0], "rank_position": i + 1} for i in range(RULES.max_books + 1)
    ]
    assert any("books; the limit" in problem for problem in _check(data)[1])


def test_the_score_ranks_the_narrow_niche_above_the_broad_one():
    narrow, broad = _score(_raw()), _score(_raw("broad_word_search.json"))
    # Five signals. Competition is 0.25 x result-count score + 0.75 x review depth. Narrow: demand
    # 1, competition 0.25 x 1 + 0.75 x 1/3, recency 1, cover gap 0, opening 0 (deep reviews).
    assert narrow.total == pytest.approx((1 + (0.25 + 0.75 / 3) + 1 + 0 + 0) / 5)
    assert broad.total == pytest.approx((1 + 0.75 / 9 + 0 + 0 + 0) / 5)
    assert narrow.total > broad.total


def test_sponsored_books_count_toward_no_signal():
    data = _raw()
    data["books"].append(
        {
            **data["books"][0],
            "rank_position": 4,
            "sponsored": True,
            "bsr_band": "over_200k",
            "age_band": "over_36m",
            "cover_style": "ai-looking",
        }
    )
    score = _score(data)
    assert score.organic_books == 3 and score.demand == 1.0 and score.cover_gap == 0.0


def test_an_unreadable_signal_is_left_out_and_the_rest_reweighted():
    data = _raw()
    data["result_count"] = None
    data["books"] = [
        {**book, "age_band": None, "cover_style": None, "low_effort": None}
        for book in data["books"]
    ]
    score = _score(data)
    assert (score.recency, score.cover_gap) == (None, None)
    # demand 1.0, competition from review depth alone (1/3), opening 0 (deep reviews)
    assert score.total == pytest.approx((1.0 + 1 / 3 + 0) / 3)


def test_a_snapshot_with_nothing_readable_has_no_score():
    data = _raw()
    data["result_count"], data["books"] = None, []
    assert _score(data).total is None


def test_a_repeat_keyword_replaces_the_snapshot_in_one_niche(tmp_path):
    with Session(open_db(tmp_path / "t.db")) as session:
        first, _ = _check(_raw())
        again = _raw()
        again["keyword"] = "  Cozy MURDER mystery word search puzzle book "
        again["result_count"] = 900
        second, _ = _check(again)
        _, replaced_first = save_snapshot(session, first)
        niche, replaced_second = save_snapshot(session, second)
        assert (replaced_first, replaced_second) == (False, True)
        assert niche.signals["result_count"] == 900
        assert len(session.exec(select(Niche)).all()) == 1


def _cli(tmp_path, capsys, *command: str) -> tuple[int, str]:
    capsys.readouterr()
    code = main(["--db", str(tmp_path / "t.db"), *command])
    return code, capsys.readouterr().out


def test_import_check_saves_nothing_and_a_bad_file_exits_nonzero(tmp_path, capsys):
    good = str(FIXTURES / "cozy_murder_mystery.json")
    code, out = _cli(tmp_path, capsys, "research", "import", "--file", good, "--check")
    assert code == 0 and "passes" in out
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({**_raw(), "title": "x"}), encoding="utf-8")
    code, out = _cli(tmp_path, capsys, "research", "import", "--file", str(bad))
    assert code == 1 and "Nothing saved" in out
    with Session(open_db(tmp_path / "t.db")) as session:
        assert session.exec(select(Niche)).all() == []


def test_report_ranks_the_imported_niches_and_writes_the_file(tmp_path, capsys):
    for name in ("broad_word_search.json", "cozy_murder_mystery.json"):
        code, _ = _cli(tmp_path, capsys, "research", "import", "--file", str(FIXTURES / name))
        assert code == 0
    folder = tmp_path / "research_out"
    code, out = _cli(tmp_path, capsys, "research", "report", "--out", str(folder))
    assert code == 0
    table = (folder / "report.md").read_text(encoding="utf-8")
    assert table == out.split("Wrote ")[0]
    first, second = [
        line for line in table.splitlines() if line.startswith("| ") and "Rank" not in line
    ][:2]
    assert "cozy murder mystery" in first and "cozy" not in second
    assert "no sales estimate" in table


def _books(*pairs: tuple[str | None, str | None]) -> dict:
    data = _raw()
    template = data["books"][0]
    data["books"] = [
        {**template, "rank_position": position, "bsr_band": bsr, "review_band": review}
        for position, (bsr, review) in enumerate(pairs, start=1)
    ]
    return data


def test_opening_is_the_share_ranked_well_on_few_reviews():
    score = _score(
        _books(
            ("under_10k", "under_10"),  # hit
            ("10k_to_50k", "10_to_100"),  # hit
            ("under_10k", "100_to_1k"),  # ranks well but reviews are deep
            ("over_200k", "under_10"),  # few reviews but no demand
        )
    )
    assert score.opening == 0.5


def test_opening_ignores_books_missing_a_rank_or_a_review_band_and_is_none_without_any():
    mixed = _score(_books(("under_10k", "under_10"), (None, "under_10"), ("under_10k", None)))
    assert mixed.opening == 1.0
    assert _score(_books((None, "under_10"), ("under_10k", None))).opening is None


def test_opening_leaves_sponsored_books_out():
    data = _books(("over_200k", "over_1k"))
    data["books"].append(
        {
            **data["books"][0],
            "rank_position": 2,
            "sponsored": True,
            "bsr_band": "under_10k",
            "review_band": "under_10",
        }
    )
    assert _score(data).opening == 0.0


def test_an_unreadable_opening_is_left_out_and_the_rest_reweighted():
    data = _books((None, "under_10"))
    data["result_count"] = None
    score = _score(data)
    assert (score.opening, score.demand, score.recency) == (None, None, None)
    # Left standing: competition 1.0 (reviews alone), cover gap 0.
    assert score.competition == 1.0 and score.total == pytest.approx(1 / 2)


def test_recency_counts_only_books_with_a_rank_and_an_age():
    data = _books(
        ("under_10k", "under_10"),  # new and ranked well: a hit
        ("over_200k", "under_10"),  # new but ranked poorly: a miss
        (None, "under_10"),  # no rank: not counted
        ("under_10k", "under_10"),  # no age: not counted
    )
    for book, age in zip(data["books"], ("under_6m", "under_6m", "under_6m", None), strict=True):
        book["age_band"] = age
    assert _score(data).recency == 0.5


def test_result_count_share_splits_competition_between_count_and_review_depth():
    snapshot, _ = _check(_raw())  # 748 results (score 1.0), reviews 100_to_1k (score 1/3)
    for share, expected in ((0.0, 1 / 3), (0.5, (1 + 1 / 3) / 2), (1.0, 1.0)):
        rules = RULES.model_copy(update={"result_count_share": share})
        assert score_snapshot(snapshot, rules).competition == pytest.approx(expected)


def test_a_bad_share_or_all_zero_weights_are_refused_on_load():
    base = RULES.model_dump()
    for share in (-0.1, 1.1):
        with pytest.raises(ValidationError):
            ResearchRules.model_validate({**base, "result_count_share": share})
    zeroed = {
        **base,
        **{
            name: 0
            for name in base
            if name.startswith("weight_")
            and name not in ("weight_parent_proof", "weight_combo_gap", "weight_combo_traction")
        },
    }
    with pytest.raises(ValidationError, match="weights cannot all be zero"):
        ResearchRules.model_validate(zeroed)
    only_opening = {**zeroed, "weight_opening": 1.0}
    assert ResearchRules.model_validate(only_opening).weight_opening == 1.0


def test_indie_share_counts_readable_flags_only_and_is_not_scored():
    data = _raw()  # fixture publishers: true, false, true
    assert _score(data).indie_share == pytest.approx(2 / 3)
    for book in data["books"]:
        book["independent_publisher"] = None
    unknown = _score(data)
    assert unknown.indie_share is None
    flipped = _raw()
    for book in flipped["books"]:
        book["independent_publisher"] = False
    assert _score(flipped).total == pytest.approx(_score(_raw()).total)


def test_the_report_shows_opening_and_indie_columns(tmp_path, capsys):
    code, _ = _cli(
        tmp_path, capsys, "research", "import", "--file", str(FIXTURES / "cozy_murder_mystery.json")
    )
    assert code == 0
    folder = tmp_path / "research_out"
    _cli(tmp_path, capsys, "research", "report", "--out", str(folder))
    table = (folder / "report.md").read_text(encoding="utf-8")
    assert "| Opening | Indie |" in table
    assert "| 0.00 | 0.67 |" in table  # fixture: deep reviews, so opening 0; 2 of 3 independent
