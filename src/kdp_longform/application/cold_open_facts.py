"""Read the factory's cold open fact sheet (ADR 0023, factory ADR 0043). Untrusted input.

The format is the factory's: one `FIELD: value` line per field in a fixed order, silhouette lines
that start with `- `, blank lines allowed. A value may end with ` (added)`. The parser refuses
anything else and never repairs. It then checks the sheet against the pack's mystery, because the
video must not trust a file it did not check, even though the factory checked it too.
"""

import re

from kdp_longform.domain.cold_open_facts import (
    CULPRIT,
    FAKE_OUT,
    GENDERED_PRONOUNS,
    SILHOUETTE_PARTS,
    ColdOpenFacts,
    Fact,
)
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.story import Mystery, says_name

FIELDS = (
    "TYPE",
    "VICTIM",
    "LOCATION",
    "TIME",
    "WEAPON_OR_OBJECT",
    "CULPRIT",
    "POV_FIGURE",
    "FRAME_TARGET",
    "MOTIVE_MOMENT",
    "REACTION_SHOCK",
    "REACTION_CURSE",
    "REACTION_PLAN",
    "SUSPECT_SILHOUETTES",
    "SHARED_TRAITS",
    "WARNING",
    "PLANTED_CLUE",
)
OPTIONAL = ("WARNING",)
SILHOUETTES = "SUSPECT_SILHOUETTES"
MAX_LINES = 40  # the factory's check 2: 40 lines or more is refused
ADDED = " (added)"
FIELD_LINE = re.compile(r"([A-Z_]+): ?(.*)")
SILHOUETTE_LINE = re.compile(r"- ([^:]+): (.+)")


def sheet_name(case_number: int) -> str:
    """The file name beside the case pack, as the factory's `video-pack` writes it."""
    return f"case-{case_number:03}-cold-open.md"


def parse_cold_open_facts(text: str, mystery: Mystery, name: str = "cold-open.md") -> ColdOpenFacts:
    lines = text.splitlines()
    if len(lines) >= MAX_LINES:
        raise PackError(name, f"{len(lines)} lines: a sheet has fewer than {MAX_LINES}")
    values: dict[str, str] = {}
    silhouettes: list[tuple[str, tuple[str, ...]]] = []
    expected = 0  # index in FIELDS of the next field that may come
    current = ""
    for number, line in enumerate(lines, start=1):
        where = f"{name}:{number}"
        if not line.strip():
            continue
        if line.startswith("- "):
            if current != SILHOUETTES:
                raise PackError(where, f"a silhouette line belongs under {SILHOUETTES}")
            silhouettes.append(_silhouette(line, where))
            continue
        match = FIELD_LINE.fullmatch(line)
        if match is None:
            raise PackError(where, "the line is not `FIELD: value`")
        field, value = match.group(1), match.group(2).strip()
        if field not in FIELDS:
            raise PackError(where, f"unknown field {field}")
        if field in values:
            raise PackError(where, f"{field} is repeated")
        position = FIELDS.index(field)
        skipped = [name for name in FIELDS[expected:position] if name not in OPTIONAL]
        if position < expected or skipped:
            raise PackError(where, f"{field} is out of order: {', '.join(FIELDS)}")
        if field == SILHOUETTES:
            if value:
                raise PackError(where, f"{SILHOUETTES} has its suspects on the lines below")
        elif not value:
            raise PackError(where, f"{field} is empty")
        values[field] = value
        current = field
        expected = position + 1
    missing = [field for field in FIELDS if field not in values and field not in OPTIONAL]
    if missing:
        raise PackError(name, f"missing fields: {', '.join(missing)}")
    for number, line in enumerate(lines, start=1):
        said = [word for word in GENDERED_PRONOUNS if says_name(line, word)]
        if said:
            raise PackError(f"{name}:{number}", f"a gendered pronoun: {', '.join(said)}")
    facts = _facts(values, silhouettes, name)
    _check_against_pack(facts, mystery, name)
    return facts


