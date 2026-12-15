"""Format 7: a richer board and a second fact per clue (ADR 0009 of the repository)."""

import copy
import json

import pytest
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_contract.story import ClueFact
from tests.pack_data import PACKS, SIZES

BASE = json.loads((PACKS / "story_v6.video_pack.json").read_text(encoding="utf-8"))


def clue(kind: str, *names: str, also: tuple[str, ...]) -> dict:
    return {"fact": kind, "names": list(names), "also": {"fact": also[0], "names": list(also[1:])}}


def rich_pack() -> dict:
    """The format 6 fixture, moved to format 7 with motives, windows and methods.

    The fixture mystery has 3 suspects, 3 places, 3 items and 4 puzzles. Its clues alone leave one
    culprit. Here each puzzle also carries a second fact, so the richer board has one answer."""
    data = copy.deepcopy(BASE)
    data["format_version"] = 7
    value = data["story"]["cases"][0]["value"]
    value["motives"] = ["Debt", "Envy", "Fear"]
    value["windows"] = ["Dusk", "Night", "Dawn"]
    value["methods"] = ["Strike", "Poison", "Choke"]
    value["solution"].update(motive="Debt", window="Night", method="Strike")
    value["clues"] = [
        clue("not_culprit", "Baker", also=("not_weapon", "Rope")),
        clue("not_culprit", "Vicar", also=("method", "Spade", "Strike")),
        clue("at", "Gardener", "Orchard", also=("in_window", "Gardener", "Night")),
        clue("carried", "Gardener", "Spade", also=("motive", "Gardener", "Debt")),
    ]
    return data


def read(data: dict):
    return parse_pack(json.dumps(data, sort_keys=True), video_grid_sizes=SIZES)


SENTENCES = [
    "The Baker is innocent, and the Rope was not used.",
    "The Vicar is innocent, and the Spade was used to Strike.",
    "The Gardener was in the Orchard, free at Night.",
    "The Gardener held the Spade, driven by Debt.",
]


def retell(puzzle: dict, sentence: str) -> None:
    """Print `sentence` as the clue, and write its letters into the first unused cells of every
    grid, so the grid check of the reader still passes."""
    puzzle["clue"] = sentence
    letters = "".join(char for char in sentence.upper() if "A" <= char <= "Z")
    for grid in puzzle["grids"]:
        used = set()
        for placement in grid["placements"]:
            for step in range(len(placement["word"])):
                used.add(
                    (
                        placement["row"] + step * placement["dr"],
                        placement["col"] + step * placement["dc"],
                    )
                )
        free = [
            (row, col)
            for row in range(grid["size"])
            for col in range(grid["size"])
            if (row, col) not in used
        ]
        rows = [list(row) for row in grid["rows"]]
        for (row, col), letter in zip(free, letters, strict=False):
            rows[row][col] = letter
        grid["rows"] = ["".join(row) for row in rows]


def say_all(data: dict) -> None:
    for puzzle, sentence in zip(data["puzzles"], SENTENCES, strict=True):
        retell(puzzle, sentence)
    data["case"]["clues"] = list(SENTENCES)


def test_a_format_7_story_reads_both_facts_and_the_richer_board():
    data = rich_pack()
    say_all(data)
    mystery = read(data).story.mysteries[0]
    assert mystery.methods == ("Strike", "Poison", "Choke")
    assert isinstance(mystery.clues[0].also, ClueFact)
    assert len(mystery.facts()) == 8
    assert mystery.solution.motive == "Debt"


def test_clues_that_leave_more_than_one_answer_are_refused():
    data = rich_pack()
    data["story"]["cases"][0]["value"]["clues"][3]["also"] = {
        "fact": "not_scene",
        "names": ["Chapel"],
    }
    say_all(data)
    with pytest.raises(PackError, match="leave"):
        read(data)


def test_format_6_reads_none_of_the_richer_parts():
    """An unknown key is a warning, never a repair (ADR 0002). A writer fails on that warning."""
    data = rich_pack()
    data["format_version"] = 6
    value = data["story"]["cases"][0]["value"]
    value["clues"] = BASE["story"]["cases"][0]["value"]["clues"]
    book = read(data)
    assert book.story.mysteries[0].methods == ()
    assert any("motives" in warning for warning in book.warnings)


def test_a_richer_kind_is_an_error_in_format_6():
    data = copy.deepcopy(BASE)
    data["story"]["cases"][0]["value"]["clues"][0] = {
        "fact": "motive",
        "names": ["Gardener", "Debt"],
    }
    with pytest.raises(PackError, match="fact"):
        read(data)


def test_a_fact_that_the_board_cannot_hold_is_refused():
    data = rich_pack()
    data["story"]["cases"][0]["value"]["clues"][1]["also"] = {
        "fact": "method",
        "names": ["Spade", "Smother"],
    }
    say_all(data)
    with pytest.raises(PackError, match="not on the board"):
        read(data)


def test_a_second_fact_cannot_hold_a_third():
    data = rich_pack()
    value = data["story"]["cases"][0]["value"]
    value["clues"][1]["also"]["also"] = {"fact": "not_scene", "names": ["Chapel"]}
    say_all(data)
    book = read(data)
    assert book.story.mysteries[0].clues[1].also.also is None
    assert any("also" in warning for warning in book.warnings)


def test_a_puzzle_clue_must_say_the_names_of_its_second_fact():
    data = rich_pack()
    say_all(data)
    retell(data["puzzles"][2], "The Gardener was in the Orchard.")
    data["case"]["clues"][2] = "The Gardener was in the Orchard."
    with pytest.raises(PackError, match="does not say"):
        read(data)


def with_deductions(data: dict, **keys) -> dict:
    data["story"]["cases"][0]["value"].update(keys)
    say_all(data)
    return data


def herring_pack(**keys) -> dict:
    """Clue 1 now points at the Baker, who is innocent, and still rules the Baker out."""
    data = rich_pack()
    data["story"]["cases"][0]["value"]["clues"][0] = clue(
        "carried", "Baker", "Rope", also=("not_culprit", "Baker")
    )
    data["story"]["cases"][0]["value"].update(keys)
    say_all(data)
    sentence = "The Baker held the Rope, and the Baker is innocent."
    retell(data["puzzles"][0], sentence)
    data["case"]["clues"][0] = sentence
    return data


def test_herrings_and_steps_are_read_and_checked():
    data = herring_pack(
        herrings=[1],
        steps=[
            {"deduction": ["not", "suspect", "Baker"], "clues": [1]},
            {"deduction": ["is", "suspect", "Gardener"], "clues": [1, 2, 3, 4]},
        ],
    )
    mystery = read(data).story.mysteries[0]
    assert mystery.herrings == (0,)
    assert mystery.steps[1].clues == (0, 1, 2, 3, 4, 5, 6, 7)


def test_a_herring_on_a_clue_that_is_not_a_suspect_pointer_is_refused():
    with pytest.raises(PackError, match="herring"):
        read(with_deductions(rich_pack(), herrings=[1]))


def test_a_step_that_does_not_follow_is_refused():
    data = with_deductions(
        rich_pack(), steps=[{"deduction": ["is", "suspect", "Gardener"], "clues": [1]}]
    )
    with pytest.raises(PackError, match="does not follow"):
        read(data)


def test_a_step_with_a_bad_shape_is_refused():
    data = with_deductions(
        rich_pack(), steps=[{"deduction": ["maybe", "suspect", "Gardener"], "clues": [1]}]
    )
    with pytest.raises(PackError, match="expected"):
        read(data)
