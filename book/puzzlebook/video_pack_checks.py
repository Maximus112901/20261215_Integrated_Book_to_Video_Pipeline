"""The rules a finished video pack must pass before it is written (ADR 0034).

Pure: it reads only the document. The video project's loader applies its own rules; where the two
differ, these require both, so a pack written here is not refused there. Several rules repeat the
reply door's, because saved content can predate a rule. Nothing is repaired.
"""

import re

from puzzlebook.design.rig import (
    DOG_OPTIONAL_PARTS,
    DOG_PARTS,
    DOG_SWAPS,
    OPTIONAL_PARTS,
    REQUIRED_PARTS,
    SWAP_GROUPS,
    is_posable,
    posable_problems,
    swap_group_problems,
)
from puzzlebook.puzzles.casefile import CASE_FILE, clue_letters, reads_anywhere
from puzzlebook.puzzles.wordsearch import _grid_form
from puzzlebook.story import FACT_SLOTS, RICH_FACT_SLOTS

VIDEO_SIZES = frozenset({12, 13, 15, 17})
NARRATIVE_KEYS = ("opening", "beats", "reveal")
_BOARD_LISTS = {
    "suspect": "suspects",
    "place": "places",
    "item": "items",
    "motive": "motives",
    "window": "windows",
    "method": "methods",
}
_SOLUTION_SLOTS = {"culprit": "suspects", "place": "places", "item": "items"}
# The richer board of ADR 0009 (format 7): its answer keys and the lists they come from.
_RICH_SOLUTION_SLOTS = {"motive": "motives", "window": "windows", "method": "methods"}
# Facts that rule out. One name: it can never be part of the answer. A pair ("the Tonic was not
# warmed"): one half may be the answer, but not both, or the fact denies the answer.
_RULING_OUT = (
    "not_culprit",
    "not_weapon",
    "not_scene",
    "not_motive",
    "not_in_window",
    "not_method",
    "not_crime_window",
)


def _fold(name: str) -> str:
    return " ".join(name.split()).casefold()


def _repeats(values: list) -> list:
    return sorted({value for value in values if values.count(value) > 1})


def _board_names(value: dict) -> list[str]:
    return [name for key in _BOARD_LISTS.values() for name in value.get(key, [])]


def _is_rich(value: dict) -> bool:
    """A mystery with the richer board, which goes into a format 7 pack."""
    return "motives" in value


def _asset_problems(assets: dict) -> list[str]:
    problems = [] if "cover_pdf" in assets else ["assets: cover_pdf is missing"]
    named = [(key, assets[key]) for key in ("cover_pdf", "cover_art") if key in assets]
    named += [("case_art", entry) for entry in assets.get("case_art", [])]
    for key, entry in named:
        if not isinstance(entry, dict):
            problems.append(f"assets: {key} must be an object, or the key left out")
        elif "licence" not in entry:
            problems.append(f"assets: {key} has no licence key")
        elif entry["licence"] is None and key != "cover_pdf":
            problems.append(f"assets: {key} needs a licence path")
    paths = [entry.get("path") for _, entry in named if isinstance(entry, dict)]
    problems += [f"assets: path {path} appears twice" for path in _repeats(paths)]
    return problems


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _entry_problems(label: str, entry: object) -> list[str]:
    """A file entry of a rig: a path, a sha256 and a licence path."""
    if not isinstance(entry, dict):
        return [f"{label}: must be an object"]
    problems = []
    if not isinstance(entry.get("path"), str) or not entry["path"]:
        problems.append(f"{label}: needs a path")
    if not re.fullmatch(r"[0-9a-f]{64}", str(entry.get("sha256"))):
        problems.append(f"{label}: sha256 is not 64 hex digits")
    if not isinstance(entry.get("licence"), str) or not entry["licence"]:
        problems.append(f"{label}: needs a licence path")
    return problems


def _tree_problems(label: str, parents: dict[str, str | None]) -> list[str]:
    roots = [name for name, parent in parents.items() if parent is None]
    problems = [] if len(roots) == 1 else [f"{label}: needs exactly one root, has {len(roots)}"]
    for name, parent in parents.items():
        if parent is not None and parent not in parents:
            problems.append(f"{label}: parent {parent!r} of {name} names no part")
    for name in parents:
        seen, step = {name}, parents[name]
        while step in parents and step is not None:
            if step in seen:
                problems.append(f"{label}: the parents of {name} run in a cycle")
                break
            seen.add(step)
            step = parents[step]
    return problems


