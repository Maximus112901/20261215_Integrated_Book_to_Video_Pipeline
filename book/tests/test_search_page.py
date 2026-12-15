"""Saved search pages (ADR 0022). The page below is hand-made: no real listing or account data."""

from datetime import date

import pytest

from puzzlebook.cli import main
from puzzlebook.research import read_search_page

CAPTURED = date(2026, 11, 27)
BEST = "exact-aware-popularity-rank"


def card(ratings: str = "15 ratings", published: str = "Mar 22, 2026", classes: str = "") -> str:
    stars = f'<a aria-label="{ratings}"><span>(15)</span></a>' if ratings else ""
    return f"""<div data-component-type="s-search-result" class="s-result-item {classes}"><div>
        <h2>Secret Title</h2><img src="x.jpg">{stars}<span>Paperback</span>
        <span>{published}</span><span>$9.99</span><script>var a = "Sponsored";</script>
        </div></div>"""


def page(*cards: str, sort: str = BEST, count: str = "1-16 of over 60,000 results for") -> str:
    return f"""<html><head><title>Amazon.com: Space Mystery</title></head><body>
        <span>Deliver to Pat Example</span>
        <select><option value="{sort}" selected="">Sort</option></select>
        <span data-component-type="s-result-info-bar"><div><span>{count}</span></div></span>
        {"".join(cards)}<div>9 ratings in your cart</div></body></html>"""


def test_a_search_page_becomes_bands_only():
    html = page(card(), card("1,234 ratings", "Nov 28, 2023"))
    draft = read_search_page(html, CAPTURED, max_books=20)
    assert (draft.snapshot.keyword, draft.snapshot.result_count) == ("space mystery", 60000)
    assert [(book.review_band, book.age_band) for book in draft.snapshot.books] == [
        ("10_to_100", "6_to_12m"),
        ("over_1k", "12_to_36m"),
    ]
    assert draft.problems == []
    for private in ("Secret Title", "9.99", "Pat", "cart"):
        assert private not in draft.snapshot.model_dump_json()


def test_adverts_are_numbered_after_organic_books_and_gaps_are_reported():
    html = page(card(classes="AdHolder"), card("", "soon"), sort="relevanceblender-rank", count="")
    draft = read_search_page(html, CAPTURED, max_books=20)
    assert [(book.rank_position, book.sponsored) for book in draft.snapshot.books] == [
        (1, False),
        (2, True),
    ]
    assert draft.problems == [
        "the page is not sorted by Best Sellers",
        "no result count",
        "no rating count for position 1",
        "no publication date for position 1",
    ]


@pytest.mark.parametrize("html", [page(), "<html><title>Amazon.com: x</title></html>"])
def test_a_page_without_cards_is_refused(html):
    with pytest.raises(ValueError, match="not a search results page"):
        read_search_page(html, CAPTURED, max_books=20)


def test_command_writes_a_draft_that_passes_the_import_check(tmp_path, capsys):
    saved, draft = tmp_path / "search.html", tmp_path / "draft.json"
    saved.write_text(page(card()), encoding="utf-8")
    db = ["--db", str(tmp_path / "t.db"), "research"]
    step = ["search", "--page", str(saved), "--out", str(draft), "--captured", "2026-01-02"]
    assert main([*db, *step]) == 0
    assert main([*db, "import", "--file", str(draft), "--check"]) == 0
    assert "Checked: snapshot for 'space mystery' passes (1 books)" in capsys.readouterr().out


def test_command_writes_nothing_for_another_page(tmp_path, capsys):
    saved, draft = tmp_path / "other.html", tmp_path / "draft.json"
    saved.write_text("<html></html>", encoding="utf-8")
    code = main(
        ["--db", str(tmp_path / "t.db"), "research", "search", "--page", str(saved)]
        + ["--out", str(draft)]
    )
    assert code == 1 and not draft.exists()
    assert "Nothing written" in capsys.readouterr().out
