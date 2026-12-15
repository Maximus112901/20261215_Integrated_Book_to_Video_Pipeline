"""Reads a search results page the owner saved by hand into a draft snapshot (ADR 0022).

The page is untrusted input: it is parsed, never rendered, and no link in it is followed. Text is
collected only from the book cards, the result count bar and the page's title; the header (name,
delivery location, cart) is dropped. Only bands and flags leave this module: titles, prices,
authors and ASINs are never returned.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser

from puzzlebook.research.snapshot import AgeBand, BookSignal, ReviewBand, Snapshot

_PAGE_TITLE = re.compile(r"Amazon\.com\s*:\s*(.+)")
_RESULT_COUNT = re.compile(r"([\d,]+) results")
_RATINGS = re.compile(r"([\d,]+) ratings?")
_PUBLISHED = re.compile(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{1,2}, \d{4}")
_BEST_SELLERS_SORT = "exact-aware-popularity-rank"


@dataclass(frozen=True)
class SearchDraft:
    snapshot: Snapshot
    problems: list[str]


class _SearchReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.page_title = ""
        self.sort = ""
        self.count_text: list[str] = []
        self.cards: list[dict] = []
        # Open <div>s inside the current card or count bar; 0 means outside it.
        self._depth = {"card": 0, "count": 0}
        self._in_title = False
        self._skipping = False  # inside <script> or <style>

    def handle_starttag(self, tag, attrs):
        attributes = {name: value or "" for name, value in attrs}
        if tag in ("script", "style"):
            self._skipping = True
        elif tag == "title" and not self.page_title:
            self._in_title = True
        elif tag == "option" and "selected" in attributes:
            if attributes.get("value", "").endswith("-rank"):
                self.sort = attributes["value"]
        component = attributes.get("data-component-type")
        if tag in ("div", "span"):
            starts = {"card": "s-search-result", "count": "s-result-info-bar"}
            for region, marker in starts.items():
                if component == marker:
                    self._depth[region] = 1
                    if region == "card":
                        classes = attributes.get("class", "").split()
                        self.cards.append({"text": [], "labels": [], "ad": "AdHolder" in classes})
                elif tag == "div" and self._depth[region]:
                    self._depth[region] += 1
        if self._depth["card"] and attributes.get("aria-label"):
            self.cards[-1]["labels"].append(attributes["aria-label"].strip())

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skipping = False
        elif tag == "title":
            self._in_title = False
        elif tag == "div":
            for region, depth in self._depth.items():
                if depth:
                    self._depth[region] = depth - 1

    def handle_data(self, data):
        text = " ".join(data.split())
        if self._skipping or not text:
            return
        if self._in_title:
            self.page_title = f"{self.page_title} {text}".strip()
        if self._depth["count"]:
            self.count_text.append(text)
        if self._depth["card"]:
            self.cards[-1]["text"].append(text)


def _review_band(card: dict) -> ReviewBand | None:
    for label in card["labels"]:
        found = _RATINGS.fullmatch(label)
        if found:
            count = int(found.group(1).replace(",", ""))
            if count < 10:
                return "under_10"
            if count < 100:
                return "10_to_100"
            return "100_to_1k" if count < 1000 else "over_1k"
    return None


def _age_band(card: dict, captured: date) -> AgeBand | None:
    """From the first publication date on the card; whole months up to the capture date."""
    for text in card["text"]:
        if not _PUBLISHED.fullmatch(text):
            continue
        try:
            published = datetime.strptime(text, "%b %d, %Y").date()
        except ValueError:
            return None
        months = (captured.year - published.year) * 12 + captured.month - published.month
        months -= captured.day < published.day
        if months < 6:
            return "under_6m"
        if months < 12:
            return "6_to_12m"
        return "12_to_36m" if months < 36 else "over_36m"
    return None


def read_search_page(
    html: str, captured: date, max_books: int, keyword: str | None = None
) -> SearchDraft:
    """Raises ValueError for a page that is not a search page or has no book cards; a single value
    that cannot be read is left null and reported, never guessed."""
    reader = _SearchReader()
    reader.feed(html)
    reader.close()
    title = _PAGE_TITLE.fullmatch(reader.page_title)
    if not reader.cards or not title:
        raise ValueError("not a search results page, or Amazon may have changed its layout")
    problems = []
    if reader.sort != _BEST_SELLERS_SORT:
        problems.append("the page is not sorted by Best Sellers")
    count = _RESULT_COUNT.search(" ".join(reader.count_text))
    if not count:
        problems.append("no result count")

    sponsored = [
        card["ad"] or any(text.startswith("Sponsored") for text in card["text"])
        for card in reader.cards
    ]
    # Organic books are numbered from 1 in page order; adverts follow, so positions stay distinct.
    ordered = sorted(zip(sponsored, reader.cards, strict=True), key=lambda pair: pair[0])
    if len(ordered) > max_books:
        problems.append(f"{len(ordered)} cards; only the first {max_books} are kept")
    books = [
        BookSignal(
            rank_position=position,
            sponsored=is_advert,
            bsr_band=None,
            review_band=_review_band(card),
            page_count=None,
            age_band=_age_band(card, captured),
            cover_style=None,
            low_effort=None,
            independent_publisher=None,
        )
        for position, (is_advert, card) in enumerate(ordered[:max_books], start=1)
    ]
    for field, label in (("review_band", "rating count"), ("age_band", "publication date")):
        missing = [str(book.rank_position) for book in books if getattr(book, field) is None]
        if missing:
            problems.append(f"no {label} for position {', '.join(missing)}")
    snapshot = Snapshot(
        schema_version=1,
        keyword=keyword or " ".join(title.group(1).split()).lower(),
        captured=captured,
        result_count=int(count.group(1).replace(",", "")) if count else None,
        autocomplete=[],
        books=books,
    )
    return SearchDraft(snapshot, problems)