def _swap_problems(label: str, parts: list[dict], dog: bool) -> list[str]:
    problems = []
    groups: dict[str, list[dict]] = {}
    for part in parts:
        if part.get("swap") is None:
            if part.get("rest") is not True:
                problems.append(f"{label}: {part['part']} has no swap group, so it needs rest true")
        else:
            groups.setdefault(part["swap"], []).append(part)
    for group, members in sorted(groups.items()):
        rested = [member["part"] for member in members if member.get("rest") is True]
        if len(rested) != 1:
            problems.append(
                f"{label}: swap group {group} has {len(rested) or 'no'} rest part"
                + ("s" if len(rested) > 1 else "")
            )
    names = {group: {part["part"] for part in members} for group, members in groups.items()}
    swaps = {part["part"]: part.get("swap") for part in parts}
    if dog:
        return problems + [f"{label}: {text}" for text in swap_group_problems(swaps, DOG_SWAPS)]
    if is_posable(swaps):
        return problems + [f"{label}: {problem}" for problem in posable_problems(swaps)]
    for group, expected in SWAP_GROUPS.items():
        if names.get(group) != set(expected):
            problems.append(f"{label}: swap group {group} must hold {', '.join(expected)}")
    return problems


def _pose_problems(label: str, entry: dict, parts: list[dict]) -> list[str]:
    """A posable figure lists poses and expressions that name only its own parts (ADR 0040)."""
    swaps = {part["part"]: part.get("swap") for part in parts}
    problems = []
    dog = entry.get("role") == "companion"
    if dog and "expressions" in entry:
        problems.append(f"{label}: a companion has no expressions")
    for key in ("poses",) if dog else ("poses", "expressions"):
        listed = entry.get(key)
        if not (dog or is_posable(swaps)):
            if listed is not None:
                problems.append(f"{label}: {key} need a posable figure")
            continue
        if not isinstance(listed, list) or not listed:
            problems.append(f"{label}: a posable figure needs {key}")
            continue
        names = [one.get("name") for one in listed]
        problems += [f"{label}: {key} name {name} appears twice" for name in _repeats(names)]
        for one in listed:
            unknown = sorted((set(one.get("turns", {})) | set(one.get("front", []))) - set(swaps))
            if unknown:
                problems.append(f"{label}: {one.get('name')} names parts {', '.join(unknown)}")
            if any(swaps.get(part) != group for group, part in one.get("swaps", {}).items()):
                problems.append(f"{label}: {one.get('name')} names a state the figure lacks")
    if "sheet" in entry:
        problems += _entry_problems(f"{label}: sheet", entry["sheet"])
    return problems


def _character_problems(entry: object) -> list[str]:
    """One `assets.characters[]` entry: check 1 (parts), 2 (viewbox), 5 (tree and swap groups) and
    6 (pivots) of ADR 0036. The file checks are in design/rig.py."""
    if not isinstance(entry, dict):
        return ["assets: a character must be an object"]
    label = f"character {entry.get('id')}"
    problems = []
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(entry.get("id"))):
        problems.append(f"{label}: id is not a character id")
    if not isinstance(entry.get("name"), str) or not entry["name"].strip():
        problems.append(f"{label}: needs a name")
    role = entry.get("role")
    dog = role == "companion"
    sources = {
        "detective": ("pack", "owner"),
        "companion": ("pack", "owner"),
        "suspect": ("case",),
    }.get(role)
    if sources is None:
        problems.append(f"{label}: role must be detective, companion or suspect")
    elif entry.get("name_source") not in sources:
        problems.append(f"{label}: name_source must be {' or '.join(sources)}")
    box = entry.get("viewbox")
    if not (isinstance(box, list) and len(box) == 4 and all(map(_is_number, box))):
        return [*problems, f"{label}: viewbox must be four numbers"]
    if box[2] <= 0 or box[3] <= 0:
        return [*problems, f"{label}: viewbox needs a positive width and height"]
    if role != "suspect":
        problems += _entry_problems(f"{label}: full", entry.get("full"))
    parts = entry.get("parts")
    if not isinstance(parts, list) or not all(isinstance(part, dict) for part in parts):
        return [*problems, f"{label}: parts must be a list of objects"]
    names = [part.get("part") for part in parts]
    problems += [f"{label}: part {name} appears twice" for name in _repeats(names)]
    required = DOG_PARTS if dog else REQUIRED_PARTS
    problems += [
        f"{label}: required part {name} is missing" for name in required if name not in names
    ]
    known = {*required, *(DOG_OPTIONAL_PARTS if dog else OPTIONAL_PARTS)}
    problems += [f"{label}: part {name} is not a known part" for name in names if name not in known]
    if problems:
        return problems
    order = sorted(parts, key=lambda part: (part.get("z"), part["part"]))
    if not all(isinstance(part.get("z"), int) for part in parts):
        return [*problems, f"{label}: every part needs an integer z"]
    if order != parts:
        problems.append(f"{label}: parts must be sorted by z, then by part")
    paths = [entry.get("full", {}).get("path")] + [part.get("path") for part in parts]
    problems += [f"{label}: path {path} appears twice" for path in _repeats(paths)]
    for part in parts:
        where = f"{label}: {part['part']}"
        problems += _entry_problems(where, part)
        pivot = part.get("pivot")
        if not (isinstance(pivot, list) and len(pivot) == 2 and all(map(_is_number, pivot))):
            problems.append(f"{where}: pivot must be two numbers")
        elif not (box[0] <= pivot[0] <= box[0] + box[2] and box[1] <= pivot[1] <= box[1] + box[3]):
            problems.append(f"{where}: pivot {pivot} is outside the viewbox")
    problems += _tree_problems(label, {part["part"]: part.get("parent") for part in parts})
    problems += _swap_problems(label, parts, dog)
    return problems + _pose_problems(label, entry, parts)


