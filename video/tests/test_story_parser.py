"""The `story` block is untrusted input, and a fault in it would show only in a finished video."""

import dataclasses
import json
import re
from pathlib import Path

import pytest

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.clue import clue_cells
from kdp_longform.domain.errors import PackError, PackErrors
from kdp_longform.main import main

ROOT = Path(__file__).resolve().parents[1]
# Invented story text. The grids come from the factory's own case file generator.
FIXTURE = Path(__file__).parent / "fixtures" / "video_pack" / "story_v2.video_pack.json"
SIZES = frozenset({12, 13, 15, 17})


def load_fixture() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def parse(data):
    return parse_pack(json.dumps(data), video_grid_sizes=SIZES)


def value(data, mystery=0) -> dict:
    return data["story"]["cases"][mystery]["value"]


def puzzle(data, index=0) -> dict:
    return data["puzzles"][index]


def test_fixture_loads_two_mysteries_with_their_puzzles():
    book = parse(load_fixture())
    first, second = book.story.mysteries
    assert (first.number, first.port, second.number) == (1, "Lantern Pier", 2)
    assert [item.case.mystery for item in book.puzzles] == [1, 1, 1, 2, 2, 2]
    assert first.solution.culprit == "Captain" and len(first.beats) == 3


def test_every_grid_of_the_fixture_spells_its_clue():
    for item in parse(load_fixture()).puzzles:
        for grid in item.grids:
            spelled = grid.letters_at(clue_cells(grid, item.case.clue))
            assert spelled == re.sub("[^A-Z]", "", item.case.clue.upper())


def test_finale_text_is_not_loaded():
    book = parse(load_fixture())
    assert "NEVER SHOWN" not in repr(dataclasses.asdict(book))


def test_item_tags_are_kept_in_item_order_and_default_to_plain():
    data = load_fixture()
    items = value(data)["items"]
    value(data)["item_tags"] = ["blade"] + ["plain"] * (len(items) - 1)
    tagged = parse(data).story.mysteries[0]
    assert tagged.item_tags == ("blade",) + ("plain",) * (len(items) - 1)
    del value(data)["item_tags"]
    assert parse(data).story.mysteries[0].item_tags == ("plain",) * len(items)


def test_narrative_may_be_absent():
    data = load_fixture()
    for key in ("opening", "beats", "reveal"):
        del value(data)[key]
    first = parse(data).story.mysteries[0]
    assert (first.opening, first.beats, first.reveal) == (None, None, None)


def test_unknown_story_keys_warn():
    data = load_fixture()
    data["story"]["extra"] = value(data)["extra"] = 1
    warnings = parse(data).warnings
    assert any("$.story: unknown key" in text for text in warnings)
    assert any("$.story.cases[0].value: unknown key" in text for text in warnings)


def parent_of(data, path):
    for key in path[:-1]:
        data = data[key]
    return data


def change(path, new):
    def apply(data):
        parent_of(data, path)[path[-1]] = new

    return apply


def drop(path):
    def apply(data):
        del parent_of(data, path)[path[-1]]

    return apply


def shorten(key):
    return lambda data: value(data)[key].pop()


def swap_missing_words(data):
    words = value(data)["missing_words"]
    words[0], words[1] = words[1], words[0]


def interleave_mysteries(data):
    puzzle(data, 2)["position"], puzzle(data, 3)["position"] = 4, 3


def move_to_other_mystery(data):
    puzzle(data, 2)["mystery"] = 2


