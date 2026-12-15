import pytest

from puzzlebook.config import Config, load_config
from puzzlebook.core.layout import max_puzzles, notes_pages, page_geometry, pages_for, plan_pages


def test_total_matches_target_and_is_even():
    plan = plan_pages(puzzle_count=60, solutions_per_page=4, total_pages=90)
    assert len(plan) == 90
    assert [page.number for page in plan] == list(range(1, 91))


def test_order_is_front_puzzles_solutions_padding_back():
    kinds = [page.kind for page in plan_pages(10, 4, 24)]
    assert kinds[:3] == ["title", "copyright", "howto"]
    assert kinds[3:13] == ["puzzle"] * 10
    assert kinds[13:16] == ["solutions"] * 3
    assert kinds[-1] == "back"
    assert set(kinds[16:-1]) == {"notes"}


def test_solutions_are_packed_in_puzzle_order():
    plan = plan_pages(10, 4, 24)
    packed = [page.puzzle_indexes for page in plan if page.kind == "solutions"]
    assert packed == [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9)]
    drawn = [page.puzzle_indexes[0] for page in plan if page.kind == "puzzle"]
    assert drawn == list(range(10))


def test_odd_total_and_overfull_book_are_refused():
    with pytest.raises(ValueError, match="even"):
        plan_pages(10, 4, 25)
    with pytest.raises(ValueError, match="more than"):
        plan_pages(40, 4, 24)


@pytest.mark.parametrize("total", [24, 80, 90, 100])
def test_max_puzzles_fills_the_book_exactly_or_with_little_padding(total):
    count = max_puzzles(total, 4)
    plan = plan_pages(count, 4, total)
    assert len(plan) == total
    assert sum(page.kind == "notes" for page in plan) < 4
    # One more puzzle must not fit.
    with pytest.raises(ValueError):
        plan_pages(count + 1, 4, total)


def test_gutter_swaps_sides_and_stays_inside_the_safe_area():
    config = load_config()
    recto, verso = page_geometry(config, 5, 90), page_geometry(config, 6, 90)
    assert recto.width == pytest.approx(6.125 * 72)
    # Recto: bleed on the right, gutter on the left. Verso: mirrored.
    assert recto.content.x == pytest.approx(0.5 * 72)
    assert verso.content.x == pytest.approx((0.125 + 0.5) * 72)
    assert recto.content.x + recto.content.width == pytest.approx((6 - 0.5) * 72)
    assert recto.number_baseline_y > (0.125 + 0.375) * 72


def test_gutter_below_the_kdp_minimum_is_refused():
    data = load_config().model_dump()
    data["layout"]["gutter_margin_in"] = 0.4
    with pytest.raises(ValueError, match="gutter"):
        page_geometry(Config.model_validate(data), 1, 200)  # 151-300 pages need 0.5 in


@pytest.mark.parametrize(("puzzles", "pages"), [(1, 6), (2, 8), (60, 80), (61, 82)])
def test_pages_for_is_the_smallest_even_total_that_fits(puzzles, pages):
    assert pages_for(puzzles, 4) == pages
    assert notes_pages(puzzles, 4, pages) in (0, 1)


def test_sixty_puzzles_give_eighty_pages_with_one_notes_page():
    assert notes_pages(60, 4, 80) == 1
