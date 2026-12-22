"""The Marigold round file: the strict parser, the pause timing and the one solution of round 6."""

import copy
import importlib.util
import itertools
import json
import sys
from pathlib import Path

import pytest
from pack_contract.errors import PackError

MARIGOLD = Path(__file__).parents[1] / "scripts/spikes/toon2d/marigold"
sys.path.insert(0, str(MARIGOLD))
from round_file import hint_schedule, parse_round  # noqa: E402

ROUNDS = [
    (MARIGOLD / "data" / f"round{number}.json").read_text(encoding="utf-8")
    for number in range(1, 7)
]
TEXT = ROUNDS[5]


def changed(change) -> str:
    data = copy.deepcopy(json.loads(TEXT))
    change(data)
    return json.dumps(data)


@pytest.mark.parametrize("text", ROUNDS)
def test_hints_stay_inside_their_part_of_the_pause(text):
    round_ = parse_round(text)
    drawn = hint_schedule(round_, 100.0)
    first, second = drawn[: len(round_.hints[0])], drawn[len(round_.hints[0]) :]
    assert first[0]["at"] == 108.0 and first[-1]["at"] + first[-1]["dur"] < 114.0
    assert second[0]["at"] == 114.0 and second[-1]["at"] + second[-1]["dur"] < 120.0


def test_the_answers_of_rounds_1_to_5_follow_from_their_clues():
    answers = [parse_round(text).answer for text in ROUNDS[:5]]
    # 1: struck twelve, five minutes to arrive, dead twenty-five minutes by then
    assert (12 * 60 + 5 - 25) == 11 * 60 + 40 and "11:40" in answers[0]
    # 2: heeled prints, so only the two who wear heeled boots
    assert [
        who for who, heeled in zip("ABCD", (True, False, True, False), strict=True) if heeled
    ] == ["A", "C"]
    assert "A or C" in answers[1]
    # 3: exactly one of three is false, and the doctor's statement is Barnaby's
    liars = [
        false_one
        for false_one in range(3)
        if (false_one != 0) == (false_one != 1)  # statements 1 and 2 stand or fall together
    ]
    assert liars == [2] and answers[2].startswith("Silas lied")
    # 4: the keys left add up to 70
    assert [sum(range(1, 13)) - 70] == [8] and "Key 8" in answers[3]
    # 5: not blue-black rules Barnaby's pen out; blue-black names no one pen
    assert answers[4] == "Not Barnaby's pen"


def test_the_key_board_marks_no_key_as_the_missing_one():
    acted = [action for step in parse_round(ROUNDS[3]).premise for action in step.acted]
    assert {tuple(sorted(action)) for action in acted} == {("do", "on")}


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


def test_a_scene_does_not_depend_on_what_came_before_it():
    """The same panels, forty seconds later in the video, rebase to the same clip."""
    path = MARIGOLD.parent / "engine" / "toon2d" / "rebase.py"
    spec = importlib.util.spec_from_file_location("toon2d_rebase", path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)

    def panels(start):
        return [
            {"kind": "card", "at": start + 1, "until": start + 3, "lines": [[start + 1, "a"]]},
            {"kind": "board", "at": start + 3, "until": start + 9, "tick_at": start + 4},
            {
                "kind": "ship",
                "events": [{"at": start + 1, "cross": start + 2}],
                "draw": [{"cross": [535, 206], "at": start + 5, "dur": 0.2}],
                "ring": {"at": start + 6, "dur": 20},
            },
        ]

    assert engine.rebase(panels(40.0), 40.0) == engine.rebase(panels(0.0), 0.0)
