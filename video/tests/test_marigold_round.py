"""The Marigold round file: the strict parser, the pause timing and the one solution of round 6."""

import copy
import itertools
import json
import sys
from pathlib import Path

import pytest
from pack_contract.errors import PackError

MARIGOLD = Path(__file__).parents[1] / "scripts/spikes/toon2d/marigold"
sys.path.insert(0, str(MARIGOLD))
from round_file import hint_schedule, parse_round  # noqa: E402

TEXT = (MARIGOLD / "data" / "round6.json").read_text(encoding="utf-8")


def changed(change) -> str:
    data = copy.deepcopy(json.loads(TEXT))
    change(data)
    return json.dumps(data)


def test_hints_stay_inside_their_part_of_the_pause():
    round_ = parse_round(TEXT)
    drawn = hint_schedule(round_, 100.0)
    first, second = drawn[: len(round_.hints[0])], drawn[len(round_.hints[0]) :]
    assert first[0]["at"] == 108.0 and first[-1]["at"] + first[-1]["dur"] < 114.0
    assert second[0]["at"] == 114.0 and second[-1]["at"] + second[-1]["dur"] < 120.0


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data.update(extra=1),
        lambda data: data["technique"].pop("formal"),
        lambda data: data["premise"][0].update(card=""),
        lambda data: data.update(reveal=[]),
        lambda data: data["premise"][0]["acted"][0].update(room="galley"),
        lambda data: data["premise"][0]["acted"][0].update(on="kitchen"),
        lambda data: data["premise"][1]["acted"][0].pop("who"),
        lambda data: data["premise"][3]["acted"][0].update(who="B"),
        lambda data: data["bubble"]["hint2"].append({"circle": [1, 1]}),
        lambda data: data["bubble"]["hint2"].append({"cross": [5000, 1]}),
        lambda data: data["bubble"]["hint2"].append({"cross": [True, 1]}),
        lambda data: data["bubble"]["hint1"].append({"line": [[1, 1]]}),
        lambda data: data["bubble"]["hint1"].append({"badge": "E", "x": 1, "y": 1}),
    ],
)
def test_a_bad_round_file_is_refused(change):
    with pytest.raises(PackError):
        parse_round(changed(change))


def test_the_clues_have_one_solution_and_the_answer_ticks_it():
    rows = {206: "saloon", 342: "infirmary", 478: "boiler", 614: "pilot"}
    columns = {535: "A", 705: "B", 875: "C", 1045: "D"}
    solutions = []
    for places in itertools.permutations(rows.values()):
        where = dict(zip("ABCD", places, strict=True))
        if (
            where["D"] == "boiler"
            and where["B"] != "saloon"
            and "infirmary" in (where["B"], where["D"])  # the two men
            and where["C"] not in ("saloon", "infirmary")
        ):
            solutions.append(where)
    marks = [item for step in parse_round(TEXT).reveal for item in step.draw]
    ticks = {columns[m["tick"][0]]: rows[m["tick"][1]] for m in marks if "tick" in m}
    assert solutions == [ticks]
