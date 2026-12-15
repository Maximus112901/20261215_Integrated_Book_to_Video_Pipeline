import pytest

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry, spine_width_in
from puzzlebook.core.layout import POINTS_PER_INCH


@pytest.mark.parametrize(
    ("pages", "paper", "expected_in"),
    [
        (24, "white", 24 * 0.002252),
        (120, "white", 0.27024),
        (300, "white", 0.6756),
        (24, "cream", 0.06),
        (120, "cream", 0.3),
        (300, "cream", 0.75),
    ],
)
def test_spine_width_follows_kdp_factors(pages, paper, expected_in):
    assert spine_width_in(pages, paper, load_config().kdp) == pytest.approx(expected_in)


@pytest.mark.parametrize(
    ("pages", "paper"), [(0, "white"), (-2, "white"), (25, "white"), (24, "glossy")]
)
def test_spine_width_refuses_bad_input(pages, paper):
    with pytest.raises(ValueError):
        spine_width_in(pages, paper, load_config().kdp)


def test_panels_tile_the_full_wrap_and_size_matches_formula():
    config = load_config()
    cover = cover_geometry(config, 100)
    bleed = config.kdp.bleed_in * POINTS_PER_INCH
    assert cover.width / POINTS_PER_INCH == pytest.approx(0.125 * 2 + 6 * 2 + 100 * 0.002252)
    assert cover.height / POINTS_PER_INCH == pytest.approx(9.25)
    assert cover.back.x == pytest.approx(bleed)
    assert cover.spine.x == pytest.approx(cover.back.x + cover.back.width)
    assert cover.front.x == pytest.approx(cover.spine.x + cover.spine.width)
    assert cover.front.x + cover.front.width + bleed == pytest.approx(cover.width)


def test_spine_text_needs_enough_pages():
    config = load_config()
    assert cover_geometry(config, 80).has_spine_text
    assert not cover_geometry(config, 78).has_spine_text


def test_cover_size_command(tmp_path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    main(
        [
            *db,
            "new-book",
            "--slug",
            "b",
            "--title",
            "T",
            "--author",
            "A",
            "--theme",
            "x",
            "--seed",
            "1",
            "--puzzles",
            "76",
        ]
    )
    assert main([*db, "cover-size", "--book", "b"]) == 0
    assert "Full cover: 12.4752 x 9.2500 in" in capsys.readouterr().out