def _characters_problems(characters: object) -> list[str]:
    if not isinstance(characters, list) or not characters:
        return ["assets: characters must be a list of characters, or the key left out"]
    ids = [entry.get("id") for entry in characters if isinstance(entry, dict)]
    problems = [f"assets: character id {name} appears twice" for name in _repeats(ids)]
    for entry in characters:
        problems += _character_problems(entry)
    return problems


def _id_problems(puzzles: list[dict], skipped: list[dict]) -> list[str]:
    positions = [puzzle["position"] for puzzle in puzzles]
    grid_ids = [grid["grid_id"] for puzzle in puzzles for grid in puzzle["grids"]]
    problems = [f"position {position} appears twice" for position in _repeats(positions)]
    problems += [f"grid_id {grid_id} appears twice" for grid_id in _repeats(grid_ids)]
    problems += [
        f"grid_id {entry['grid_id']} is both present and skipped"
        for entry in skipped
        if entry["grid_id"] in grid_ids
    ]
    for puzzle in puzzles:
        label = f"puzzle {puzzle['position']}"
        sources = [grid["source"] for grid in puzzle["grids"]]
        if sources.count("print") != 1:
            problems.append(f"{label}: needs exactly one print grid")
        problems += [
            f"{label}: video grid size {grid['size']} is not one of {sorted(VIDEO_SIZES)}"
            for grid in puzzle["grids"]
            if grid["source"] != "print" and grid["size"] not in VIDEO_SIZES
        ]
        forms = [_grid_form(word).upper() for word in puzzle["words"]]
        problems += [f"{label}: word {form} appears twice" for form in _repeats(forms)]
    return problems


def _case_grid_problems(puzzle: dict) -> list[str]:
    """The missing word is nowhere in the grid, and the unused cells spell the clue."""
    label = f"puzzle {puzzle['position']}"
    missing_word, clue = puzzle.get("missing_word"), puzzle.get("clue")
    if not isinstance(missing_word, str) or not isinstance(clue, str):
        return [f"{label}: missing_word and clue are required"]
    if missing_word not in puzzle["words"]:
        return [f"{label}: missing word {missing_word!r} is not one of its words"]
    missing = _grid_form(missing_word).upper()
    if not re.fullmatch(r"[A-Z]+", missing):
        return [f"{label}: missing word {missing_word!r} must be letters A-Z only"]
    letters = clue_letters(clue)
    if not letters:
        return [f"{label}: the clue holds no letter"]
    expected = {_grid_form(word) for word in puzzle["words"] if word != missing_word}
    problems = []
    for grid in puzzle["grids"]:
        rows, where = grid["rows"], grid["grid_id"]
        if {placement["word"] for placement in grid["placements"]} != expected:
            problems.append(f"{where}: every word but the missing one needs a placement")
        if reads_anywhere(rows, missing):
            problems.append(f"{where}: the missing word {missing} reads in the grid")
        covered = {
            (
                placement["row"] + placement["dr"] * i,
                placement["col"] + placement["dc"] * i,
            )
            for placement in grid["placements"]
            for i in range(len(placement["word"]))
        }
        unused = "".join(
            letter
            for row, cells in enumerate(rows)
            for col, letter in enumerate(cells)
            if (row, col) not in covered
        )
        if unused[: len(letters)] != letters:
            problems.append(f"{where}: the unused cells do not spell the clue")
    return problems


