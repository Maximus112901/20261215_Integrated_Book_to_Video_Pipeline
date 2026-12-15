"""The reply that holds the listing's headline and hook, and the checks it must pass.

The reply is untrusted (CLAUDE.md): the description is shown to shoppers, so a reply may carry no
number the book does not have, no markup and nothing KDP's description page says it cannot accept.
"""

import re
import unicodedata

from pydantic import BaseModel, ConfigDict, StrictStr

from puzzlebook.content.cases import _prose_problems
from puzzlebook.content.wordlists import Screen

MAX_HEADLINE_CHARS = 90
MAX_HOOK_CHARS = 240

_WORD = re.compile(r"[A-Za-z]+(?:-[A-Za-z]+)?")
_UNITS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
NUMBER_WORDS = {word: number for number, word in enumerate(_UNITS)}
NUMBER_WORDS.update({word: 20 + 10 * number for number, word in enumerate(_TENS)})
NUMBER_WORDS["hundred"] = 100
# KDP does not accept web addresses, prices or contact details in a description.
_FORBIDDEN_TEXT = ("http", "www.", ".com", "@", "$")


class ListingCopyReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    headline: StrictStr
    hook: StrictStr


def _number_value(word: str) -> int | None:
    parts = word.casefold().split("-")
    if len(parts) == 1:
        return NUMBER_WORDS.get(parts[0])
    tens, units = (NUMBER_WORDS.get(part) for part in parts)
    # Only "sixty-five" style compounds: a tens word, then a one-digit word.
    if tens is not None and units is not None and tens >= 20 and 0 < units < 10:
        return tens + units
    return None


def _field_problems(
    text: str, limit: int, allowed_counts: set[int], banned_words: list[str], screens: list[Screen]
) -> list[str]:
    problems = _prose_problems(text, limit, screens)
    if problems:
        return problems
    if any(char in "<>" for char in text):
        problems.append("holds a < or > character")
    if any(char.isdigit() for char in text):
        problems.append("holds a digit; spell a count of this book as a word")
    if any(
        ord(char) > 0xFFFF or unicodedata.category(char) in {"So", "Sk", "Cf", "Co", "Cs"}
        for char in text
    ):
        problems.append("holds an emoji or a symbol character")
    lowered = text.casefold()
    problems += [
        f"holds {found!r}, which KDP does not accept"
        for found in _FORBIDDEN_TEXT
        if found in lowered
    ]
    for word in dict.fromkeys(_WORD.findall(text)):
        value = _number_value(word)
        if value is not None and value != 1 and value not in allowed_counts:
            problems.append(f"uses the number {word!r}, which is not a count of this book")
        if word.casefold() in banned_words:
            problems.append(f"holds {word!r}, which a KDP description may not use")
    return problems


def listing_copy_problems(
    reply: ListingCopyReply,
    allowed_counts: set[int],
    banned_words: list[str],
    screens: list[Screen],
) -> list[str]:
    """`allowed_counts` holds the counts of the built book. "one" is always fine, as in "one final
    puzzle". Number words are checked by value, so "sixty" passes only for a 60-puzzle book."""
    fields = (
        ("headline", reply.headline.strip(), MAX_HEADLINE_CHARS),
        ("hook", reply.hook.strip(), MAX_HOOK_CHARS),
    )
    return [
        f"{name} {problem}"
        for name, text, limit in fields
        for problem in _field_problems(text, limit, allowed_counts, banned_words, screens)
    ]
