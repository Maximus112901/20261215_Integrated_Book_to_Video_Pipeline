"""The order in which a reveal clears a mystery, derived from its clue facts.

A format 7 pack states its own steps and they win. An older pack states none, so the steps come
from the one solver of the book and the video: first the place, then the suspects that the clues
keep away from it, then the suspects that the clues put somewhere else, then the culprit. Each
step is checked by the solver, so a reveal never claims what its clues do not show.
"""

from pack_contract.mystery_solver import Fact, Step, culprits, solve, step_problem
from pack_contract.story import Mystery

from kdp_longform.domain.errors import PlanError

# Clue kinds that a viewer reads as clearing a suspect whom they name.
_CLEARING = ("not_culprit", "not_at", "at")


def clearing_clue(mystery: Mystery, suspect: str) -> int:
    """The first puzzle (from 0) whose clue clears an innocent suspect as a viewer reads it: the
    book calls them innocent, or says where they were or were not. The number of clues when no
    clue does. This is not the solver's proof, which often needs the place first."""
    for index, clue in enumerate(mystery.clues):
        if any(fact[0] in _CLEARING and suspect in fact[1:] for fact in clue.facts()):
            return index
    return len(mystery.clues)


def latest_cleared(mystery: Mystery) -> str:
    """The innocent suspect who stays open longest, the best one for a hunch."""
    innocent = [name for name in mystery.suspects if name != mystery.solution.culprit]
    return max(innocent, key=lambda name: clearing_clue(mystery, name))


def reveal_order(mystery: Mystery) -> tuple[Step, ...]:
    """The deductions of the reveal, in order. `Step.clues` holds fact indexes."""
    if mystery.steps:
        return mystery.steps
    board, facts, solution = mystery.board(), mystery.facts(), mystery.solution
    answers = solve(board, facts)
    if len(answers) != 1:
        raise PlanError(f"the clues leave {len(answers)} answers, so there is no reveal order")
    place_facts = _facts_for_place(mystery, facts)
    steps = [Step(("is", "place", solution.place), place_facts)]

    # Who each clue alone clears, once the place is known. Grouped by how it clears them.
    base = [facts[index] for index in place_facts]
    kept_away: list[tuple[str, int]] = []
    elsewhere: list[tuple[str, int]] = []
    pending = [name for name in mystery.suspects if name != solution.culprit]
    for index, fact in enumerate(facts):
        for name in list(pending):
            if name not in fact[1:] or name in culprits(board, [*base, fact]):
                continue
            (elsewhere if fact[0] == "at" else kept_away).append((name, index))
            pending.remove(name)
    for group in (kept_away, elsewhere):
        if group:
            used = tuple(sorted({*place_facts, *(index for _, index in group)}))
            steps.append(Step(("not", "suspect", group[0][0]), used))

    every = tuple(range(len(facts)))
    named = [index for index, fact in enumerate(facts) if solution.culprit in fact[1:]]
    cleared = {index for _, index in (*kept_away, *elsewhere)}
    last = tuple(sorted({*place_facts, *cleared, *named}))
    # A suspect that no single clue clears needs the whole set of clues.
    if culprits(board, [facts[index] for index in last]) != {solution.culprit}:
        last = every
    steps.append(Step(("is", "suspect", solution.culprit), last))
    for step in steps:
        problem = step_problem(board, facts, step)
        if problem:
            raise PlanError(problem)
    return tuple(steps)


def _facts_for_place(mystery: Mystery, facts: list[Fact]) -> tuple[int, ...]:
    """A smallest set of facts that leaves only the answer's place. The facts that call a place
    quiet are tried alone first, because that is the deduction a viewer makes."""
    board, wanted = mystery.board(), {mystery.solution.place}
    quiet = [index for index, fact in enumerate(facts) if fact[0] == "not_scene"]
    kept = quiet
    if {answer.place for answer in solve(board, [facts[i] for i in quiet])} != wanted:
        kept = list(range(len(facts)))
    for index in reversed(list(kept)):
        trial = [other for other in kept if other != index]
        if {answer.place for answer in solve(board, [facts[i] for i in trial])} == wanted:
            kept = trial
    return tuple(kept)


def clue_indexes(mystery: Mystery, step: Step) -> tuple[int, ...]:
    """The puzzles (from 0) whose clues state the facts of a step, in puzzle order."""
    return tuple(
        index
        for index in range(len(mystery.clues))
        if set(mystery.fact_indexes(index)) & set(step.clues)
    )
