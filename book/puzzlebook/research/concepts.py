"""Book concepts from claude.ai: the reply shape, the stored files and their status.

One concept is one JSON file, `research/concepts/<id>.json`. `content/llm.py` is the door that
parses a reply; this module holds the shape and the files. Only an approved concept starts a book,
and a concept starts one book. Every finding says how much it is worth: observed (read on a page),
interpretation or hypothesis.
"""

import json
import re
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

CONCEPT_SCHEMA = 1
PROPOSED, APPROVED, IN_PRODUCTION = "proposed", "approved", "in production"
PUBLISHED, DROPPED = "published", "dropped"
STATUSES = (PROPOSED, APPROVED, IN_PRODUCTION, PUBLISHED, DROPPED)
# `in production` is set only by `new-book`, never by hand.
_NEXT = {
    PROPOSED: (APPROVED, DROPPED),
    APPROVED: (DROPPED,),
    IN_PRODUCTION: (PUBLISHED, DROPPED),
    PUBLISHED: (),
    DROPPED: (),
}
_ID = r"^[a-z0-9][a-z0-9-]{0,63}$"

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Prose = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
IsoDate = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Finding(_Strict):
    statement: Prose
    label: Literal["observed", "interpretation", "hypothesis"]
    url: Annotated[str, StringConstraints(pattern=r"^https?://\S+$", max_length=500)] | None
    accessed: IsoDate | None


class Concept(_Strict):
    schema_version: Literal[1]
    id: Annotated[str, StringConstraints(pattern=_ID)]
    title: Line
    niche: Line
    findings: list[Finding] = Field(min_length=1, max_length=40)
    audience: Prose
    selling_point: Prose
    mystery_direction: Prose
    patterns: list[Line] = Field(max_length=20)
    puzzle_formats: list[Line] = Field(min_length=1, max_length=10)
    visual_direction: Prose
    book_format: Line
    video_format: Line
    differentiation: Prose
    feasibility: Prose
    risks: list[Line] = Field(max_length=20)
    open_questions: list[Line] = Field(max_length=20)


class ConceptFile(_Strict):
    status: Literal["proposed", "approved", "in production", "published", "dropped"]
    book_slug: str | None
    writer: str
    template_id: str
    template_hash: str
    prompt_hash: str
    reply_hash: str
    concept: Concept


def _title_key(title: str) -> str:
    return " ".join(title.split()).casefold()


def _text(record: ConceptFile) -> str:
    return json.dumps(record.model_dump(), indent=1, ensure_ascii=False) + "\n"


def _path(folder: Path, concept_id: str) -> Path:
    if not re.fullmatch(_ID, concept_id):  # it becomes a file name
        raise ValueError(f"{concept_id!r} is not a concept id")
    return folder / f"{concept_id}.json"


def stored_concepts(folder: Path) -> list[ConceptFile]:
    """Every stored concept, re-checked so a file edited by hand cannot slip a value past."""
    found = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            record = ConceptFile.model_validate_json(path.read_text(encoding="utf-8"))
        except (ValidationError, UnicodeDecodeError) as error:
            raise ValueError(f"{path.name} is not a concept file: {error}") from error
        if path.stem != record.concept.id:
            raise ValueError(f"{path.name} holds the concept {record.concept.id!r}")
        found.append(record)
    return found


def duplicate_problems(folder: Path, concept: Concept) -> list[str]:
    problems = []
    for other in stored_concepts(folder):
        if other.concept.id == concept.id:
            problems.append(f"a concept with the id {concept.id!r} is already stored")
        elif _title_key(other.concept.title) == _title_key(concept.title):
            problems.append(
                f"the concept {other.concept.id!r} already has the title {concept.title!r}"
            )
    return problems


def write_concept(folder: Path, record: ConceptFile) -> Path:
    """A new concept. Never overwrites."""
    path = _path(folder, record.concept.id)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(_text(record))
    except FileExistsError:
        raise ValueError(f"{path.name} already exists") from None
    return path


def find_concept(folder: Path, concept_id: str) -> ConceptFile:
    for record in stored_concepts(folder):
        if record.concept.id == concept_id:
            return record
    raise ValueError(f"No concept {concept_id!r} in {folder}")


def _replace(folder: Path, record: ConceptFile, **changes) -> ConceptFile:
    updated = record.model_copy(update=changes)
    _path(folder, record.concept.id).write_text(_text(updated), encoding="utf-8", newline="\n")
    return updated


def set_status(folder: Path, concept_id: str, status: str) -> ConceptFile:
    record = find_concept(folder, concept_id)
    allowed = _NEXT[record.status]
    if status not in allowed:
        choices = " or ".join(allowed) or "nothing"
        raise ValueError(f"A concept that is {record.status} can become {choices}, not {status}")
    return _replace(folder, record, status=status)


def approved_concept(folder: Path, concept_id: str | None) -> ConceptFile:
    """The concept a new book starts from. Raises when it may not start one."""
    if not concept_id:
        raise ValueError("Only an approved concept starts a book: name it (see research concept)")
    record = find_concept(folder, concept_id)
    if record.status != APPROVED:
        raise ValueError(
            f"Concept {concept_id!r} is {record.status}; only an approved one starts a book"
        )
    return record


def start_production(folder: Path, record: ConceptFile, book_slug: str) -> None:
    _replace(folder, record, status=IN_PRODUCTION, book_slug=book_slug)
