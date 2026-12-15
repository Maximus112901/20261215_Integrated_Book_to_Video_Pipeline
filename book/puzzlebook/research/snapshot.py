"""The narrow market snapshot (ADR 0014): counts and bands read from screenshots, nothing else.

The schema has no field for a title, price, description, author, ASIN or image, and extra keys are
rejected, so the "no listing data" rule holds at import and does not depend on anyone's memory.
Every field is required: a value that could not be read must be written as null, so a missing key
is a mistake and not a silent guess. Nothing is repaired; every problem is listed.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from puzzlebook.config import ResearchRules

SNAPSHOT_SCHEMA = 1  # stored inside niche.signals, so a later layout can be told apart (ADR 0011)

BsrBand = Literal["under_10k", "10k_to_50k", "50k_to_200k", "over_200k"]
ReviewBand = Literal["under_10", "10_to_100", "100_to_1k", "over_1k"]
AgeBand = Literal["under_6m", "6_to_12m", "12_to_36m", "over_36m"]
CoverStyle = Literal["type-led", "illustrated", "ai-looking", "photo"]

_MAX_PHRASE_CHARS = 120


class _Strict(BaseModel):
    # strict: the string "true" or "12" is not a boolean or a number; extra: no unnamed field.
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class BookSignal(_Strict):
    rank_position: int = Field(ge=1, le=100)
    sponsored: bool | None  # a sponsored slot is an advert, not an organic rank
    bsr_band: BsrBand | None
    review_band: ReviewBand | None
    page_count: int | None = Field(ge=1, le=1000)
    age_band: AgeBand | None  # months since publication
    cover_style: CoverStyle | None  # a judgement of the image, not a measurement
    low_effort: bool | None
    independent_publisher: bool | None  # no imprint or house behind it; a yes or no, never a name


class Snapshot(_Strict):
    schema_version: Literal[1]
    keyword: str = Field(min_length=1, max_length=100)
    captured: date
    result_count: int | None = Field(ge=0)  # "over 60,000" is written as its lower bound, 60000
    autocomplete: list[str]  # search phrases only, never a book's title
    books: list[BookSignal]

    @field_validator("keyword")
    @classmethod
    def _keyword_is_one_clean_line(cls, value: str) -> str:
        return _clean_line(value)

    @field_validator("autocomplete")
    @classmethod
    def _phrases_are_short_clean_lines(cls, phrases: list[str]) -> list[str]:
        for phrase in phrases:
            if len(phrase) > _MAX_PHRASE_CHARS:
                raise ValueError(f"a phrase has more than {_MAX_PHRASE_CHARS} characters")
            _clean_line(phrase)
        return phrases

    @field_validator("books")
    @classmethod
    def _positions_are_distinct(cls, books: list[BookSignal]) -> list[BookSignal]:
        positions = [book.rank_position for book in books]
        if len(set(positions)) != len(positions):
            raise ValueError("two books share a rank_position")
        return books


def _clean_line(value: str) -> str:
    if not value.strip() or any(not character.isprintable() for character in value):
        raise ValueError("must be one printable line and not empty")
    return value


def keyword_key(keyword: str) -> str:
    """The case- and space-folded form Niche.keyword_key stores."""
    return " ".join(keyword.split()).casefold()


def check_snapshot(
    raw: str, rules: ResearchRules, today: date
) -> tuple[Snapshot | None, list[str]]:
    """Parse strictly and list every problem. A problem never repeats the rejected value, because
    that value could be the very listing text the schema exists to keep out."""
    if len(raw) > rules.max_snapshot_chars:
        return None, [f"{len(raw)} characters; the limit is {rules.max_snapshot_chars}"]
    try:
        snapshot = Snapshot.model_validate_json(raw, strict=True)
    except ValidationError as error:
        return None, [
            f"{'.'.join(str(part) for part in item['loc']) or 'file'}: {item['msg']}"
            for item in error.errors(include_input=False, include_url=False)
        ]
    problems = []
    if len(snapshot.books) > rules.max_books:
        problems.append(f"{len(snapshot.books)} books; the limit is {rules.max_books}")
    if len(snapshot.autocomplete) > rules.max_autocomplete:
        problems.append(
            f"{len(snapshot.autocomplete)} phrases; the limit is {rules.max_autocomplete}"
        )
    if snapshot.captured > today:
        problems.append(f"captured {snapshot.captured} is in the future")
    return (None, problems) if problems else (snapshot, [])