def _board_problems(label: str, value: dict) -> list[str]:
    folded = [_fold(name) for name in _board_names(value)]
    problems = [f"{label}: a board name is blank"] if "" in folded else []
    problems += [f"{label}: board name {name!r} appears twice" for name in _repeats(folded)]
    solution = value.get("solution", {})
    slots = _SOLUTION_SLOTS | (_RICH_SOLUTION_SLOTS if _is_rich(value) else {})
    for slot, key in slots.items():
        if solution.get(slot) not in value.get(key, []):
            problems.append(f"{label}: the solution's {slot} is not a name on the board")
    return problems


def _clue_problems(label: str, value: dict, clue: dict, sentence: str) -> list[str]:
    """Every fact of a clue is checked. A second fact (`also`) is allowed only on a rich board."""
    problems = _fact_problems(label, value, clue, sentence)
    if "also" in clue:
        if _is_rich(value) and isinstance(clue["also"], dict):
            problems += _fact_problems(label, value, clue["also"], sentence)
        else:
            problems.append(f"{label}: a second fact needs the richer board")
    return problems


def _fact_problems(label: str, value: dict, fact: dict, sentence: str) -> list[str]:
    kind, names = fact.get("fact"), fact.get("names", [])
    slots = (RICH_FACT_SLOTS if _is_rich(value) else FACT_SLOTS).get(kind)
    if slots is None or len(names) != len(slots):
        return [f"{label}: fact {kind!r} with {len(names)} name(s) is not a known fact"]
    problems = []
    for name, slot in zip(names, slots, strict=True):
        if name not in value.get(_BOARD_LISTS[slot], []):
            problems.append(f"{label}: {name!r} is not a {slot} on the board")
        # Exact and as whole words: "Cook" inside "Cookbook" does not name the Cook.
        if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", sentence):
            problems.append(f"{label}: the clue sentence does not name {name!r}")
    if kind in _RULING_OUT and set(names) <= set(value.get("solution", {}).values()):
        problems.append(f"{label}: a {kind} fact names the solution")
    return problems


def _mystery_problems(number: int, value: dict, puzzles: list[dict], narrative: bool) -> list[str]:
    label = f"mystery {number}"
    problems = [] if str(value.get("port") or "").strip() else [f"{label}: the port is empty"]
    present = [key for key in NARRATIVE_KEYS if value.get(key)]
    if narrative and len(present) != len(NARRATIVE_KEYS):
        problems.append(f"{label}: a narrative pack needs {', '.join(NARRATIVE_KEYS)}")
    if not narrative and any(value.get(key) is not None for key in NARRATIVE_KEYS):
        problems.append(f"{label}: narrative fields in a pack with no narrative")
    problems += _board_problems(label, value)

    clues, missing = value.get("clues", []), value.get("missing_words", [])
    counts = [len(puzzles), len(clues), len(missing)]
    if narrative:
        counts.append(len(value.get("beats") or []))
    if not puzzles or len(set(counts)) != 1:
        return [*problems, f"{label}: puzzles, clues, missing words and beats differ: {counts}"]
    positions = [puzzle["position"] for puzzle in puzzles]
    if positions != list(range(positions[0], positions[0] + len(positions))):
        problems.append(f"{label}: its puzzles are not consecutive")
    board = {_fold(name) for name in _board_names(value)}
    for puzzle, fact, word in zip(puzzles, clues, missing, strict=True):
        where = f"puzzle {puzzle['position']}"
        if puzzle.get("missing_word") != word:
            problems.append(f"{where}: its missing word is not the mystery's")
        if _fold(word) not in board:
            problems.append(f"{where}: missing word {word!r} is not a board name")
        problems += _clue_problems(where, value, fact, str(puzzle.get("clue", "")))

    hints = value.get("hints", [])
    if len(hints) != 3:
        problems.append(f"{label}: needs 3 hints")
    else:
        solution = value.get("solution", {})
        answer = [solution.get(key, "") for key in ("culprit", "place", "item")]
        if any(_fold(str(name)) not in _fold(str(hints[2])) for name in answer):
            problems.append(f"{label}: hint 3 does not name the culprit, place and item")
    return problems


