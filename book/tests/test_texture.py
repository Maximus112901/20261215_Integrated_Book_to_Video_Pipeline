"""Cover texture: seeded, inside its box, and switchable (no Edge needed)."""

import pytest

from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.design.cover_html import _texture
from puzzlebook.design.design_folder import load_design
from puzzlebook.design.texture import GRID_CELL_PT, grain_paths, letter_grid, mix_colour
from puzzlebook.puzzles.base import Rect
from tests.demo_words import word_lists


def test_mix_colour_ends_and_refusal():
    assert mix_colour("#000000", "#FFFFFF", 0) == "#000000"
    assert mix_colour("#000000", "#FFFFFF", 1) == "#FFFFFF"
    with pytest.raises(ValueError):
        mix_colour("#000000", "#FFFFFF", 1.5)


def test_same_seed_same_texture_and_another_seed_differs():
    first = letter_grid(1, 0, 0, 300, 100, "#000000", "#FFFFFF")
    assert first == letter_grid(1, 0, 0, 300, 100, "#000000", "#FFFFFF")
    assert first != letter_grid(2, 0, 0, 300, 100, "#000000", "#FFFFFF")
    assert grain_paths(1, 100, 100, "#111111", "#000000") == grain_paths(
        1, 100, 100, "#111111", "#000000"
    )


def test_grid_cells_stay_inside_the_box_and_fade_toward_the_edge():
    cells = letter_grid(3, 20, 40, 300, 110, "#000000", "#FFFFFF")
    for cell in cells:
        assert 20 <= float(cell["x"]) <= 320
        assert 40 <= float(cell["y"]) <= 150 + GRID_CELL_PT
    centre = min(cells, key=lambda cell: abs(float(cell["x"]) - 170))
    corner = cells[0]
    assert centre["colour"] > corner["colour"]  # brighter grey nearer the middle


def test_grain_specks_stay_inside_the_box():
    for path in grain_paths(4, 50, 80, "#222222", "#000000"):
        for command in path["d"].split("M")[1:]:
            x, y = command.split("h")[0].split()
            assert 0 <= float(x) <= 50 and 0 <= float(y) <= 80


def _book() -> BookSpec:
    return BookSpec(
        title="Cozy Murder Mystery Word Search",
        author="Test Author",
        seed=5,
        page_count=100,
        params={"size": 13},
        puzzles=[PuzzleContent(subtheme="Set 1", words=word_lists(1)[0])],
    )


def _design(tmp_path, extra=""):
    (tmp_path / "design.toml").write_text(
        'template = "story"\ntitle_font = "bebas-neue"\npalette = "navy"\n' + extra,
        encoding="utf-8",
    )
    return load_design(tmp_path)


def test_texture_is_on_by_default_and_off_without_a_design_or_with_both_switches_off(tmp_path):
    geometry = cover_geometry(load_config(), 100)
    region = Rect(geometry.front.x + 40, geometry.front.y + 100, 300, 150)
    assert _texture(_book(), geometry, region, None) is None
    texture = _texture(_book(), geometry, region, _design(tmp_path))
    assert texture["grain"] and texture["grid"]
    off = _design(tmp_path, "grain = false\ngrid = false\n")
    assert _texture(_book(), geometry, region, off) is None
