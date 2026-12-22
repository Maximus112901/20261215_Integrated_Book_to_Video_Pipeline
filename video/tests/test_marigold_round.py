"""The Marigold round file: the strict parser, the drawing times and the story's one killer."""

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
from round_file import parse_round, scheduled  # noqa: E402

ROUNDS = [
    (MARIGOLD / "data" / f"round{number}.json").read_text(encoding="utf-8")
    for number in range(1, 7)
]
TEXT = ROUNDS[5]


def changed(change) -> str:
    data = copy.deepcopy(json.loads(TEXT))
    change(data)
    return json.dumps(data)


def killers(skip: int = 0) -> list[str]:
    """Who can still be the killer, over every placing of four, with one round's clue left out."""
    places = ("pilot", "saloon", "infirmary", "bank", "elsewhere")
    found = set()
    for spots in itertools.product(places, repeat=4):
        where = dict(zip("ABCD", spots, strict=True))
        upstairs = [who for who in where if where[who] == "pilot"]
        if len(upstairs) != 1:
            continue
        timed = skip != 1
        # 2: the ship is in the lock, Silas on the bank, somebody in both lit rooms
        if (
            timed
            and skip != 2
            and (where["D"] != "bank" or not {"saloon", "infirmary"} <= set(spots))
        ):
            continue
        # 3 and 4: the one print on the wet steps was not made by Dr. Frost's sole
        if skip not in (3, 4) and upstairs[0] == "C":
            continue
        # 5: the only cough aboard was at the jar
        if timed and skip != 5 and where["B"] != "infirmary":
            continue
        found.add(upstairs[0])
    return sorted(found)


@pytest.mark.parametrize("text", ROUNDS)
def test_every_round_file_is_accepted(text):
    assert parse_round(text).premise


def test_the_story_has_one_killer_and_the_final_board_places_them_upstairs():
    board = parse_round(TEXT).board
    upstairs = [who for who, room in board.placed.items() if room == "pilot"]
    assert killers() == upstairs == ["A"]


@pytest.mark.parametrize("skip", [1, 2, 3, 4, 5])
def test_no_round_can_be_left_out(skip):
    assert len(killers(skip)) > 1


def test_no_board_clears_the_killer_before_the_last_round():
    boards = [parse_round(text).board for text in ROUNDS]
    assert not any("A" in board.cleared for board in boards)
    assert all("A" not in board.placed for board in boards[:5])


def test_a_pause_is_drawn_on_only_with_a_picture_clue():
    assert [bool(parse_round(text).picture) for text in ROUNDS] == [False] * 3 + [True] + [
        False
    ] * 2


def test_items_are_drawn_one_after_another_inside_their_time():
    drawn = scheduled(parse_round(ROUNDS[0]).reveal[0].draw, 10.0, 14.0)
    assert drawn[0]["at"] == 10.0 and drawn[-1]["at"] + drawn[-1]["dur"] < 14.0
    assert scheduled((), 10.0, 14.0) == []


@pytest.mark.parametrize(
    "change",
    [
        lambda data: data.update(extra=1),
        lambda data: data["premise"][0].update(card=""),
        lambda data: data.update(reveal=[]),
        lambda data: data["premise"][0]["acted"][0].update(room="galley"),
        lambda data: data["premise"][0]["acted"][0].update(on="kitchen"),
        lambda data: data["premise"][2]["acted"][0].update(what="cannon"),
        lambda data: data["premise"][2]["acted"][0].pop("what"),
        lambda data: data["reveal"][1]["draw"].append({"circle": [1, 1]}),
        lambda data: data["reveal"][1]["draw"].append({"cross": [5000, 1]}),
        lambda data: data["reveal"][1]["draw"].append({"cross": [True, 1]}),
        lambda data: data["reveal"][1]["draw"].append({"line": [[1, 1]]}),
        lambda data: data["reveal"][1]["draw"].append({"badge": "E", "x": 1, "y": 1}),
        lambda data: data["reveal"][1]["draw"].append({"sole": "boot", "x": 1, "y": 1}),
        lambda data: data["reveal"][1]["draw"].append({"sole": "ship", "x": 1, "y": 1, "flip": 1}),
        lambda data: data["board"].update(cleared=["E"]),
        lambda data: data["premise"][2]["acted"][0].update(count=0),
        lambda data: data["board"]["placed"].update(A="galley"),
        lambda data: data["board"]["notes"].update(galley="x"),
        lambda data: data["board"].pop("time"),
    ],
)
def test_a_bad_round_file_is_refused(change):
    with pytest.raises(PackError):
        parse_round(changed(change))


def test_a_scene_does_not_depend_on_what_came_before_it():
    """The same panels, forty seconds later in the video, rebase to the same clip."""
    path = MARIGOLD.parent / "engine" / "toon2d" / "rebase.py"
    spec = importlib.util.spec_from_file_location("toon2d_rebase", path)
    engine = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(engine)

    def panels(start):
        return [
            {"kind": "bubble", "at": start + 1, "until": start + 3, "lines": [[start + 1, "a"]]},
            {"kind": "case", "at": start + 3, "until": start + 9, "new_at": start + 4},
            {"kind": "strip", "notes": [{"at": start + 2}]},
            {
                "kind": "ship",
                "events": [{"at": start + 1}],
                "draw": [{"cross": [535, 206], "at": start + 5, "dur": 0.2}],
                "ring": {"at": start + 6, "dur": 20},
            },
        ]

    assert engine.rebase(panels(40.0), 40.0) == engine.rebase(panels(0.0), 0.0)
