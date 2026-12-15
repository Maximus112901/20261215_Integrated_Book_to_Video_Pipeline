"""The owner's list of real names, events and case combinations that a story must not use
(ADR 0009, item 7).

The owner makes the file with an outside chatbot and writes it by hand. This module only reads it.
The app never writes it and never fetches anything to fill it. A line is `NAME | KIND | STATUS |
SOURCE URL`. A line that starts with `#` is a comment. A `combination` names its parts joined by
`+`, and it matches only when every part is in one story text.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from puzzlebook.core.paths import book_assets

FILE_NAME = "real-names.txt"
KINDS = ("person", "case", "place", "fictional", "brand", "combination")


@dataclass(frozen=True)
class RealName:
    name: str
    kind: str

    @property
    def parts(self) -> tuple[str, ...]:
        """What must all be in the text for this entry to match."""
        if self.kind == "combination":
            return tuple(part.strip() for part in self.name.split("+") if part.strip())
        return (self.name,)


def real_names_path(root: Path, slug: str) -> Path:
    return book_assets(root, slug) / FILE_NAME


def parse_real_names(text: str) -> list[RealName]:
    """Every entry of a list. A malformed line stops the read: nothing is guessed."""
    entries, errors = [], []
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        fields = [field.strip() for field in stripped.split("|")]
        name, kind = fields[0], (fields[1].casefold() if len(fields) > 1 else "")
        if not name or kind not in KINDS:
            errors.append(
                f"line {number}: expected NAME | KIND | STATUS | SOURCE, KIND one of {KINDS}"
            )
            continue
        if kind == "combination" and len(RealName(name, kind).parts) < 2:
            errors.append(f"line {number}: a combination joins at least two parts with +")
            continue
        entries.append(RealName(name, kind))
    if errors:
        raise ValueError("The real-names list is not valid: " + "; ".join(errors))
    return entries


def load_real_names(root: Path, slug: str) -> list[RealName] | None:
    """The book's list, or None when the owner has not made one."""
    path = real_names_path(root, slug)
    if not path.is_file():
        return None
    return parse_real_names(path.read_text(encoding="utf-8"))


def _texts(value: object) -> list[str]:
    """Every string a stored reply holds, however deep."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _texts(item)]
    if isinstance(value, list):
        return [text for item in value for text in _texts(item)]
    return []


def _says(text: str, phrase: str) -> bool:
    """True if the text holds the phrase as whole words, ignoring case."""
    words = " ".join(phrase.split())
    return (
        re.search(rf"(?<![A-Za-z]){re.escape(words)}(?![A-Za-z])", text, re.IGNORECASE) is not None
    )


def real_name_problems(value: dict, entries: list[RealName]) -> list[str]:
    """Why a stored reply matches the list. Empty when it matches nothing."""
    joined = "\n".join(_texts(value))
    problems = []
    for entry in entries:
        if all(_says(joined, part) for part in entry.parts):
            what = "this combination" if entry.kind == "combination" else "this real name"
            problems.append(f"the story holds {what} from the real-names list: {entry.name!r}")
    return problems
