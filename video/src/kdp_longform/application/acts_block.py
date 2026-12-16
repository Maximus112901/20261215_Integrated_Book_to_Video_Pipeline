"""Reads the acts structure of an episode spec (ADR 0027). The spec is untrusted input.

This parser checks shape and counts that the planner relies on. The writing rules (word counts,
banned phrases, variation) are in `script_lint`, which reports them all at once.
"""

from pack_contract.book import Puzzle
from pack_contract.errors import PackError
from pack_contract.story import Mystery
from pack_contract.strict_json import ObjectReader

from kdp_longform.application.episode_spec import ID_PATTERN, MAX_LINE_LENGTH, spoken_line
from kdp_longform.domain.case_episode import (
    ActsScript,
    BoardCheck,
    CaseRoundChoice,
    PovColdOpenChoice,
    RevealChoice,
    ShapeCard,
)
from kdp_longform.domain.deduction import reveal_order
from kdp_longform.domain.errors import PlanError

STRUCTURE = "acts"
# Episode lines that another structure says. The acts structure has its own keys for them, so
# one of these would be silently lost.
UNUSED_LINES = ("cold_open", "intro", "proof", "plan", "discovery", "board", "ranks")
REQUIRED_LINES = ("teaser_book", "hint_1", "who")


def read_lines(reader: ObjectReader, key: str, least: int, most: int) -> tuple[str, ...]:
    lines = tuple(reader.texts(key))
    where = f"{reader.path}.{key}"
    if not least <= len(lines) <= most:
        raise PackError(where, f"needs {least} to {most} lines")
    for line in lines:
        if len(line) > MAX_LINE_LENGTH:
            raise PackError(where, f"a line is over {MAX_LINE_LENGTH} characters")
    return tuple(spoken_line(line, where) for line in lines)


def _read_line(reader: ObjectReader, key: str) -> str:
    line = reader.text(key)
    where = f"{reader.path}.{key}"
    if len(line) > MAX_LINE_LENGTH:
        raise PackError(where, f"must be at most {MAX_LINE_LENGTH} characters")
    return spoken_line(line, where)


def read_acts(reader: ObjectReader, mystery: Mystery, puzzles: list[Puzzle]) -> ActsScript | None:
    """The `acts` and `shape` blocks, or None for a spec without `"structure": "acts"`."""
    if not reader.has("structure"):
        return None
    reader.choice("structure", (STRUCTURE,))
    shape = reader.object("shape")
    styles = tuple(shape.texts("evidence_styles"))
    if len(styles) != len(puzzles):
        raise PackError(f"{shape.path}.evidence_styles", f"needs {len(puzzles)}, one per puzzle")
    card = ShapeCard(
        hook_form=shape.text("hook_form", pattern=ID_PATTERN),
        turn_type=shape.text("turn_type", pattern=ID_PATTERN),
        call_style=shape.text("call_style", pattern=ID_PATTERN),
        evidence_styles=styles,
    )
    shape.finish()

    block = reader.object("acts")
    positions = [puzzle.position for puzzle in puzzles]
    checks = []
    for item in block.objects("checks"):
        after = item.integer("after_puzzle", minimum=1)
        if after not in positions or any(check.after_puzzle == after for check in checks):
            raise PackError(f"{item.path}.after_puzzle", f"must be one of {positions}, once")
        checks.append(BoardCheck(after, read_lines(item, "lines", 1, 3)))
        item.finish()
    try:
        steps = reveal_order(mystery)
    except PlanError as error:
        raise PackError(block.path, str(error)) from error
    reveal = read_lines(block, "reveal", 1, 12)
    if len(reveal) != len(steps):
        order = ", ".join(" ".join(step.deduction) for step in steps)
        raise PackError(f"{block.path}.reveal", f"needs {len(steps)} lines, in order: {order}")
    script = ActsScript(
        opening=read_lines(block, "opening", 1, 3),
        promise=_read_line(block, "promise"),
        persona=_read_line(block, "persona"),
        contract=read_lines(block, "contract", 1, 3),
        meet=read_lines(block, "meet", 1, 5),
        checks=tuple(sorted(checks, key=lambda check: check.after_puzzle)),
        your_turn=read_lines(block, "your_turn", 1, 4),
        reveal=reveal,
        shape=card,
    )
    block.finish()
    return script


def check_acts_rounds(
    acts: ActsScript | None,
    rounds: tuple[CaseRoundChoice, ...],
    lines: dict[str, str],
    retold: dict[str, str],
    pov: PovColdOpenChoice | None,
    reveal: RevealChoice | None,
) -> None:
    """The keys that the two structures do not share."""
    if acts is None:
        if any(choice.evidence or choice.timer_s for choice in rounds):
            raise PackError("$.rounds", "evidence and timer_s need structure: acts")
        return
    if pov is not None:
        raise PackError("$.pov_cold_open", "the acts structure opens on its own hook")
    if reveal is not None:
        raise PackError("$.reveal", "the acts structure reads acts.reveal")
    for key in UNUSED_LINES:
        if key in lines:
            raise PackError(f"$.lines.{key}", "the acts structure does not say this line")
    for key in REQUIRED_LINES:
        if key not in lines:
            raise PackError(f"$.lines.{key}", "the acts structure needs this line")
    for key in retold:
        if key != "reveal":
            raise PackError(f"$.retold.{key}", "the acts structure retells only the reveal")
    if "reveal" not in retold:
        raise PackError("$.retold.reveal", "the acts structure retells the solution story")
    for i, choice in enumerate(rounds):
        where = f"$.rounds[{i}]"
        if not choice.evidence:
            raise PackError(f"{where}.evidence", "every puzzle of the acts structure has a beat")
        if not choice.spotlights:
            raise PackError(f"{where}.spotlights", "every puzzle has timed words")
        if choice.grid_id != f"p{choice.puzzle}-print":
            raise PackError(f"{where}.grid_id", "the video grid must be the printed book grid")
