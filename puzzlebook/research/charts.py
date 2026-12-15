"""Reads a Best Sellers or New Releases page the owner saved by hand (ADR 0022); stores nothing.

The page is untrusted input: it is parsed, never rendered, and no link in it is followed. A saved
page also holds the owner's name, delivery location and cart, so text is collected only from inside
a book card (plus the page's own title and canonical address) and everything else is dropped.
Price, author and ASIN are on the card and are deliberately not read.
"""

import re
from dataclasses import dataclass
from html.parser import HTMLParser

_FORMATS = frozenset(
    {
        "Audible Audiobook",
        "Board book",
        "Calendar",
        "Cards",
        "Hardcover",
        "Kindle Edition",
        "Mass Market Paperback",
        "Paperback",
        "Spiral-bound",
    }
)
_REVIEW_COUNT = re.compile(r"\d{1,3}(,\d{3})*")
_MAX_TEXT_CHARS = 200


@dataclass(frozen=True)
class ChartEntry:
    position: int
    title: str
    format: str | None
    stars: str | None
    reviews: int | None


@dataclass(frozen=True)
class Chart:
    kind: str  # "Best Sellers" or "New Releases"
    page_title: str
    entries: list[ChartEntry]
    problems: list[str]


class _ChartReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.canonical = ""
        self.page_title = ""
        self.cards: list[dict] = []
        self._card_depth = 0  # open <div>s inside the current card; 0 means outside any card
        self._field: str | None = None  # the field whose element is open
        self._field_tag = ""
        self._field_depth = 0
        self._skipping = False  # inside <script> or <style>

    def handle_starttag(self, tag, attrs):
        attributes = {name: value or "" for name, value in attrs}
        if tag in ("script", "style"):
            self._skipping = True
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonical = attributes.get("href", "")
        if tag == "div":
            if attributes.get("id") == "gridItemRoot":
                self.cards.append({"text": []})
                self._card_depth = 1
            elif self._card_depth:
                self._card_depth += 1
        if self._field:
            if tag == self._field_tag:
                self._field_depth += 1
            return
        field = self._field_for(tag, attributes.get("class", ""))
        if field:
            self._field, self._field_tag, self._field_depth = field, tag, 1

    def _field_for(self, tag: str, classes: str) -> str | None:
        if tag == "title" and not self.page_title:
            return "page_title"
        if not self._card_depth:
            return None
        card = self.cards[-1]
        if "zg-bdg-text" in classes:
            return "rank"
        # The title and the author share this class family; the title comes first.
        if "p13n-sc-css-line-clamp" in classes and "title" not in card:
            return "title"
        if "a-icon-alt" in classes:
            return "stars"
        return None

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skipping = False
        if self._field and tag == self._field_tag:
            self._field_depth -= 1
            if not self._field_depth:
                self._field = None
        if tag == "div" and self._card_depth:
            self._card_depth -= 1

    def handle_data(self, data):
        text = " ".join(data.split())
        if self._skipping or not text:
            return
        if self._field == "page_title":
            self.page_title = f"{self.page_title} {text}".strip()
            return
        if not self._card_depth:
            return
        card = self.cards[-1]
        if self._field:
            card[self._field] = f"{card.get(self._field, '')} {text}".strip()
        card["text"].append(text)


def _clean(text: str) -> str:
    """One printable line: a title is printed to a terminal and read by an agent."""
    return "".join(character for character in text if character.isprintable())[:_MAX_TEXT_CHARS]


def _entry(card: dict) -> ChartEntry | None:
    rank = card.get("rank", "").lstrip("#")
    title = _clean(card.get("title", ""))
    if not (rank.isascii() and rank.isdigit() and title):
        return None
    texts = card["text"]
    stars = card.get("stars")
    reviews = None
    if stars in texts:
        following = texts[texts.index(stars) + 1 : texts.index(stars) + 2]
        if following and _REVIEW_COUNT.fullmatch(following[0]):
            reviews = int(following[0].replace(",", ""))
    return ChartEntry(
        position=int(rank),
        title=title,
        format=next((text for text in texts if text in _FORMATS), None),
        stars=_clean(stars) if stars else None,
        reviews=reviews,
    )


def read_chart(html: str, top: int) -> Chart:
    """The first `top` positions. Raises ValueError for a page that is not a chart or whose cards
    cannot be read; a single missing detail is reported and left empty, never guessed."""
    reader = _ChartReader()
    reader.feed(html)
    reader.close()
    if "/zgbs/" in reader.canonical or "/Best-Sellers" in reader.canonical:
        kind = "Best Sellers"
    elif "/new-releases/" in reader.canonical:
        kind = "New Releases"
    else:
        raise ValueError("not a Best Sellers or New Releases page")
    if not reader.cards:
        raise ValueError(f"a {kind} page with no book cards; Amazon may have changed its layout")
    entries, problems = [], []
    for number, card in enumerate(reader.cards[:top], start=1):
        entry = _entry(card)
        if entry is None:
            problems.append(f"card {number}: no rank or title could be read")
            continue
        missing = [name for name in ("format", "stars", "reviews") if getattr(entry, name) is None]
        if missing:
            problems.append(f"position {entry.position}: no {', '.join(missing)}")
        entries.append(entry)
    if not entries:
        raise ValueError(f"a {kind} page whose cards could not be read")
    return Chart(kind, _clean(reader.page_title), entries, problems)
