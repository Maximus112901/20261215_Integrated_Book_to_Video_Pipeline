"""The opening checks and the fair-play checks (ADR 0021)."""

from pathlib import Path

import pytest
from pack_contract.mystery_solver import Board, needed_clues
from pack_contract.mystery_solver import culprits as possible_culprits
from pack_contract.story import ClueFact, Mystery, Solution

from kdp_longform.application.fair_play_report import _needed, fair_play_checks, fair_play_text
from kdp_longform.application.opening_check import opening_checks
from kdp_longform.application.release_qa import FAIL, PASS
from kdp_longform.infrastructure.release_config import load_release_settings

ROOT = Path(__file__).resolve().parents[1]
RULES = load_release_settings(ROOT / "config" / "release.toml")
SUSPECTS = ("Baker", "Clerk", "Porter")
PLACES = ("Attic", "Cellar", "Garden")
ITEMS = ("Rope", "Vase", "Wrench")


def fact(kind, *names):
    return ClueFact(kind, names)


# The cellar is the only scene left, and only the Porter can have been there.
FACTS = (
    fact("not_scene", "Attic"),
    fact("not_scene", "Garden"),
    fact("not_at", "Baker", "Cellar"),
    fact("not_at", "Clerk", "Cellar"),
    fact("not_culprit", "Baker"),
)


BOARD = Board(SUSPECTS, PLACES, ITEMS)
FACT_TUPLES = [(item.kind, *item.names) for item in FACTS]


def culprits(*facts):
    return possible_culprits(BOARD, [(item.kind, *item.names) for item in facts])


def test_every_fact_kind_narrows_the_culprit():
    assert culprits() == set(SUSPECTS)
    assert culprits(fact("not_culprit", "Baker")) == {"Clerk", "Porter"}
    scene = (fact("not_scene", "Attic"), fact("not_scene", "Garden"))
    assert culprits(*scene, fact("at", "Clerk", "Cellar")) == {"Clerk"}
    assert culprits(*scene, fact("not_at", "Clerk", "Cellar")) == {"Baker", "Porter"}
    weapons = (fact("not_weapon", "Rope"), fact("not_weapon", "Vase"))
    assert culprits(*weapons, fact("carried", "Porter", "Wrench")) == {"Porter"}
    assert culprits(*weapons, fact("not_carried", "Porter", "Wrench")) == {"Baker", "Clerk"}


def test_clues_that_contradict_leave_no_culprit():
    assert not culprits(fact("at", "Baker", "Attic"), fact("at", "Clerk", "Attic"))


def test_the_needed_clues_are_a_smallest_set_that_keeps_the_early_ones():
    assert needed_clues(BOARD, FACT_TUPLES, "Porter") == (0, 1, 2, 3)
    assert needed_clues(BOARD, FACT_TUPLES[:2], "Porter") == ()
    assert needed_clues(BOARD, FACT_TUPLES, "Clerk") == ()


def mystery(facts=FACTS):
    return Mystery(
        number=1,
        subtheme="Dummy",
        port="Dummy House",
        suspects=SUSPECTS,
        places=PLACES,
        items=ITEMS,
        solution=Solution("Porter", "Cellar", "Rope"),
        clues=facts,
        missing_words=("A",) * len(facts),
        hints=("one", "two", "three"),
    )


def rounds(count=5, updates=None, solution_s=30.0, answer=("Porter", "Cellar", "Rope")):
    shown = list(range(1, count + 1)) if updates is None else updates
    return [
        {"type": "roadmap", "start_s": 15.0, "duration_s": 12.0},
        *[{"type": "puzzle"} for _ in range(count)],
        *[{"type": "board_update", "clues": n, "start_s": 60.0 * n} for n in shown],
        {"type": "case_board", "clues": count},
        {"type": "solution", "duration_s": solution_s, "answer": list(answer)},
    ]


def failed(checks):
    return {check.name for check in checks if check.status == FAIL}


