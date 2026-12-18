"""The cold open fact sheet of one video case: designs/<slug>/cold_open/case-<n>.md (ADR 0043).

The video project builds a wordless cold open from it, so the sheet holds case facts only, in a
fixed `FIELD: value` format that the video project parses. Claude drafts a sheet and the owner
approves it, as with the case notes. `cold-open` prefills the facts the saved case holds and never
overwrites a sheet. `video-pack` copies a sheet that passes every check, byte for byte.

A sheet is untrusted input: it is checked against the saved case and never repaired. The checks
are mechanical. Whether an `(added)` fact changes a clue is left to the owner's review.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from puzzlebook.design.design_folder import COLD_OPEN_FOLDER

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
    "PLANTED_CLUE",
)
SILHOUETTES = "SUSPECT_SILHOUETTES"
WARNING = "WARNING"
CULPRIT, FAKE_OUT = "culprit", "fake_out"
ADDED = "(added)"
MAX_LINES = 39  # "under 40 lines" (owner, 2026-12-10)
MIN_SHARED = 3
# height, build, hair outline, hat, clothing shape, carried prop
TRAIT_COUNT = 6
# Lines that must not point at the POV figure (owner, 2026-12-10).
HIDDEN_LINES = ("MOTIVE_MOMENT", "REACTION_SHOCK", "REACTION_CURSE", "REACTION_PLAN")
_PRONOUNS = re.compile(r"\b(?:he|him|his|himself|she|her|hers|herself)\b", re.IGNORECASE)
# The video project makes the pictures, camera, sound and words, so the sheet names none of them.
# "pan" and "shot" are left out: a galley pan or a shot glass can be a case fact.
_PRODUCTION = re.compile(
    r"\b(?:camera|close-up|closeup|zoom|music|soundtrack|narration|narrator|voice-over|voiceover)\b",
    re.IGNORECASE,
)
_FIELD_LINE = re.compile(r"([A-Z][A-Z_]*):(?: (.*))?")
_ARTICLE = re.compile(r"^(?:the|a|an) ", re.IGNORECASE)


def _clue_facts(clues: list[dict]) -> list[dict]:
    """Every fact the clues state, the second fact of a richer clue (ADR 0009) included."""
    return [fact for clue in clues for fact in (clue, *([clue["also"]] if "also" in clue else []))]


def is_fake_out(number: int) -> bool:
    """Cases 2, 5, 8 and so on: about 1 in 3, never case 1, never two in a row (owner,
    2026-12-10). It counts every printed case, so changing a `video` mark changes no pick."""
    return number % 3 == 2


def sheet_path(root: Path, slug: str, number: int) -> Path:
    return root / "designs" / slug / COLD_OPEN_FOLDER / f"case-{number}.md"


def pack_name(number: int) -> str:
    return f"case-{number:03}-cold-open.md"


def _plain(value: str) -> str:
    """The value without its `(added)` mark, for comparing with the case."""
    return value.removesuffix(ADDED).strip()


def _mentions(text: str, phrase: str) -> bool:
    return bool(phrase) and re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE) is not None


@dataclass
class Sheet:
    values: dict[str, str] = field(default_factory=dict)
    silhouettes: list[tuple[str, list[str]]] = field(default_factory=list)
    has_warning: bool = False


def parse_sheet(text: str) -> tuple[Sheet, list[str]]:
    """The fields of a sheet, and every way its form is wrong."""
    sheet, problems, order = Sheet(), [], []
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        problems.append(f"the file has {len(lines)} lines; keep it under {MAX_LINES + 1}")
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if any(unicodedata.category(character) == "Cc" for character in line):
            problems.append(f"line {number} holds a control character")
            continue
        if line.startswith("- "):
            if not order or order[-1] != SILHOUETTES:
                problems.append(f"line {number}: a suspect line must follow {SILHOUETTES}")
                continue
            name, colon, traits = line[2:].partition(":")
            parts = [part.strip() for part in traits.split(",")] if colon else []
            sheet.silhouettes.append((name.strip(), parts))
            continue
        match = _FIELD_LINE.fullmatch(line.rstrip())
        if not match:
            problems.append(f"line {number} is not `FIELD: value`: {line[:60]!r}")
            continue
        name, value = match.group(1), (match.group(2) or "").strip()
        if name == WARNING:
            if not value:
                problems.append(f"line {number}: the {WARNING} line is empty")
            sheet.has_warning = True
            continue
        if name not in FIELDS:
            problems.append(f"line {number}: unknown field {name}")
            continue
        if name in sheet.values:
            problems.append(f"{name} is given twice")
            continue
        sheet.values[name] = value
        order.append(name)
    missing = [name for name in FIELDS if name not in sheet.values]
    if missing:
        problems.append(f"missing: {', '.join(missing)}")
    elif tuple(order) != FIELDS:
        problems.append(f"the fields are out of order; use {', '.join(FIELDS)}")
    empty = [name for name, value in sheet.values.items() if name != SILHOUETTES and not value]
    if empty:
        problems.append(f"empty: {', '.join(empty)}")
    if sheet.values.get(SILHOUETTES):
        problems.append(f"{SILHOUETTES} takes its suspects on the lines below it")
    return sheet, problems


def _solution_problems(sheet: Sheet, value: dict, number: int) -> list[str]:
    """Where the sheet disagrees with the saved case and its solution."""
    values = {name: _plain(text) for name, text in sheet.values.items()}
    solution, suspects = value["solution"], value["suspects"]
    problems = []
    kind = FAKE_OUT if is_fake_out(number) else CULPRIT
    if values.get("TYPE") != kind:
        problems.append(f"TYPE must be {kind} for case {number}")
    for name, key in (("CULPRIT", "culprit"), ("LOCATION", "place"), ("WEAPON_OR_OBJECT", "item")):
        if name in values and values[name] != solution[key]:
            problems.append(f"{name} must be the solution's {key}, {solution[key]}")
    pov, target = values.get("POV_FIGURE", ""), values.get("FRAME_TARGET", "")
    if kind == CULPRIT and pov and pov != solution["culprit"]:
        problems.append("in a culprit case POV_FIGURE is the culprit")
    if kind == FAKE_OUT and pov == solution["culprit"]:
        problems.append("in a fake_out case POV_FIGURE is an innocent suspect, not the culprit")
    for name, who in (("POV_FIGURE", pov), ("FRAME_TARGET", target)):
        if who and who not in suspects:
            problems.append(f"{name} {who!r} is not a suspect of this case")
    if target and target in (solution["culprit"], pov):
        problems.append("FRAME_TARGET must be an innocent suspect other than POV_FIGURE")
    place = solution["place"]
    for who in {pov, target} - {""}:
        for fact in _clue_facts(value.get("clues", [])):
            kind_of, names = fact["fact"], fact["names"]
            if kind_of == "not_at" and names == [who, place]:
                problems.append(f"a clue says the {who} was not in the {place}")
            if kind_of == "at" and names[0] == who and names[1] != place:
                problems.append(f"a clue puts the {who} in the {names[1]}, not the {place}")
    victim = sheet.values.get("VICTIM", "")
    # The book already printed this prologue, so the video must tell the same facts (ADR 0010).
    printed = value.get("prologue") or {}
    for name, key in (("VICTIM", "victim"), ("TIME", "time")):
        if printed.get(key) and sheet.values.get(name) and sheet.values[name] != printed[key]:
            problems.append(f"{name} must match the printed prologue, {printed[key]}")
    # The printed prologue's victim counts as told: the sheet must repeat it word for word.
    told = " ".join(value.get(key) or "" for key in ("opening", "reveal"))
    told = f"{told} {printed.get('victim') or ''}"
    if victim and not victim.endswith(ADDED) and not _mentions(told, _ARTICLE.sub("", victim)):
        problems.append("VICTIM is not in the case's opening or reveal; mark it (added)")
    if kind == FAKE_OUT and _mentions(sheet.values.get("REACTION_PLAN", ""), solution["item"]):
        problems.append("a fake_out REACTION_PLAN must not hide the weapon found by the body")
    return problems


def _silhouette_problems(sheet: Sheet, value: dict) -> list[str]:
    """The suspect lines, the shared traits and the lines that must not single out the POV."""
    problems = []
    names = [name for name, _ in sheet.silhouettes]
    suspects = value["suspects"]
    if sorted(names) != sorted(suspects):
        problems.append(f"{SILHOUETTES} must name each suspect once: {', '.join(suspects)}")
    for name, parts in sheet.silhouettes:
        if len(parts) != TRAIT_COUNT or not all(parts):
            problems.append(
                f"{name}: give {TRAIT_COUNT} traits separated by commas: height, build, "
                "hair outline, hat, clothing shape, carried prop"
            )
    traits = dict(sheet.silhouettes)
    pov = _plain(sheet.values.get("POV_FIGURE", ""))
    own = traits.get(pov)
    if own is None or len(own) != TRAIT_COUNT:
        return problems
    others = [parts for name, parts in sheet.silhouettes if name != pov]

    def shared(index: int) -> bool:
        return any(len(parts) == TRAIT_COUNT and parts[index] == own[index] for parts in others)

    listed = [part.strip() for part in sheet.values.get("SHARED_TRAITS", "").split(",")]
    listed = [part for part in listed if part]
    for trait in listed:
        if not any(own[i] == trait and shared(i) for i in range(TRAIT_COUNT)):
            problems.append(
                f"SHARED_TRAITS {trait!r} is not a POV_FIGURE trait another suspect has"
            )
    if len(set(listed)) < MIN_SHARED and not sheet.has_warning:
        problems.append(f"list at least {MIN_SHARED} SHARED_TRAITS, or explain in a WARNING line")
    only_theirs = [own[i] for i in range(TRAIT_COUNT) if not shared(i)]
    frame_target = _plain(sheet.values.get("FRAME_TARGET", ""))
    for name in HIDDEN_LINES:
        line = sheet.values.get(name, "")
        named = [who for who in suspects if who != frame_target and _mentions(line, who)]
        if named:
            problems.append(f"{name} names {', '.join(named)}; call the POV figure 'they'")
        hints = [trait for trait in only_theirs if _mentions(line, trait)]
        if hints:
            problems.append(f"{name} names a trait only POV_FIGURE has: {', '.join(hints)}")
    return problems


def sheet_problems(text: str, value: dict, number: int) -> list[str]:
    """Every reason the sheet of case `number` fails, given the saved case's value."""
    sheet, problems = parse_sheet(text)
    problems += _solution_problems(sheet, value, number)
    problems += _silhouette_problems(sheet, value)
    # A case's own names are facts, not production words: a room may be the "Music Room".
    unnamed = text
    for name in (*value.get("places", []), *value.get("items", [])):
        unnamed = re.sub(rf"\b{re.escape(name)}\b", "", unnamed, flags=re.IGNORECASE)
    checks = ((_PRONOUNS, text, "a gendered pronoun"), (_PRODUCTION, unnamed, "a production word"))
    for found, searched, what in checks:
        words = sorted({match.group(0).lower() for match in found.finditer(searched)})
        if words:
            problems.append(f"the sheet holds {what}: {', '.join(words)}")
    return problems


