"""The owner's notes for the video of one case: designs/<slug>/case_notes/case-<n>.toml (ADR 0038).

`case-notes` prefills a file with what the saved case holds and never overwrites it. The owner types
the rest and marks the case `video`, `book_only` or `made` (its video exists, ADR 0044). Only
`video-pack` reads the notes: they enter no prompt and no book. The file is untrusted input, so
it is checked and never repaired.
"""

import json
import tomllib
import unicodedata
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, ValidationError

from puzzlebook.design.design_folder import CASE_NOTES_FOLDER

VIDEO = "video"
BOOK_ONLY = "book_only"
MADE = "made"  # the video exists, so its pack stays as it is (ADR 0044)
MIN_ROOMS, MAX_ROOMS = 3, 5
MAX_CHARS = 300


def _one_line(value: str) -> str:
    # Control characters and line or paragraph separators only: a saved name may hold a
    # non-breaking space, which `str.isprintable` refuses.
    if any(unicodedata.category(character) in ("Cc", "Zl", "Zp") for character in value):
        raise ValueError("must be one line of text with no control characters")
    return value.strip()


Text = Annotated[str, Field(max_length=MAX_CHARS), AfterValidator(_one_line)]


class SuspectNotes(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    name: Text
    age: Text = ""
    clothing: Text = ""
    feature: Text = ""
    # The suspect's figure from the kit (ADR 0040). All blank means no figure.
    body: Text = ""
    head: Text = ""
    colour: Text = ""


class CaseNotes(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    use: Literal["", "video", "book_only", "made"] = ""
    setting: Text = ""
    rooms: list[Text] = []
    mood: Text = ""
    era: Text = ""
    motif: Text = ""
    # The kit the figures come from: blank or "kit" for modern dress, "kit-1893" for period dress.
    kit: Literal["", "kit", "kit-1893"] = ""
    suspect: list[SuspectNotes]

    def filled(self) -> dict:
        """The notes as a pack holds them: the mark and every blank field left out."""
        notes = self.model_dump(exclude={"use", "kit", "suspect"})
        notes["rooms"] = [room for room in self.rooms if room]
        notes["suspects"] = [
            {key: value for key, value in suspect.model_dump().items() if value}
            for suspect in self.suspect
        ]
        return {key: value for key, value in notes.items() if value}

    def figures(self) -> list[SuspectNotes]:
        """The suspects with a kit figure: every one, or none. A partial choice is refused, so a
        video never shows some suspects and leaves out others, which could single one out."""
        chosen = [one for one in self.suspect if one.body or one.head or one.colour]
        if not chosen:
            return []
        short = [one.name for one in self.suspect if not (one.body and one.head)]
        if short:
            raise ValueError(
                f"give body and head for every suspect, or for none; missing: {', '.join(short)}"
            )
        return list(self.suspect)

    def blanks(self) -> list[str]:
        """The fields the owner has not filled, for the command to name."""
        blank = [
            key for key in ("setting", "rooms", "mood", "era", "motif") if not getattr(self, key)
        ]
        blank += [
            f"{key} of {len(missing)} suspect(s)"
            for key in ("age", "clothing", "feature")
            if (missing := [suspect for suspect in self.suspect if not getattr(suspect, key)])
        ]
        return blank


def notes_path(root: Path, slug: str, number: int) -> Path:
    return root / "designs" / slug / CASE_NOTES_FOLDER / f"case-{number}.toml"


def load_notes(path: Path, suspects: list[str]) -> tuple[CaseNotes, bytes]:
    """The checked notes and the file's bytes. `suspects` are the saved case's names."""
    if not path.is_file():
        raise ValueError(f"No case notes at {path}; run case-notes first")
    raw = path.read_bytes()
    try:
        notes = CaseNotes.model_validate(tomllib.loads(raw.decode("utf-8-sig")))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise ValueError(f"{path} is not valid: {error}") from error
    rooms = [room for room in notes.rooms if room]
    if rooms and not MIN_ROOMS <= len(rooms) <= MAX_ROOMS:
        raise ValueError(f"{path}: give {MIN_ROOMS} to {MAX_ROOMS} rooms, or none")
    named = sorted(suspect.name for suspect in notes.suspect)
    if named != sorted(suspect.strip() for suspect in suspects):
        raise ValueError(f"{path}: the suspects must be exactly {', '.join(suspects)}")
    try:
        notes.figures()
    except ValueError as error:
        raise ValueError(f"{path}: {error}") from error
    return notes, raw


def _toml(value: str) -> str:
    # A JSON string is a TOML basic string, except that TOML also forbids a raw DEL.
    return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007F")


def render_notes(number: int, value: dict) -> str:
    """A new notes file, prefilled from a saved case's value."""
    places = value.get("places", [])
    rooms = places[:MAX_ROOMS] if len(places) >= MIN_ROOMS else []
    lines = [
        f"# Notes for the video of case {number}. You edit this file; `case-notes` never",
        "# overwrites it. Only `video-pack` reads it: it enters no prompt and no book.",
        "",
        f'use = ""  # "{VIDEO}", "{BOOK_ONLY}" or "{MADE}" (the video exists)',
        f"setting = {_toml(value.get('port', ''))}",
        f"rooms = [{', '.join(_toml(room) for room in rooms)}]  # {MIN_ROOMS} to {MAX_ROOMS}",
        'mood = ""',
        'era = ""',
        'motif = ""  # anything that returns from scene to scene',
        'kit = ""  # the suspects\' dress: blank for modern, "kit-1893" for 1893',
    ]
    for name in value.get("suspects", []):
        lines += ["", "[[suspect]]", f"name = {_toml(name)}"]
        lines += ['age = ""', 'clothing = ""', 'feature = ""  # one distinctive feature']
        lines += [
            "# The kit figure, for all suspects or none. Take body and head from one group:",
            'body = ""',
            'head = ""',
        ]
        lines += ['colour = ""  # blank for the colours as drawn']
    return "\n".join(lines) + "\n"


def write_notes(root: Path, slug: str, cases: list[tuple[int, dict]]) -> list[Path]:
    """Writes the missing files and returns them. An existing file is never touched."""
    written = []
    for number, value in cases:
        path = notes_path(root, slug, number)
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(render_notes(number, value).encode("utf-8"))
        written.append(path)
    return written