def test_a_fair_case_passes_and_the_report_gives_each_clue_its_time():
    checks = fair_play_checks(mystery(), rounds(), RULES.qa)
    assert not failed(checks)
    text = fair_play_text(mystery(), [f"Clue {n}." for n in range(1, 6)], rounds(), checks)
    assert "| 3 | 3:00 | yes | Clue 3. |" in text and "| 5 | 5:00 | no | Clue 5. |" in text


@pytest.mark.parametrize(
    ("facts", "listed", "name"),
    [
        (FACTS[:2], rounds(2), "Fair play: solvable"),
        ((fact("at", "Porter", "Cellar"), fact("not_scene", "Attic"), FACTS[1]), rounds(3), None),
        (FACTS, rounds(updates=[1, 2, 3, 5]), "Fair play: case board"),
        (FACTS, rounds(solution_s=4.0), "Fair play: solution screen"),
        (FACTS, rounds(answer=()), "Fair play: solution screen"),
    ],
)
def test_an_unfair_case_fails(facts, listed, name):
    checks = fair_play_checks(mystery(facts), listed, RULES.qa)
    if name is None:  # three clues are enough
        assert not failed(checks)
    else:
        assert name in failed(checks)


def test_two_clues_are_too_few():
    short = (fact("not_culprit", "Baker"), fact("not_culprit", "Clerk"))
    checks = fair_play_checks(mystery(short), rounds(2), RULES.qa)
    assert failed(checks) == {"Fair play: clues"}


LINES = {
    "cold_open": "One of them is a killer.",
    "proof": "Every clue is on screen.",
    "plan": "Five word searches, two quick games, then three suspects and one answer.",
}


def opening(lines=None, listed=None, extra=()):
    chosen = {**LINES, **(lines or {})}
    return opening_checks(
        chosen,
        [*chosen.values(), *extra],
        rounds() if listed is None else listed,
        games=2,
        suspects=3,
        mystery_nouns=RULES.title.mystery_nouns,
        rules=RULES.qa,
    )


def test_a_true_opening_passes():
    assert [check.status for check in opening()] == [PASS, PASS]


@pytest.mark.parametrize(
    ("lines", "listed"),
    [
        ({"proof": ""}, None),
        ({"plan": ""}, None),
        ({"cold_open": ""}, None),
        ({"cold_open": "Hello there."}, None),
        ({"plan": "Ten word searches and a vote."}, None),
        ({"plan": "Five puzzles and 4 games."}, None),
        ({"plan": "Four suspects."}, None),
        (None, rounds()[1:]),  # no roadmap screen
        (None, [{"type": "roadmap", "start_s": 30.0, "duration_s": 11.0}, *rounds()[1:]]),
    ],
)
def test_a_missing_late_or_untrue_opening_fails(lines, listed):
    assert opening(lines, listed)[0].status == FAIL


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("About 1 in 3 players get this.", FAIL),
        ("Only one in ten solve it.", FAIL),
        ("99% fail.", FAIL),
        ("Two out of every five.", FAIL),
        ("Ten per cent manage it.", FAIL),
        ("One of them is in the shed.", PASS),
        ("Five people on one rock.", PASS),
    ],
)
def test_no_line_may_give_a_guess_rate(text, status):
    assert opening(extra=[text])[1].status == status


def test_a_clue_with_two_facts_counts_as_one_needed_puzzle():
    """Facts 0 and 1 come from puzzle 0, so the puzzle counts once (ADR 0009 of the repository)."""
    facts = (
        ClueFact("not_scene", ("Attic",), also=ClueFact("not_scene", ("Garden",))),
        ClueFact("not_at", ("Baker", "Cellar"), also=ClueFact("not_at", ("Clerk", "Cellar"))),
        ClueFact("not_culprit", ("Baker",)),
    )
    assert _needed(mystery(facts)) == (0, 1)
