"""The listing description, in the HTML tags that config `description_allowed_tags` lists.

Every count, page number and place name comes from the built book. The headline and hook are the
only words from elsewhere: a saved reply (ADR 0013), or a plain template line when none is saved.
"""

import re
from dataclasses import dataclass

from puzzlebook.config import ListingRules
from puzzlebook.core.models import BookSpec

_THEMES_SHOWN = 10  # sub-themes named in a plain book's list, so it stays readable
_TAG = re.compile(r"</?([A-Za-z][A-Za-z0-9]*)")
_SAYS_WORD_SEARCH = re.compile(
    r"\bword[\s-]+search(?:es)?\b(?:\s+puzzles?\b)?(?:\s+books?\b)?", re.IGNORECASE
)


@dataclass(frozen=True)
class ListingCopy:
    headline: str
    hook: str


def _plain(text: str) -> str:
    """KDP rejects stray angle brackets and an entity would show as typed, so refuse both."""
    if "<" in text or ">" in text:
        raise ValueError(f"The description text {text!r} holds a < or > character")
    return text


def _bullets(items: list[str], bold: bool) -> str:
    wrap = "<b>{}</b>" if bold else "{}"
    rows = "".join(f"<li>{wrap.format(_plain(item))}</li>" for item in items)
    return f"<ul>{rows}</ul>"


def puzzles_phrase(keyword: str) -> str:
    """The keyword as "... word search puzzles". A keyword that already says "word search" keeps it
    where it stands, so the words are never printed twice."""
    match = _SAYS_WORD_SEARCH.search(keyword)
    if match is None:
        return f"{keyword} word search puzzles"
    return f"{keyword[: match.start()]}word search puzzles{keyword[match.end() :]}"


def build_description(
    book: BookSpec,
    grid_size: int | None,
    keyword: str,
    copy: ListingCopy | None,
    rules: ListingRules,
) -> str:
    """Raise ValueError if a tag is not on KDP's list or the text is over its limit."""
    puzzles, story = len(book.puzzles), book.story
    mysteries = len(story.mysteries) if story else 0
    grid = f"{grid_size} x {grid_size} grids" if grid_size else ""
    each_on = f", each on a <b>{grid_size} x {grid_size} grid</b>" if grid_size else ""

    headline = copy.headline if copy else f"{puzzles} {puzzles_phrase(keyword)}"
    if mysteries:
        intro = f"Explore <b>{mysteries} mysteries</b> through <b>{puzzles} word search puzzles</b>"
    else:
        intro = f"Enjoy <b>{puzzles} word search puzzles</b>"
    blocks = [f"<p><b>{_plain(headline).upper()}</b></p>", f"<p>{intro}{each_on}.</p>"]
    if copy:
        blocks.append(f"<p>{_plain(copy.hook)}</p>")

    if story:
        places = [mystery.port for mystery in story.mysteries]
        heading = story.wording.listing_settings
    else:
        places = [puzzle.subtheme for puzzle in book.puzzles[:_THEMES_SHOWN]]
        places += ["And more"] if puzzles > _THEMES_SHOWN else []
        heading = "Themes include"
    blocks += [f"<p><b>{_plain(heading).upper()}:</b></p>", _bullets(places, bold=False)]

    # The same claims as the back-cover blurb: solutions are always printed at the back.
    details = [f"{puzzles} word search puzzles", grid]
    if mysteries:
        details += [f"{mysteries} mysteries to solve, plus a final puzzle"]
        details += ["Hints and solutions at the back of the book"]
    else:
        details += ["Solutions at the back of the book"]
    details += [f"{book.page_count} pages"]
    blocks += [
        "<p><b>BOOK DETAILS</b></p>",
        _bullets([item for item in details if item], bold=True),
    ]

    description = "".join(blocks)
    unknown = sorted(
        {tag.lower() for tag in _TAG.findall(description)} - set(rules.description_allowed_tags)
    )
    if unknown:
        raise ValueError(f"The description uses tags KDP does not list: {', '.join(unknown)}")
    if len(description) > rules.description_max_chars:
        raise ValueError(
            f"Description is {len(description)} characters; "
            f"KDP allows {rules.description_max_chars}"
        )
    return description