def _silhouette(line: str, where: str) -> tuple[str, tuple[str, ...]]:
    match = SILHOUETTE_LINE.fullmatch(line)
    if match is None:
        raise PackError(where, "a silhouette line is `- <suspect>: <six parts>`")
    parts = tuple(part.strip() for part in match.group(2).split(","))
    if len(parts) != len(SILHOUETTE_PARTS) or not all(parts):
        raise PackError(where, f"a silhouette has six parts: {', '.join(SILHOUETTE_PARTS)}")
    return _without_mark(match.group(1).strip()), tuple(_without_mark(part) for part in parts)


def _fact(value: str) -> Fact:
    if value.endswith(ADDED):
        return Fact(value.removesuffix(ADDED).strip(), True)
    return Fact(value, False)


def _without_mark(value: str) -> str:
    return _fact(value).text


def _facts(values: dict[str, str], silhouettes: list, name: str) -> ColdOpenFacts:
    kind = _without_mark(values["TYPE"])
    if kind not in (CULPRIT, FAKE_OUT):
        raise PackError(f"{name}: TYPE", f"is {kind!r}, not {CULPRIT} or {FAKE_OUT}")
    shared = tuple(_without_mark(trait.strip()) for trait in values["SHARED_TRAITS"].split(","))
    if not all(shared):
        raise PackError(f"{name}: SHARED_TRAITS", "an empty trait")
    return ColdOpenFacts(
        kind=kind,
        victim=_fact(values["VICTIM"]),
        location=_fact(values["LOCATION"]),
        time=_fact(values["TIME"]),
        weapon_or_object=_fact(values["WEAPON_OR_OBJECT"]),
        culprit=_without_mark(values["CULPRIT"]),
        pov_figure=_without_mark(values["POV_FIGURE"]),
        frame_target=_without_mark(values["FRAME_TARGET"]),
        motive_moment=_fact(values["MOTIVE_MOMENT"]),
        reaction_shock=_fact(values["REACTION_SHOCK"]),
        reaction_curse=_fact(values["REACTION_CURSE"]),
        reaction_plan=_fact(values["REACTION_PLAN"]),
        silhouettes=tuple(silhouettes),
        shared_traits=shared,
        warning=_without_mark(values.get("WARNING", "")),
        planted_clue=_without_mark(values["PLANTED_CLUE"]),
    )


def _check_against_pack(facts: ColdOpenFacts, mystery: Mystery, name: str) -> None:
    solution = mystery.solution
    for field, value, wanted in (
        ("CULPRIT", facts.culprit, solution.culprit),
        ("LOCATION", facts.location.text, solution.place),
        ("WEAPON_OR_OBJECT", facts.weapon_or_object.text, solution.item),
    ):
        if value != wanted:
            raise PackError(f"{name}: {field}", f"is {value!r}, but the solution says {wanted!r}")
    for field, value in (("POV_FIGURE", facts.pov_figure), ("FRAME_TARGET", facts.frame_target)):
        if value not in mystery.suspects:
            raise PackError(f"{name}: {field}", f"{value!r} is not a suspect of the mystery")
    if facts.frame_target in (facts.culprit, facts.pov_figure):
        raise PackError(f"{name}: FRAME_TARGET", "is the culprit or the POV figure")
    if facts.kind == CULPRIT and facts.pov_figure != facts.culprit:
        raise PackError(f"{name}: POV_FIGURE", "a culprit cold open follows the culprit")
    if facts.kind == FAKE_OUT and facts.pov_figure == facts.culprit:
        raise PackError(
            f"{name}: POV_FIGURE", "a fake-out follows a suspect who is not the culprit"
        )
    named = [suspect for suspect, _parts in facts.silhouettes]
    twice = sorted({suspect for suspect in named if named.count(suspect) > 1})
    unknown = sorted(set(named) - set(mystery.suspects))
    absent = [suspect for suspect in mystery.suspects if suspect not in named]
    for problem, names in (("twice", twice), ("not a suspect", unknown), ("missing", absent)):
        if names:
            raise PackError(f"{name}: {SILHOUETTES}", f"{problem}: {', '.join(names)}")
    own = facts.silhouette(facts.pov_figure)
    strays = [trait for trait in facts.shared_traits if trait not in own]
    if strays:
        raise PackError(
            f"{name}: SHARED_TRAITS", f"not on the POV_FIGURE line: {', '.join(strays)}"
        )