FIRST = ["story", "cases", 0]
VALUE = [*FIRST, "value"]
CLUE = [*VALUE, "clues", 0]
REJECTED = {
    "no story": (drop(["story"]), "$.story: required"),
    "mystery with no clues": (change([*VALUE, "clues"], []), "at least one clue"),
    "blank board name": (change([*VALUE, "suspects", 0], " "), "must not be blank"),
    "repeated board name": (change([*VALUE, "places", 0], "captain"), "on the board twice"),
    "story is not an object": (change(["story"], []), "$.story: expected an object"),
    "no mysteries": (change(["story", "cases"], []), "at least one mystery"),
    "no finale": (drop(["story", "finale"]), "$.story.finale"),
    "mystery numbers with a gap": (change(["story", "cases", 1, "position"], 3), "1 to N"),
    "mystery without a number": (drop(["puzzles", 0, "mystery"]), "$.puzzles[0].mystery"),
    "puzzle without a clue": (drop(["puzzles", 0, "clue"]), "$.puzzles[0].clue"),
    "puzzle without a missing word": (drop(["puzzles", 0, "missing_word"]), "missing_word"),
    "puzzle of an unknown mystery": (change(["puzzles", 5, "mystery"], 9), "no mystery 9"),
    "unequal puzzles and clues": (move_to_other_mystery, "2 puzzles but 3 clues"),
    "puzzles not consecutive": (interleave_mysteries, "not consecutive"),
    "missing words out of order": (swap_missing_words, "the story says"),
    "fewer missing words than clues": (shorten("missing_words"), "3 clues but 2 missing words"),
    "fewer beats than clues": (shorten("beats"), "2 beats but 3 clues"),
    "partial narrative": (drop([*VALUE, "reveal"]), "all present or all absent"),
    "unknown fact": (change([*CLUE, "fact"], "saw"), "must be one of"),
    "wrong name count": (change([*CLUE, "names"], ["Captain"]), "takes 2 name(s)"),
    "name in the wrong slot": (
        change([*CLUE, "names"], ["Cellar", "Captain"]),
        "board's suspect list",
    ),
    "solution off the board": (change([*VALUE, "solution", "item"], "Spoon"), "board's item list"),
    "crosses out the weapon": (
        change([*VALUE, "clues", 1, "names"], ["Anchor"]),
        "crosses out 'Anchor'",
    ),
    "crosses out the culprit": (
        change([*VALUE, "clues", 2, "names"], ["Captain"]),
        "crosses out 'Captain'",
    ),
    "crosses out the place": (
        change([*VALUE, "clues", 1], {"fact": "not_scene", "names": ["Cellar"]}),
        "crosses out 'Cellar'",
    ),
    "clue name not in the sentence": (
        change([*CLUE, "names"], ["Painter", "Cellar"]),
        "does not say Painter",
    ),
    "missing word off the board": (change([*VALUE, "missing_words", 0], "TIDE"), "not a name"),
    "item tags of the wrong count": (change([*VALUE, "item_tags"], ["blade"]), "tags but"),
    "two hints": (shorten("hints"), "expected 3 hints"),
    "last hint hides the answer": (change([*VALUE, "hints", 2], "The Captain."), "must name"),
    "wrong clue": (change(["puzzles", 0, "clue"], "The Captain was in the Attic."), "spell"),
}


@pytest.mark.parametrize("name", REJECTED)
def test_invalid_story_is_rejected_with_a_path(name):
    apply, expected = REJECTED[name]
    data = load_fixture()
    apply(data)
    with pytest.raises(PackError, match=re.escape(expected)):
        parse(data)


def test_every_bad_grid_is_listed_with_its_id():
    data = load_fixture()
    puzzle(data)["clue"] = "The Captain was in the Cellor."
    with pytest.raises(PackErrors) as error_info:
        parse(data)
    grid_ids = [error.grid_id for error in error_info.value.errors if error.grid_id]
    assert grid_ids == [grid["grid_id"] for grid in puzzle(data)["grids"]]


def test_check_pack_lists_mysteries_without_spoilers(capsys):
    assert main(["--root", str(ROOT), "check-pack", str(FIXTURE)]) == 0
    printed = capsys.readouterr().out
    assert "mystery 1 (Lantern Pier): puzzles 1 to 3" in printed
    assert "mystery 2 (Copper Mill): puzzles 4 to 6" in printed
    for spoiler in ("Captain", "Anchor", "NEVER SHOWN", "wheel stopped"):
        assert spoiler not in printed
