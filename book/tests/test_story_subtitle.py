"""The story cover measures its subtitle the way the template draws it (uppercase, spaced out)."""

import pytest

from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.cover_pdf import SUBTITLE_MAX_LINES, SUBTITLE_PT
from puzzlebook.design import story_subtitle
from puzzlebook.design.cover_html import _tracked_width

LONG = "2 Word Search Word Search Puzzles Featuring Cozy Mystery Puzzles And Cozy Puzzle Book"


def _fit(subtitle: str):
    config = load_config()
    return story_subtitle(subtitle, config, cover_geometry(config, 8)), config


def test_a_short_subtitle_stays_on_one_line():
    (lines, size), config = _fit("Cozy puzzles for quiet evenings")
    assert lines == ["Cozy puzzles for quiet evenings"]
    assert config.kdp.fonts.min_pt <= size <= SUBTITLE_PT


def test_a_long_subtitle_shrinks_until_every_line_fits_the_front():
    (lines, size), config = _fit(LONG)
    assert 1 < len(lines) <= SUBTITLE_MAX_LINES and size < SUBTITLE_PT
    assert size >= config.kdp.fonts.min_pt
    assert " ".join(lines) == LONG  # wrapped, never cut
    front_width = cover_geometry(config, 8).front.width
    assert all(_tracked_width(line, size) < front_width for line in lines)


def test_a_subtitle_that_cannot_fit_is_refused():
    with pytest.raises(ValueError, match="does not fit between the title and the author"):
        _fit(" ".join(["Cozy mystery word search puzzles"] * 8))
