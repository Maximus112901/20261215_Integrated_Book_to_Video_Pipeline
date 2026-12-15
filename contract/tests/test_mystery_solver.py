"""The one mystery solver (ADR 0009)."""

from itertools import permutations
from random import Random

import pytest
from pack_contract.mystery_solver import (
    Answer,
    Board,
    Step,
    culprits,
    direct_clues,
    fact_problem,
    herring_problem,
    is_unique,
    needed_clues,
    solve,
    step_problem,
)

SUSPECTS = ("Baker", "Clerk", "Porter")
PLACES = ("Attic", "Cellar", "Garden")
ITEMS = ("Rope", "Vase", "Wrench")
BOARD = Board(SUSPECTS, PLACES, ITEMS)
RICH = Board(
    SUSPECTS,
    PLACES,
    ITEMS,
    ("Debt", "Envy", "Fear"),
    ("Dusk", "Night", "Dawn"),
    ("Strike", "Poison", "Choke"),
)


def brute_force(board, facts):
    """Every whole story, one by one. Slow and plain, so it can check the fast solver."""
    answers = set()
    for places in permutations(board.places):
        for items in permutations(board.items):
            for suspect, place, item in zip(board.suspects, places, items, strict=True):
                story = {
                    "at": dict(zip(board.suspects, places, strict=True)),
                    "carried": dict(zip(board.suspects, items, strict=True)),
                }
                if all(_holds(story, suspect, place, item, fact) for fact in facts):
                    answers.add(Answer(suspect, place, item))
    return answers


def _holds(story, suspect, place, item, fact):
    kind, *names = fact
    if kind == "at":
        return story["at"][names[0]] == names[1]
    if kind == "not_at":
        return story["at"][names[0]] != names[1]
    if kind == "carried":
        return story["carried"][names[0]] == names[1]
    if kind == "not_carried":
        return story["carried"][names[0]] != names[1]
    if kind == "not_scene":
        return place != names[0]
    if kind == "not_weapon":
        return item != names[0]
    return suspect != names[0]


def test_the_fast_solver_agrees_with_a_brute_force_search_on_random_facts():
    rng = Random(7)
    pool = [(kind, *names) for kind, options in FACT_NAMES.items() for names in options]
    for _ in range(150):
        facts = rng.sample(pool, rng.randint(0, 5))
        assert solve(BOARD, facts) == brute_force(BOARD, facts), facts


SUSPECT_PLACE = [(suspect, place) for suspect in SUSPECTS for place in PLACES]
SUSPECT_ITEM = [(suspect, item) for suspect in SUSPECTS for item in ITEMS]
FACT_NAMES = {
    "at": SUSPECT_PLACE,
    "not_at": SUSPECT_PLACE,
    "carried": SUSPECT_ITEM,
    "not_carried": SUSPECT_ITEM,
    "not_scene": [(place,) for place in PLACES],
    "not_weapon": [(item,) for item in ITEMS],
    "not_culprit": [(suspect,) for suspect in SUSPECTS],
}


def test_a_board_with_no_facts_has_every_answer():
    assert len(solve(BOARD, [])) == 27
    assert len(solve(RICH, [])) == 3**6


def test_contradicting_facts_leave_no_answer():
    assert solve(BOARD, [("at", "Baker", "Attic"), ("at", "Clerk", "Attic")]) == set()


def test_two_culprits_are_not_unique():
    assert not is_unique(BOARD, [("not_scene", "Attic"), ("not_scene", "Garden")])


def test_the_rich_kinds_each_narrow_the_answer():
    assert {
        a.motive for a in solve(RICH, [("not_motive", "Baker", "Debt")]) if a.suspect == "Baker"
    } == {"Envy", "Fear"}
    assert {a.method for a in solve(RICH, [("method", "Rope", "Choke")]) if a.item == "Rope"} == {
        "Choke"
    }
    assert {
        a.window for a in solve(RICH, [("not_crime_window", "Dusk"), ("not_crime_window", "Night")])
    } == {"Dawn"}
    assert {
        a.window for a in solve(RICH, [("in_window", "Clerk", "Dusk")]) if a.suspect == "Clerk"
    } == {"Dusk"}


