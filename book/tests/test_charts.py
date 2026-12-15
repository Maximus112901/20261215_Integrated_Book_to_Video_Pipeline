"""Saved chart pages (ADR 0022). The page below is hand-made: no real listing or account data."""

import io
import sys

import pytest

from puzzlebook.cli import main
from puzzlebook.research.charts import ChartEntry, read_chart

BEST = "https://www.amazon.com/Best-Sellers-Puzzles-Games/zgbs/books/4402"
NEW = "https://www.amazon.com/gp/new-releases/books/4402"


def card(rank: int, title: str, rating: str = "4.5 out of 5 stars", reviews: str = "1,606") -> str:
    stars = f'<i><span class="a-icon-alt">{rating}</span></i><span>{reviews}</span>'
    line = "_a_p13n-sc-css-line-clamp-1_b"
    return f"""<div id="gridItemRoot"><div><span class="zg-bdg-text">#{rank}</span>
        <img src="x.jpg"><a href="/dp/X"><div class="{line}">{title}</div></a>
        <div class="{line}">An Author</div>{stars if rating else ""}
        <span>Paperback</span><script>var hidden = "Hardcover";</script></div></div>"""


def page(canonical: str, *cards: str) -> str:
    return f"""<html><head><title>Amazon Best Sellers: Best Puzzles</title>
        <link rel="canonical" href="{canonical}"></head><body>
        <span id="glow-ingress-line1">Deliver to Pat Example</span>
        {"".join(cards)}<div>Paperback 99 in your cart</div></body></html>"""


def test_reads_the_top_entries_in_order():
    chart = read_chart(page(BEST, card(1, "First &amp; Best"), card(2, "Second")), top=1)
    assert chart.kind == "Best Sellers"
    assert chart.entries == [ChartEntry(1, "First & Best", "Paperback", "4.5 out of 5 stars", 1606)]
    assert chart.problems == []


def test_a_missing_rating_is_left_empty_and_reported():
    chart = read_chart(page(NEW, card(1, "Fresh", rating="")), top=10)
    assert chart.kind == "New Releases"
    assert (chart.entries[0].stars, chart.entries[0].reviews) == (None, None)
    assert chart.problems == ["position 1: no stars, reviews"]


def test_nothing_outside_the_cards_is_read():
    chart = read_chart(page(BEST, card(1, "Only")), top=10)
    assert "Pat" not in repr(chart) and "cart" not in repr(chart)


def test_control_characters_are_removed_from_a_title():
    chart = read_chart(page(BEST, card(1, "Red&#27;[31m Alert")), top=10)
    assert chart.entries[0].title == "Red[31m Alert"


@pytest.mark.parametrize(
    ("html", "message"),
    [
        (page("https://www.amazon.com/dp/X", card(1, "A")), "not a Best Sellers"),
        (page(BEST), "no book cards"),
        (page(BEST, '<div id="gridItemRoot"><span>changed</span></div>'), "could not be read"),
    ],
)
def test_a_page_that_is_not_a_readable_chart_is_refused(html, message):
    with pytest.raises(ValueError, match=message):
        read_chart(html, top=10)


def test_command_prints_each_chart_and_skips_other_pages(tmp_path, capsys):
    (tmp_path / "best.html").write_text(page(BEST, card(1, "Chart Book")), encoding="utf-8")
    (tmp_path / "product.html").write_text("<html></html>", encoding="utf-8")
    code = main(["--db", str(tmp_path / "t.db"), "research", "charts", "--folder", str(tmp_path)])
    out = capsys.readouterr().out
    assert code == 0
    assert "#1 | Paperback | 1606 reviews | Chart Book" in out
    assert "Skipped product.html" in out
    assert "Our books: none" in out


def test_command_fails_when_the_folder_holds_no_chart(tmp_path, capsys):
    code = main(["--db", str(tmp_path / "t.db"), "research", "charts", "--folder", str(tmp_path)])
    assert code == 1
    assert "No chart page" in capsys.readouterr().out


def test_command_prints_any_title_on_a_cp1252_output(tmp_path, monkeypatch):
    (tmp_path / "best.html").write_text(page(BEST, card(1, "Star \u2605")), encoding="utf-8")
    raw = io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(raw, encoding="cp1252"))
    code = main(["--db", str(tmp_path / "t.db"), "research", "charts", "--folder", str(tmp_path)])
    sys.stdout.flush()
    assert code == 0
    assert "Star \u2605" in raw.getvalue().decode("utf-8")
