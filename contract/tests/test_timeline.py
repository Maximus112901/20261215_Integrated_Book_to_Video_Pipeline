import pytest
from pack_contract.timeline import (
    clue_problem,
    clue_sentence,
    orders_fitting,
    timeline_problem,
)

NAMES = ["LAMP", "ROPE", "KEY", "CUP"]


def test_a_clue_set_with_one_order_is_a_puzzle():
    clues = [("first", 2), ("right_after", 2, 0), ("before", 1, 3), ("last", 3)]
    assert orders_fitting(4, clues) == [(2, 0, 1, 3)]
    assert timeline_problem(4, clues) is None


def test_two_fitting_orders_are_refused():
    assert timeline_problem(4, [("first", 0), ("last", 3)]) == "more than one order fits the clues"


def test_no_fitting_order_is_refused():
    clues = [("before", 0, 1), ("before", 1, 0)]
    assert timeline_problem(4, clues) == "no order fits the clues"


def test_the_search_stops_at_the_limit():
    assert len(orders_fitting(7, [], limit=2)) == 2


@pytest.mark.parametrize(
    "clue",
    [("sooner", 0, 1), ("first",), ("before", 0), ("before", 0, 9), ("before", 1, 1), ("last", -1)],
)
def test_a_malformed_clue_is_refused(clue):
    assert clue_problem(4, clue)


def test_the_number_of_events_is_bounded():
    assert "4 to 7" in timeline_problem(3, [])
    assert "4 to 7" in timeline_problem(8, [])


def test_the_sentences_name_the_events():
    assert clue_sentence(("before", 0, 1), NAMES) == "The LAMP came before the ROPE."
    assert clue_sentence(("right_after", 2, 0), NAMES) == "The LAMP came right after the KEY."
    assert clue_sentence(("first", 3), NAMES) == "The CUP came first."