def test_a_witness_who_lies_says_what_is_not_so():
    liar = ("witness", "Clerk", "false", "at", "Baker", "Attic")
    honest = ("witness", "Clerk", "true", "at", "Baker", "Attic")
    assert solve(BOARD, [liar]) == solve(BOARD, [("not_at", "Baker", "Attic")])
    assert solve(BOARD, [honest]) == solve(BOARD, [("at", "Baker", "Attic")])


@pytest.mark.parametrize(
    ("fact", "reason"),
    [
        (("flies", "Baker"), "unknown fact kind"),
        (("at", "Baker"), "takes 2"),
        (("at", "Baker", "Moon"), "not on the board"),
        (("motive", "Baker", "Debt"), "not on the board"),
        (("witness", "Nobody", "true", "at", "Baker", "Attic"), "not a suspect"),
        (("witness", "Clerk", "maybe", "at", "Baker", "Attic"), "true|false"),
        (("witness", "Clerk", "true", "not_scene", "Attic"), "true|false"),
    ],
)
def test_facts_that_cannot_be_used_name_the_reason(fact, reason):
    assert reason in fact_problem(BOARD, fact)


def test_needed_clues_keep_the_earliest_smallest_set():
    facts = [
        ("not_scene", "Attic"),
        ("not_scene", "Garden"),
        ("not_at", "Baker", "Cellar"),
        ("not_at", "Clerk", "Cellar"),
        ("not_culprit", "Baker"),
    ]
    assert needed_clues(BOARD, facts, "Porter") == (0, 1, 2, 3)
    assert needed_clues(BOARD, facts[:2], "Porter") == ()
    assert needed_clues(BOARD, facts, "Clerk") == ()


def test_a_clue_that_names_the_culprit_alone_is_found():
    facts = [("not_culprit", "Baker"), ("at", "Porter", "Cellar"), ("not_culprit", "Clerk")]
    assert culprits(BOARD, [facts[0]]) == {"Clerk", "Porter"}
    bare = Board(("A", "B"), ("X", "Y"), ("i", "j"))
    assert direct_clues(bare, [("not_culprit", "A"), ("at", "A", "X")], "B") == (0,)


def test_a_herring_must_point_at_an_innocent_and_leave_the_answer_alone():
    scene = [
        ("not_scene", "Attic"),
        ("not_scene", "Garden"),
        ("not_at", "Baker", "Cellar"),
        ("not_at", "Clerk", "Cellar"),
        ("not_culprit", "Baker"),
    ]
    facts = [*scene, ("at", "Baker", "Attic")]
    assert herring_problem(BOARD, facts, [5], "Porter") is None
    assert "not the culprit" in herring_problem(
        BOARD, [*scene, ("at", "Porter", "Cellar")], [5], "Porter"
    )
    assert "not the culprit" in herring_problem(
        BOARD, [*scene, ("not_culprit", "Clerk")], [5], "Porter"
    )
    needed = [
        ("not_scene", "Attic"),
        ("not_scene", "Garden"),
        ("not_at", "Baker", "Cellar"),
        ("not_culprit", "Baker"),
        ("at", "Clerk", "Attic"),
    ]
    assert "without the herrings" in herring_problem(BOARD, needed, [4], "Porter")


def test_a_required_step_must_follow_from_its_clues():
    facts = [("not_scene", "Attic"), ("not_scene", "Garden"), ("not_at", "Baker", "Cellar")]
    assert step_problem(BOARD, facts, Step(("is", "place", "Cellar"), (0, 1))) is None
    assert step_problem(BOARD, facts, Step(("not", "suspect", "Baker"), (0, 1, 2))) is None
    assert "does not follow" in step_problem(BOARD, facts, Step(("is", "place", "Cellar"), (0,)))
    assert "does not exist" in step_problem(BOARD, facts, Step(("is", "place", "Cellar"), (9,)))
