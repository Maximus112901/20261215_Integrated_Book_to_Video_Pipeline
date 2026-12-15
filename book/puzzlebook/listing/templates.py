"""Listing copy filled from templates (FR-50, FR-51). No chatbot, so it adds nothing to the text
disclosure; the owner's typed inputs are untrusted and checked here, at the boundary."""

import re
from dataclasses import dataclass, field

from puzzlebook.config import ListingRules
from puzzlebook.content.wordlists import Screen, to_entry
from puzzlebook.core.models import BookSpec
from puzzlebook.listing.description import ListingCopy, build_description, puzzles_phrase

RELATED_TERMS = 2
_SUGGESTION_SUFFIXES = ("word search", "word search puzzle book", "puzzle book", "word find")
# Phrases shoppers type that the title does not hold. None claims anything about the book.
_GENERIC_SUGGESTIONS = (
    "puzzles for adults",
    "brain games for adults",
    "activity puzzles for grown ups",
    "relaxing puzzle gift",
    "brain teasers",
    "hidden puzzle fun",
)
_STORY_SUGGESTIONS = ("detective puzzles", "whodunit puzzles", "clue solving puzzles")
_FOOTER_TEMPLATE = "_Filled from a template, no chatbot; counts come from the built book._"
_FOOTER_CHATBOT = (
    "_Counts and places come from the built book. The headline and hook were written by a "
    "chatbot (see disclosure.md)._"
)
_WORD = re.compile(r"[a-z0-9']+")
_SPACES = re.compile(r"\s+")


@dataclass(frozen=True)
class ListingInputs:
    keyword: str
    related: list[str]
    backend: list[str] = field(default_factory=list)
    audience: str = "for Adults"  # in the subtitle after the puzzle type; empty leaves it out


@dataclass(frozen=True)
class Listing:
    title: str
    subtitle: str
    keywords: list[str]
    description: str
    chatbot_copy: bool = False  # the headline and hook came from a saved reply


def _clean(text: str) -> str:
    return _SPACES.sub(" ", text).strip()


_MINOR_WORDS = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "nor", "of", "on", "or"}
_MINOR_WORDS |= {"the", "to"}


def _title_case(phrase: str) -> str:
    """Capitalise the first letter of each word and keep the rest as typed.

    str.title() would turn "USA" into "Usa" and "o'brien" into "O'Brien'S"; the subtitle starts
    with the count, so a minor word is never first.
    """
    words = []
    for word in phrase.split():
        words.append(word if word.casefold() in _MINOR_WORDS else word[0].upper() + word[1:])
    return " ".join(words)


def _screen_phrase(phrase: str, screens: list[Screen]) -> list[str]:
    """Every word and the whole phrase go through the screens, as list words do."""
    problems = []
    for candidate in {phrase, *phrase.split()}:
        for screen in screens:
            reason = screen(to_entry(candidate))
            if reason:
                problems.append(f"{candidate!r} {reason}")
    return problems


def _stems(text: str) -> set[str]:
    """Words folded for comparison: "Puzzles" and "puzzle" are one word, a minor word is none."""
    words = (word.rstrip("s") or word for word in _WORD.findall(text.casefold()))
    return {word for word in words if word not in _MINOR_WORDS}


def _suggestions(inputs: ListingInputs, book: BookSpec) -> list[str]:
    story = _STORY_SUGGESTIONS if book.story else ()
    from_lists = [f"{puzzle.subtheme} puzzles" for puzzle in book.puzzles]
    return [*inputs.related, *story, *_GENERIC_SUGGESTIONS, *from_lists]


def build_listing(
    book: BookSpec,
    grid_size: int | None,
    inputs: ListingInputs,
    rules: ListingRules,
    screens: list[Screen],
    copy: ListingCopy | None = None,
) -> Listing:
    """Raise ValueError listing every problem; nothing is trimmed or fixed silently."""
    keyword = _clean(inputs.keyword)
    related = [_clean(term) for term in inputs.related]
    owner_keywords = [_clean(term) for term in inputs.backend]
    problems = []

    if not keyword:
        problems.append("The main keyword is empty")
    if len(related) != RELATED_TERMS or not all(related):
        problems.append(f"Give exactly {RELATED_TERMS} non-empty related terms")
    if len(owner_keywords) > rules.keyword_count or not all(owner_keywords):
        problems.append(f"Backend keywords: up to {rules.keyword_count}, none empty")
    if keyword and keyword.casefold() not in book.title.casefold():
        problems.append(f"The title {book.title!r} does not contain the keyword {keyword!r}")
    if problems:
        raise ValueError("\n".join(problems))

    for phrase in [keyword, *related, *owner_keywords]:
        problems += _screen_phrase(phrase, screens)

    count = len(book.puzzles)
    mysteries = len(book.story.mysteries) if book.story else 0
    in_mysteries = f" in {mysteries} Mysteries," if mysteries else ""
    audience = _clean(inputs.audience)
    says_audience = audience.casefold() in keyword.casefold()
    audience = "" if says_audience else f" {_title_case(audience)}"
    # Every book prints its solutions (the back-cover blurb says so), so the claim is true here.
    subtitle = (
        f"{count} {_title_case(puzzles_phrase(keyword))}{audience}{in_mysteries} Featuring "
        f"{_title_case(related[0])} and {_title_case(related[1])}, Solutions Included"
    )
    if len(book.title) + len(subtitle) > rules.title_subtitle_max_chars:
        problems.append(
            f"Title plus subtitle is {len(book.title) + len(subtitle)} characters; "
            f"KDP allows {rules.title_subtitle_max_chars}"
        )

    # Owner keywords come first; suggestions only fill the free boxes and are never padded.
    # KDP says keywords must not repeat the title, so a suggestion with a title word is dropped.
    title_words = _stems(book.title)
    keywords, seen = [], set()
    for phrase in [*owner_keywords, *_suggestions(inputs, book)]:
        phrase = _clean(phrase)
        if len(keywords) == rules.keyword_count:
            break
        if phrase.casefold() in seen:
            continue
        if phrase not in owner_keywords and _stems(phrase) & title_words:
            continue
        if phrase not in owner_keywords and _screen_phrase(phrase, screens):
            continue  # a suggestion that trips a screen is dropped, not shown to the owner
        seen.add(phrase.casefold())
        keywords.append(phrase)

    # Every number in the description comes from the built book (no invented claims).
    try:
        description = build_description(book, grid_size, keyword, copy, rules)
    except ValueError as error:
        problems.append(str(error))
    if problems:
        raise ValueError("\n".join(problems))
    return Listing(book.title, subtitle, keywords, description, copy is not None)


def render_listing_md(listing: Listing, print_setup: str = "") -> str:
    lines = [
        f"# {listing.title}",
        "",
        f"**Subtitle:** {listing.subtitle}",
        "",
        "## Keywords",
        *[f"{number}. {phrase}" for number, phrase in enumerate(listing.keywords, start=1)],
        "",
        "## Description",
        "",
        "Paste into KDP's description box in HTML mode:",
        "",
        "```html",
        listing.description,
        "```",
        "",
        _FOOTER_CHATBOT if listing.chatbot_copy else _FOOTER_TEMPLATE,
    ]
    text = "\n".join(lines) + "\n"
    return f"{text}\n{print_setup}" if print_setup else text
