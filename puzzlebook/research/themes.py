"""Chart themes read from screenshots in claude.ai (ADR 0039): the reply shape and its files.

A theme is a topic of a few words with its chart position. The schema has no field for a title,
price, author or ASIN, and extra keys are rejected. content/llm.py is the door that parses a reply;
this module only holds the shape and reads and writes the stored files.
"""

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

THEMES_SCHEMA = 1


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


# Neither text can hold a bar, a plus or a line break, which would break the ledger's table.
ThemeName = Annotated[str, StringConstraints(pattern=r"^ *[A-Za-z][A-Za-z '\-]*$")]
# A chart heading such as "Mystery, Thriller & Suspense"; short, so it cannot carry listing text.
Category = Annotated[str, StringConstraints(max_length=40, pattern=r"^ *[A-Za-z][A-Za-z &',\-]*$")]
# One written form only: dates are compared as text.
IsoDate = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class ThemeEntry(_Strict):
    theme: ThemeName
    chart: Literal["best_sellers", "new_releases"]
    category: Category
    position: int = Field(ge=1, le=100)


class ThemesReply(_Strict):
    schema_version: Literal[1]
    captured: IsoDate  # when the screenshots were taken
    themes: list[ThemeEntry]


class ThemeFile(_Strict):
    """One stored reply. The raw reply is left out on purpose: prose around the JSON could hold
    the book titles that this schema exists to keep out."""

    schema_version: Literal[1]
    captured: IsoDate
    writer: str
    template_id: str
    template_hash: str
    prompt_hash: str
    reply_hash: str
    themes: list[ThemeEntry]


def write_theme_file(folder: Path, record: ThemeFile) -> Path:
    """Never overwrites: the same reply imported twice is an error, not a second copy."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{record.captured}-{record.reply_hash[:8]}.json"
    text = json.dumps(record.model_dump(), indent=1, ensure_ascii=False) + "\n"
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
    except FileExistsError:
        raise ValueError(f"This reply is already stored as {path.name}") from None
    return path


def stored_theme_files(folder: Path) -> list[ThemeFile]:
    """Every stored reply, re-checked so a file edited by hand cannot slip a field past."""
    records = []
    for path in sorted(folder.glob("*.json")):
        try:
            records.append(ThemeFile.model_validate_json(path.read_text(encoding="utf-8")))
        except ValidationError as error:
            fields = sorted({".".join(map(str, item["loc"])) for item in error.errors()})
            raise ValueError(
                f"the theme file {path.name} no longer passes the schema: {', '.join(fields)}"
            ) from None
    return records
