"""The timeline plugin (ADR 0012): one solution, same bytes for a seed, pages that draw."""

from random import Random

import pytest
from pack_contract.timeline import orders_fitting, timeline_problem
from reportlab.pdfgen.canvas import Canvas

from puzzlebook.config import load_config
from puzzlebook.core.pdf import register_fonts
from puzzlebook.puzzles import REGISTRY
from puzzlebook.puzzles.base import Rect
from puzzlebook.puzzles.timeline import TIMELINE, TimelineParams

WORDS = ["LAMP", "ROPE", "KEY", "CUP", "BELL", "MAP", "COAT"]


def _make(count: int, seed: int):
    return TIMELINE.generate(TimelineParams(), WORDS[:count], Random(seed))


def test_the_plugin_is_in_the_registry():
    assert REGISTRY["timeline"] is TIMELINE
    assert TIMELINE.content_spec.kind == "words"


@pytest.mark.parametrize("count", [4, 5, 6, 7])
def test_every_seed_gives_exactly_one_order_and_it_is_the_hidden_one(count):
    for seed in range(25):
        puzzle = _make(count, seed)
        names = puzzle.data["events"]
        clues = [tuple(clue) for clue in puzzle.data["clues"]]
        assert timeline_problem(count, clues) is None
        (found,) = orders_fitting(count, clues)
        assert [names[event] for event in found] == puzzle.data["order"]


def test_the_same_seed_gives_the_same_puzzle():
    assert _make(5, 3).model_dump() == _make(5, 3).model_dump()
    assert _make(5, 3).data != _make(5, 4).data


def test_no_clue_is_left_over():
    puzzle = _make(6, 1)
    clues = [tuple(clue) for clue in puzzle.data["clues"]]
    for clue in clues:
        rest = [other for other in clues if other != clue]
        assert len(orders_fitting(6, rest)) > 1


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (["LAMP", "ROPE", "KEY"], "4 to 7"),
        (["LAMP", "ROPE", "KEY", "KEY"], "unique"),
        (["LAMP", "rope", "KEY", "CUP"], "letters A-Z"),
    ],
)
def test_bad_content_is_refused(content, message):
    with pytest.raises(ValueError, match=message):
        TIMELINE.generate(TimelineParams(), content, Random(0))


@pytest.mark.parametrize("solution", [False, True])
def test_the_pages_draw_inside_a_box(tmp_path, solution):
    register_fonts(load_config())
    canvas = Canvas(str(tmp_path / "page.pdf"))
    TIMELINE.render(_make(7, 2), canvas, Rect(40, 40, 400, 300), solution)
    canvas.save()
    assert (tmp_path / "page.pdf").stat().st_size > 0


def test_a_font_under_the_minimum_is_refused(tmp_path):
    register_fonts(load_config())
    puzzle = TIMELINE.generate(TimelineParams(list_font_pt=6.0), WORDS[:4], Random(0))
    with pytest.raises(ValueError, match="minimum"):
        TIMELINE.render(puzzle, Canvas(str(tmp_path / "x.pdf")), Rect(0, 0, 300, 300), False)
