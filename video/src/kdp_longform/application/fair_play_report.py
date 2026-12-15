"""The fair-play checks and the text of `fair-play.md` (ADR 0021).

Pure rules: they read the pack's mystery and the round list of the plan. `generate` runs them
before the render and `release` runs them again on `rounds.json`.
"""

from collections.abc import Sequence

from pack_contract.mystery_solver import needed_clues
from pack_contract.story import Mystery

from kdp_longform.application.release_qa import FAIL, PASS, Check
from kdp_longform.application.release_settings import QaSettings


def _result(name: str, ok: bool, detail: str) -> Check:
    return Check(name, PASS if ok else FAIL, detail)


def _solvable(mystery: Mystery, needed: tuple[int, ...]) -> Check:
    detail = (
        "the clues give one culprit, the pack's"
        if needed
        else "the clues on screen do not give exactly the pack's culprit"
    )
    return _result("Fair play: solvable", bool(needed), detail)


def _board(rounds: list[dict]) -> Check:
    """After puzzle n the board shows n clues, and the final board shows them all."""
    puzzles = sum(1 for entry in rounds if entry.get("type") == "puzzle")
    updates = [entry["clues"] for entry in rounds if entry.get("type") == "board_update"]
    final = [entry["clues"] for entry in rounds if entry.get("type") == "case_board"]
    ok = bool(puzzles) and updates == list(range(1, puzzles + 1)) and final == [puzzles]
    detail = f"{puzzles} puzzles, boards after them show {updates}, final board {final}"
    return _result("Fair play: case board", ok, detail)


def _solution(rounds: list[dict], rules: QaSettings) -> Check:
    name = "Fair play: solution screen"
    found = next((entry for entry in rounds if entry.get("type") == "solution"), None)
    if found is None or not found.get("answer") or not all(found["answer"]):
        return Check(name, FAIL, "no solution screen with an answer: run `generate` again")
    detail = f"{found['duration_s']:.0f} s, at least {rules.min_solution_s:g}"
    return _result(name, found["duration_s"] >= rules.min_solution_s, detail)


def _needed(mystery: Mystery) -> tuple[int, ...]:
    """The puzzles whose clues the viewer needs. A clue may state two facts, so the solver's fact
    numbers are mapped back to the puzzle that gave each fact."""
    owner = [index for index, clue in enumerate(mystery.clues) for _ in clue.facts()]
    needed = needed_clues(mystery.board(), mystery.facts(), mystery.solution.culprit)
    return tuple(sorted({owner[fact_index] for fact_index in needed}))


def fair_play_checks(mystery: Mystery, rounds: list[dict], rules: QaSettings) -> list[Check]:
    needed = _needed(mystery)
    enough = len(needed) >= rules.min_fair_clues
    return [
        _solvable(mystery, needed),
        _result(
            "Fair play: clues",
            enough,
            f"{len(needed)} clues are needed, at least {rules.min_fair_clues}",
        ),
        _board(rounds),
        _solution(rounds, rules),
    ]


def fair_play_text(
    mystery: Mystery,
    sentences: Sequence[str],
    rounds: list[dict],
    checks: Sequence[Check],
    cold_open: Sequence[str] = (),
) -> str:
    """`sentences` are the pack's clue sentences, in puzzle order. `cold_open` holds the lines of
    the cold open section (ADR 0023), empty for a video without one."""
    shown = {
        entry["clues"]: entry["start_s"] for entry in rounds if entry.get("type") == "board_update"
    }
    needed = set(_needed(mystery))
    lines = [
        "# Fair play",
        "",
        f"Culprit: {mystery.solution.culprit}. This file gives the answer away.",
        "",
        "A viewer plays by these rules: each suspect was in one place and carried one item, no "
        "two the same, and the culprit was where it happened.",
        "",
        "| Clue | On the case board at | Needed for the culprit | Text |",
        "|---|---|---|---|",
    ]
    for index, sentence in enumerate(sentences):
        at = shown.get(index + 1)
        time = "never" if at is None else f"{int(at) // 60}:{int(at) % 60:02d}"
        mark = "yes" if index in needed else "no"
        lines.append(f"| {index + 1} | {time} | {mark} | {sentence} |")
    lines += ["", "| Check | Result | Detail |", "|---|---|---|"]
    lines += [f"| {check.name} | {check.status} | {check.detail} |" for check in checks]
    if cold_open:
        lines += ["", "## Cold open", "", *cold_open]
    return "\n".join(lines) + "\n"
