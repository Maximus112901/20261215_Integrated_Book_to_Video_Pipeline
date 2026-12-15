"""The book cap on printed grids (ADR 0005, ADR 0012)."""

import json
from pathlib import Path

import pytest

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.application.printed_grid_cap import check_printed_cap, printed_grids_used
from kdp_longform.domain.errors import PackError

PACK = (
    Path(__file__).resolve().parents[1]
    / "tests"
    / "fixtures"
    / "video_pack"
    / "story_v2.video_pack.json"
)


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


def _spec(book, *grid_ids, slug=None):
    return json.dumps(
        {"book_slug": slug or book.slug, "rounds": [{"grid_id": grid_id} for grid_id in grid_ids]}
    )


def test_only_printed_grids_are_counted(case_book):
    texts = [_spec(case_book, "p1-print", "p1-v12-easy", "p2-print")]
    assert printed_grids_used(texts, case_book) == {"p1-print", "p2-print"}


def test_a_grid_used_by_two_videos_counts_once(case_book):
    texts = [_spec(case_book, "p1-print"), _spec(case_book, "p1-print", "p2-print")]
    assert printed_grids_used(texts, case_book) == {"p1-print", "p2-print"}


def test_a_spec_of_another_book_adds_nothing(case_book):
    assert printed_grids_used([_spec(case_book, "p1-print", slug="other")], case_book) == set()


def test_nested_grid_ids_of_a_quiz_spec_are_found(case_book):
    nested = json.dumps(
        {"book_slug": case_book.slug, "acts": [{"rounds": [{"grid": {"grid_id": "p1-print"}}]}]}
    )
    assert printed_grids_used([nested], case_book) == {"p1-print"}


def test_over_the_cap_is_refused_and_at_the_cap_passes(case_book):
    texts = [_spec(case_book, "p1-print", "p2-print")]
    assert check_printed_cap(texts, case_book, 2) == 2
    with pytest.raises(PackError, match="cap is 1"):
        check_printed_cap(texts, case_book, 1)


def test_a_broken_spec_is_an_error_not_a_silent_zero(case_book):
    with pytest.raises(PackError):
        printed_grids_used(["{not json"], case_book)