def load_sheet(path: Path, value: dict, number: int) -> bytes:
    """The bytes of a sheet that passes every check. Raises ValueError naming each problem."""
    if not path.is_file():
        raise ValueError(f"No cold open sheet at {path}; run cold-open first")
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"{path} starts with a byte order mark; save it as UTF-8 without one")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"{path} is not UTF-8: {error}") from error
    problems = sheet_problems(text, value, number)
    if problems:
        raise ValueError(f"{path}: " + "; ".join(problems))
    return raw


def render_sheet(number: int, value: dict) -> str:
    """A new sheet with the facts the saved case holds; the rest is left blank to fill."""
    solution = value["solution"]
    fake_out = is_fake_out(number)
    known = {
        "TYPE": FAKE_OUT if fake_out else CULPRIT,
        "LOCATION": solution["place"],
        "WEAPON_OR_OBJECT": solution["item"],
        "CULPRIT": solution["culprit"],
        "POV_FIGURE": "" if fake_out else solution["culprit"],
    }
    printed = value.get("prologue") or {}
    if printed:
        known.update(VICTIM=printed["victim"], TIME=printed["time"])
    lines = []
    for name in FIELDS:
        lines.append(f"{name}: {known.get(name, '')}".rstrip())
        if name == SILHOUETTES:
            lines += [f"- {suspect}:" for suspect in value["suspects"]]
    return "\n".join(lines) + "\n"


def write_sheets(root: Path, slug: str, cases: list[tuple[int, dict]]) -> list[Path]:
    """Writes the missing sheets and returns them. An existing sheet is never touched."""
    written = []
    for number, value in cases:
        path = sheet_path(root, slug, number)
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(render_sheet(number, value).encode("utf-8"))
        written.append(path)
    return written
