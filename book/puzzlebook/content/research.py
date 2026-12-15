"""Research brief checks that need no database and no model reply (ADR 0013, 0016).

The brief is what Claude Code searched and the vocabulary it took. Parsing and saving it belong to
content/llm.py, the one door for model-written content; the rules about queries, URLs and dates
live here because they are plain text matching. Nothing is repaired: every problem is listed.
"""

import re
from datetime import date
from urllib.parse import urlsplit

from puzzlebook.config import ContentRules

_WORD = re.compile(r"[A-Za-z]{3,}")
_MIN_AUTHOR_WORD = 4  # shorter pieces of a name ("Al", "Lee") would flag ordinary niche words


def _words(text: str) -> set[str]:
    return {word.casefold() for word in _WORD.findall(text)}


def query_problems(query: str, theme: str, author: str, rules: ContentRules) -> list[str]:
    """A query may hold the niche and plain search words only. This is text matching: it lowers the
    chance of an owner detail leaving the PC, it does not prove a query is clean (ADR 0013)."""
    text = query.strip()
    if not text:
        return ["is empty"]
    if len(text.splitlines()) != 1:
        return ["must be one line"]
    if len(text) > rules.research_max_query_chars:
        return [f"is {len(text)} characters; the limit is {rules.research_max_query_chars}"]
    folded = text.casefold()
    problems = []
    if "@" in text or "://" in text or "www." in folded:
        problems.append("holds an address or URL; a query is the niche and plain search words only")
    theme_words = _words(theme)
    author_name = " ".join(author.split()).casefold()
    author_words = {word for word in _words(author) if len(word) >= _MIN_AUTHOR_WORD}
    if (author_name and author_name in folded) or ((author_words - theme_words) & _words(text)):
        problems.append("holds the book's author name")
    for term in rules.research_forbidden_terms:
        if term.strip() and term.strip().casefold() in folded:
            problems.append("holds a term from research_forbidden_terms in config.toml")
            break
    if theme_words and not theme_words & _words(text):
        problems.append("shares no word with the book's theme, so it is not about the niche")
    return problems


def normalize_url(url: str) -> str:
    """Case, fragment and a trailing slash do not make a different source."""
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/")
    query = f"?{parts.query}" if parts.query else ""
    return f"{parts.scheme.lower()}://{(parts.hostname or '').lower()}{path}{query}"


def source_problems(sources: list[str], rules: ContentRules) -> list[str]:
    problems: list[str] = []
    distinct: set[str] = set()
    for url in sources:
        text = url.strip()
        try:
            parts = urlsplit(text)
            valid = (
                parts.scheme.lower() in {"http", "https"}
                and bool(parts.hostname)
                and parts.username is None
                and parts.password is None
                and not any(character.isspace() for character in text)
            )
        except ValueError:
            valid = False
        if not valid:
            problems.append(f"{url!r} is not an http or https URL without a user or password")
            continue
        distinct.add(normalize_url(text))
    if len(distinct) < rules.research_min_sources:
        problems.append(
            f"{len(distinct)} different source URLs; at least {rules.research_min_sources} needed"
        )
    return problems


def date_problems(value: str, today: date, field: str = "accessed_on") -> list[str]:
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return [f"{field} {value!r} is not an ISO date (YYYY-MM-DD)"]
    if parsed > today:
        return [f"{field} {value} is in the future"]
    return []
