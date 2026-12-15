"""Niche combinations (ADR 0014 amendment): detection, score, report section, and the book link."""

import json
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlmodel import Session, select
from test_status_stages import _db, _new_book, _status

from puzzlebook.cli import main
from puzzlebook.config import ResearchRules, load_config
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book
from puzzlebook.research import (
    check_snapshot,
    find_combinations,
    ranked_combinations,
    ranked_rows,
    render_report,
    score_combination,
)

FIXTURE = Path(__file__).parent / "fixtures" / "research" / "cozy_murder_mystery.json"
RULES = load_config().research
COMBO = "cozy murder mystery word search"


def _raw(keyword: str, count: int | None, bsr: str | None, review: str = "under_10") -> dict:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data.update(keyword=keyword, result_count=count)
    data["books"] = [{**book, "bsr_band": bsr, "review_band": review} for book in data["books"]]
    return data


def _snap(keyword, count=1000, bsr="under_10k", review="under_10"):
    snapshot, problems = check_snapshot(
        json.dumps(_raw(keyword, count, bsr, review)), RULES, date(2026, 11, 23)
    )
    assert not problems, problems
    return snapshot


def _keywords(triples):
    return [tuple(snapshot.keyword for snapshot in triple) for triple in triples]


def test_a_combination_is_found_from_its_two_parents():
    snapshots = [_snap(COMBO), _snap("word search"), _snap("murder mystery")]
    assert _keywords(find_combinations(snapshots)) == [("murder mystery", "word search", COMBO)]


def test_no_combination_without_both_parents_or_with_nested_parents():
    assert find_combinations([_snap(COMBO), _snap("word search")]) == []
    # "word search" sits inside "mystery word search": one narrower form, not two topics.
    keywords = ("murder mystery word search", "word search", "mystery word search")
    assert find_combinations([_snap(keyword) for keyword in keywords]) == []


def test_the_weaker_parent_sets_parent_proof():
    strong, weak = _snap("word search"), _snap("murder mystery", bsr="over_200k")
    score = score_combination(strong, weak, _snap(COMBO), RULES)
    assert score.parent_proof == 0.0


def test_an_unreadable_signal_is_left_out_and_the_rest_re_weighted():
    # Traction has no readable rank; gap is 0.25 x 1.0 (748 results) + 0.75 x 0.0 (deep reviews).
    combo = _snap(COMBO, count=748, bsr=None, review="over_1k")
    score = score_combination(_snap("word search"), _snap("murder mystery"), combo, RULES)
    assert score.combo_traction is None
    assert score.combo_gap == 0.25 and score.total == pytest.approx(0.625)


def test_combo_opening_is_the_combinations_own_opening_and_is_not_scored():
    parents = _snap("word search"), _snap("murder mystery")
    open_combo = score_combination(*parents, _snap(COMBO, review="under_10"), RULES)
    crowded = score_combination(*parents, _snap(COMBO, review="over_1k"), RULES)
    assert (open_combo.combo_opening, crowded.combo_opening) == (1.0, 0.0)
    # Same total once the review-depth part of the gap is held equal: opening alone moves nothing.
    shared = RULES.model_copy(update={"weight_opening": 0.0})
    assert score_combination(*parents, _snap(COMBO), shared).total == pytest.approx(
        score_combination(*parents, _snap(COMBO), RULES).total
    )


def test_crowding_is_the_combined_count_over_the_smaller_parent_count():
    parents = _snap("word search", count=60000), _snap("murder mystery", count=5000)
    assert score_combination(*parents, _snap(COMBO, count=750), RULES).crowding == 0.15
    unknown = _snap("murder mystery", count=None)
    assert score_combination(parents[0], unknown, _snap(COMBO), RULES).crowding is None


def test_the_report_ranks_combinations_and_says_when_there_are_none():
    snapshots = [_snap(COMBO), _snap("word search"), _snap("murder mystery")]
    rows = ranked_rows(snapshots, RULES)
    text = render_report(rows, ranked_combinations(snapshots, RULES))
    assert "## Combinations" in text and f"| 1 | {COMBO} | murder mystery + word search |" in text
    assert "None found" in render_report(rows, [])


def test_a_bad_combination_weight_is_refused_on_load():
    base = RULES.model_dump()
    with pytest.raises(ValidationError):
        ResearchRules.model_validate({**base, "weight_combo_gap": -1.0})
    zeroed = {**base, "weight_parent_proof": 0, "weight_combo_gap": 0, "weight_combo_traction": 0}
    with pytest.raises(ValidationError, match="combination weights"):
        ResearchRules.model_validate(zeroed)


def _import(tmp_path, keyword: str) -> None:
    path = tmp_path / f"{keyword.replace(' ', '_')}.json"
    path.write_text(json.dumps(_raw(keyword, 1000, "under_10k")), encoding="utf-8")
    assert main([*_db(tmp_path), "research", "import", "--file", str(path)]) == 0


def test_a_book_links_to_a_combination_and_status_names_its_parents(tmp_path, capsys):
    for keyword in (COMBO, "word search", "murder mystery"):
        _import(tmp_path, keyword)
    _new_book(tmp_path, "garden", "--niche", COMBO.upper())  # the lookup folds case

    with Session(open_db(tmp_path / "t.db")) as session:
        assert session.exec(select(Book)).one().niche_id is not None
    line = next(row for row in _status(tmp_path, capsys).splitlines() if row.startswith("Niche:"))
    assert line == f"Niche: {COMBO} (combination of murder mystery + word search)"


def test_an_unknown_niche_creates_no_book_and_names_the_fix(tmp_path, capsys):
    new = ["new-book", "--slug", "g", "--title", "T", "--author", "A", "--theme", "G"]
    assert main([*_db(tmp_path), *new, "--seed", "1", "--niche", "nope"]) == 1
    assert "research import" in capsys.readouterr().err
    with Session(open_db(tmp_path / "t.db")) as session:
        assert session.exec(select(Book)).all() == []


def test_set_book_links_a_niche_until_the_book_is_submitted(tmp_path, capsys):
    _import(tmp_path, "word search")
    _new_book(tmp_path)
    command = [*_db(tmp_path), "set-book", "--book", "garden", "--niche", "word search"]
    assert main(command) == 0
    out = capsys.readouterr().out
    assert "Linked garden" in out and "out of date" not in out  # the niche is never printed

    assert main([*_db(tmp_path), "mark-published", "--book", "garden"]) == 0
    capsys.readouterr()
    assert main(command) == 1
    assert "recorded as submitted" in capsys.readouterr().err
