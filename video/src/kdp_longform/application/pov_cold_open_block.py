"""Read the spec's `pov_cold_open` block (ADR 0023). Untrusted input: unknown keys are refused.

The block holds only new text: the hidden figure's thoughts and the detective's first line. The
words never name a suspect, never give the figure a gender and never show or say harm (the
ADR 0022 word checks, kept under ADR 0023).
"""

import re
from dataclasses import dataclass

from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.episode_spec import ID_PATTERN, read_line
from kdp_longform.application.strict_json import ObjectReader, loads_strict
from kdp_longform.domain.book import Book
from kdp_longform.domain.case_episode import PovColdOpenChoice
from kdp_longform.domain.cold_open import VIOLENCE_WORDS, banned_words
from kdp_longform.domain.cold_open_facts import GENDERED_PRONOUNS
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.story import Mystery

BLOCK = "pov_cold_open"
MIN_LINES, MAX_LINES = 5, 7  # the brief: 5 to 7 lines in total
MIN_WORDS, MAX_WORDS = 2, 8  # the brief: 2 to 8 words a line
FIRST_BEAT, LAST_BEAT = 1, 7  # beat 0 is the location card, from the fact sheet
MAX_LINE_CHARS = 60
WORD = re.compile(r"[A-Za-z0-9]")


def word_count(text: str) -> int:
    """Words with a letter or a digit. A bare "..." is no word."""
    return sum(1 for token in text.split() if WORD.search(token))


def read_pov_cold_open(reader: ObjectReader, mystery: Mystery) -> PovColdOpenChoice | None:
    block = reader.optional_reader(BLOCK)
    if block is None:
        return None
    if reader.has("cold_open"):
        raise PackError(
            block.path,
            "the ADR 0022 silhouette cold open is removed (ADR 0023 Run B); "
            "write a pov_cold_open block and a case fact sheet instead",
        )
    items = block.objects("lines")
    if not MIN_LINES <= len(items) <= MAX_LINES:
        raise PackError(f"{block.path}.lines", f"has {len(items)} lines, not 5 to 7")
    lines = []
    for item in items:
        beat = item.integer("beat", minimum=FIRST_BEAT, maximum=LAST_BEAT)
        text = read_line(item, "text", limit=MAX_LINE_CHARS)
        item.finish()
        if lines and beat <= lines[-1][0]:
            raise PackError(f"{item.path}.beat", "one line at most per beat, in beat order")
        count = word_count(text)
        if not MIN_WORDS <= count <= MAX_WORDS:
            raise PackError(f"{item.path}.text", f"has {count} words, not 2 to 8: {text!r}")
        lines.append((beat, text))
    detective = read_line(block, "detective_line")
    block.finish()
    choice = PovColdOpenChoice(tuple(lines), detective)
    texts = choice.texts()
    for problem, found in (
        ("never shows or says harm", banned_words(texts, VIOLENCE_WORDS)),
        ("names a suspect", banned_words(texts, (), mystery.suspects)),
        ("never gives the figure a gender", banned_words(texts, GENDERED_PRONOUNS)),
    ):
        if found:
            raise PackError(block.path, f"the cold open {problem}: {', '.join(found)}")
    return choice


@dataclass(frozen=True)
class ColdOpenOnly:
    episode_id: str
    mystery: Mystery
    choice: PovColdOpenChoice


def read_cold_open_only(spec_text: str, book: Book) -> ColdOpenOnly:
    """The spec's header and its cold open block, for `cold-open`, which renders the cold open
    alone (Run A). A draft spec still has `TODO:` lines elsewhere, which the full parser
    refuses. The block itself is checked as strictly as in the full parse."""
    reader = ObjectReader(loads_strict(spec_text), "$")
    slug = reader.text("book_slug")
    if slug != book.slug:
        raise PackError("$.book_slug", f"the spec is for {slug!r}, the book is {book.slug!r}")
    episode_id = reader.text("episode_id", pattern=ID_PATTERN)
    mystery, _puzzles = find_mystery(book, reader.integer("mystery", minimum=1))
    choice = read_pov_cold_open(reader, mystery)
    if choice is None:
        raise PackError("$", f"{episode_id} has no {BLOCK} block")
    return ColdOpenOnly(episode_id, mystery, choice)