def _story_problems(
    story: object, puzzles: list[dict], narrative: bool, only: int | None = None
) -> list[str]:
    """`only` is the case of a case pack: it holds that case and no other."""
    if not isinstance(story, dict):
        return ["a case file book needs a story"]
    cases, finale = story.get("cases"), story.get("finale")
    if not story.get("pack") or not cases or not isinstance(finale, dict):
        return ["story: pack, cases and finale are required"]
    numbers = [case.get("position") for case in cases]
    if only is not None and numbers != [only]:
        return [f"story: the pack of case {only} holds case(s) {numbers}"]
    if only is None and numbers != list(range(1, len(cases) + 1)):
        return [f"story: case positions must run 1 to {len(cases)}, not {numbers}"]
    problems = [
        f"puzzle {puzzle['position']}: no case has mystery {puzzle.get('mystery')}"
        for puzzle in puzzles
        if puzzle.get("mystery") not in numbers
    ]
    for case in cases:
        number = case["position"]
        own = [puzzle for puzzle in puzzles if puzzle.get("mystery") == number]
        problems += _mystery_problems(number, case.get("value", {}), own, narrative)
    return problems


def _book_problems(document: dict) -> list[str]:
    """The format 3 book fields and the hashes of the export (ADR 0038)."""
    book = document.get("book", {})
    problems = []
    link = book.get("amazon_url")  # null until the book has an ASIN (format 6)
    if link is not None and not re.fullmatch(
        r"https://www\.amazon\.com/dp/[A-Z0-9]{10}", str(link)
    ):
        problems.append("book: amazon_url is not an Amazon product link, or null")
    line = book.get("series_line", "")
    if line is not None and not str(line).strip():
        problems.append("book: series_line must be text or null")
    puzzles, mysteries = book.get("puzzle_count"), book.get("mystery_count")
    if not isinstance(puzzles, int) or puzzles < len(document["puzzles"]):
        problems.append("book: puzzle_count is missing or too small")
    if not isinstance(mysteries, int) or mysteries < len(
        document.get("story", {}).get("cases", [])
    ):
        problems.append("book: mystery_count is missing or too small")
    export = document.get("export", {})
    keys = ["book_json_sha256", "interior_sha256"]
    keys += ["notes_sha256"] if "case" in document else []
    problems += [
        f"export: {key} is not 64 hex digits"
        for key in keys
        if not re.fullmatch(r"[0-9a-f]{64}", str(export.get(key)))
    ]
    return problems


def _case_pack_problems(document: dict) -> list[str]:
    """A case pack holds nothing of another case (ADR 0038)."""
    case, number = document["case"], document["case"].get("number")
    problems = [
        f"puzzle {puzzle['position']}: belongs to mystery {puzzle.get('mystery')}, not {number}"
        for puzzle in document["puzzles"]
        if puzzle.get("mystery") != number
    ]
    finale = document.get("story", {}).get("finale", {}).get("value", {})
    extra = sorted(set(finale) - {"detective", "prologue"})
    problems += [f"story: a case pack may not hold the finale's {key}" for key in extra]
    for entry in document["assets"].get("case_art", []):
        if entry.get("mystery") != number:
            problems.append("assets: case_art of another case")
        elif _entry_problems("assets: case_art png", entry.get("png")):
            problems.append("assets: case_art needs a png with path, sha256 and licence")
        elif entry.get("video_use") is not True:
            problems.append("assets: case_art needs video_use true")
    for entry in document["assets"].get("backgrounds", []):
        if entry.get("mystery") != number:
            problems.append("assets: background of another case")
        elif (
            _entry_problems("assets: background", entry)
            or _entry_problems("assets: background png", entry.get("png"))
            or entry.get("video_use") is not True
        ):
            problems.append("assets: a background needs a file, a png, a licence and video_use")
    if case.get("clues") != [puzzle.get("clue") for puzzle in document["puzzles"]]:
        problems.append("case: clues are not the puzzles' clues in order")
    if not isinstance(case.get("book_only_remaining"), int) or case["book_only_remaining"] < 1:
        problems.append("case: book_only_remaining must be at least 1")
    return problems


def document_problems(document: dict, narrative: bool = False) -> list[str]:
    """Why this pack must not be written; empty when it may be. `narrative` says whether the
    book's story pack asks for narrative text. Placements are checked where grids are made."""
    puzzles = document["puzzles"]
    problems = _asset_problems(document["assets"])
    if "characters" in document["assets"]:
        problems += _characters_problems(document["assets"]["characters"])
    problems += _id_problems(puzzles, document["skipped"])
    problems += _book_problems(document)
    if "case" in document:
        problems += _case_pack_problems(document)
    cases = [puzzle for puzzle in puzzles if puzzle["type"] == CASE_FILE.id]
    for puzzle in cases:
        problems += _case_grid_problems(puzzle)
    if cases or "story" in document:
        only = document["case"].get("number") if "case" in document else None
        problems += _story_problems(document.get("story"), cases, narrative, only)
    return problems
