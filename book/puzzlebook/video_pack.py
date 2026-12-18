"""Writes the video pack of a book for a separate video project (ADR 0027, 0038, 0042, 0043,
and ADR 0002 and 0005 of the repository root).

A book with no cases gets out/<slug>/video_pack.json. A case book gets one pack per case the owner
marked `video`, in out/<slug>/video_pack/, with an `index.json` that names the held cases. Each
case is judged alone: a case that fails a check is held and reported, and the others are written.

A pack adds grids and placements to what `book.json` already records. The printed grids are rebuilt
from the stored seeds with the build's own function, then compared letter by letter with the
exported interior.pdf, so a pack can never describe a grid the book does not hold. The finished
document passes `video_pack_checks` before it is written (ADR 0034). It reads the database, the
export folder, the owner's case notes and the cold open sheets, and writes only the pack files.
"""

import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from random import Random

from pack_contract.book_files import INDEX_NAME, parse_book_files
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack, unexpected_warnings
from pypdf import PdfReader
from sqlmodel import Session

from puzzlebook.case_notes import BOOK_ONLY, MADE, VIDEO, CaseNotes, load_notes, notes_path
from puzzlebook.cold_open import load_sheet, pack_name, sheet_path
from puzzlebook.compliance.publishing import latest_publish
from puzzlebook.config import Config, ContentRules
from puzzlebook.content import Screen, book_spec, saved_cases
from puzzlebook.core.books import book_config
from puzzlebook.core.build import generate_puzzles, plugin_input
from puzzlebook.core.models import Book, BookSpec
from puzzlebook.core.paths import book_assets, repo_root
from puzzlebook.core.seeds import video_seed
from puzzlebook.core.story_shape import mystery_of
from puzzlebook.design import load_design
from puzzlebook.design.character import series_line
from puzzlebook.design.companion import MASTER_ART, companion_folder
from puzzlebook.design.design_folder import INTERIOR_FOLDER, LICENCES_FILE
from puzzlebook.design.kit import KIT_NAME, Suspect, load_kit, suspect, suspect_asset
from puzzlebook.design.pose import (
    SHEET_HEIGHT,
    SHEET_WIDTH,
    Piece,
    load_dog_poses,
    load_expressions,
    load_poses,
    sheet_html,
)
from puzzlebook.design.rig import DOG, RIGS_DIR, character_file_problems, load_rig, rig_asset
from puzzlebook.design.video_art import approval_problem, load_background, video_folder
from puzzlebook.export import design_name, interior_art_for, read_book_json
from puzzlebook.puzzles.base import REGISTRY, ContentSpec, Puzzle
from puzzlebook.puzzles.casefile import CASE_FILE
from puzzlebook.puzzles.wordsearch import PlacementError, _grid_form
from puzzlebook.stage import EXPORT_CURRENT, export_state, published_cover_cause
from puzzlebook.story import load_pack
from puzzlebook.video_case import case_document, render_picture, screenshot_html
from puzzlebook.video_pack_checks import VIDEO_SIZES, document_problems

FORMAT_VERSION = 6
RICH_FORMAT_VERSION = 7  # a book whose mysteries have a motive, a window and a method
INDEX_FORMAT = 6
FILE_NAME = "video_pack.json"
CASE_FOLDER = "video_pack"
AMAZON_URL = "https://www.amazon.com/dp/{asin}"
# A case pack, its picture, its cold open sheet, its background, or a sprite sheet named after a
# figure.
CASE_FILE_NAME = re.compile(
    r"case-(\d{3})(?:\.(?:json|png)|-cold-open\.md|-([a-z0-9]+(?:-[a-z0-9]+)*)\.png)"
)
_SUSPECT_ID = re.compile(r"suspect-\d+")
_BACKGROUND = "background"
# (size, difficulty) of the extra grids made for each puzzle, besides the printed one.
VIDEO_GRIDS: tuple[tuple[int, str], ...] = (
    (12, "easy"),
    (13, "medium"),
    (15, "hard"),
    (17, "hard"),
)

# The eight reading directions a word search placement may use.
_DIRECTIONS = {(d_row, d_col) for d_row in (-1, 0, 1) for d_col in (-1, 0, 1)} - {(0, 0)}
_PUZZLE_PAGE = re.compile(r"\s*Puzzle (\d+)\b")
_ONE_LETTER = re.compile(r"[A-Z]")


def placement_problems(
    rows: list[str], placements: list[dict], expected_words: set[str] | None = None
) -> list[str]:
    """Why these rows and placements do not describe a valid word search; empty when they do.

    Every placement must spell its word from the cells it names. `expected_words`, when given, is
    the exact set of words the placements must cover."""
    size = len(rows)
    problems = []
    for row_index, row in enumerate(rows):
        if len(row) != size:
            problems.append(f"row {row_index} has {len(row)} cells in a {size}-row grid")
        elif not re.fullmatch(r"[A-Z]+", row):
            problems.append(f"row {row_index} holds something other than A-Z")
    if problems:
        return problems
    for placement in placements:
        word = placement["word"]
        row, col = placement["row"], placement["col"]
        step = (placement["dr"], placement["dc"])
        if step not in _DIRECTIONS:
            problems.append(f"{word}: direction {step} is not one of the 8 directions")
            continue
        end_row, end_col = row + step[0] * (len(word) - 1), col + step[1] * (len(word) - 1)
        if not all(0 <= cell < size for cell in (row, col, end_row, end_col)):
            problems.append(f"{word}: runs outside the {size}x{size} grid")
            continue
        spelled = "".join(rows[row + step[0] * i][col + step[1] * i] for i in range(len(word)))
        if spelled != word:
            problems.append(f"{word}: its cells spell {spelled}")
    placed = {placement["word"] for placement in placements}
    if expected_words is not None and placed != expected_words:
        problems.append("the placed words are not the puzzle's words")
    elif len(placed) != len(placements):
        problems.append("a word is placed twice")
    return problems


def printed_letters(page_texts: list[str]) -> dict[int, list[str]]:
    """Per printed puzzle number, the single-letter lines of its page, in reading order.

    The grid is drawn row by row, so the first size*size letters are the grid; the caller cuts."""
    found: dict[int, list[str]] = {}
    for text in page_texts:
        match = _PUZZLE_PAGE.match(text)
        if match:
            lines = (line.strip() for line in text.splitlines())
            found[int(match.group(1))] = [line for line in lines if _ONE_LETTER.fullmatch(line)]
    return found


def pdf_problems(page_texts: list[str], print_rows: list[list[str]]) -> list[str]:
    """Where the printed pages and the rebuilt print grids disagree; empty when they match."""
    printed = printed_letters(page_texts)
    expected_numbers = list(range(1, len(print_rows) + 1))
    if sorted(printed) != expected_numbers:
        return [f"the interior has puzzle pages {sorted(printed)}, not 1 to {len(print_rows)}"]
    problems = []
    for number, rows in zip(expected_numbers, print_rows, strict=True):
        cells = "".join(rows)
        if "".join(printed[number][: len(cells)]) != cells:
            problems.append(f"puzzle {number}: the printed grid differs from the rebuilt one")
    return problems


def _grid_entry(grid_id: str, source: str, seed: int, difficulty: str, puzzle: Puzzle) -> dict:
    rows = list(puzzle.data["grid"])
    return {
        "grid_id": grid_id,
        "source": source,
        "size": len(rows),
        "difficulty": difficulty,
        "seed": seed,
        "rows": rows,
        "placements": [
            {key: placement[key] for key in ("word", "row", "col", "dr", "dc")}
            for placement in puzzle.data["placements"]
        ],
    }


def _expected_words(puzzle: Puzzle) -> set[str]:
    """The words with a placement: a case file's missing word is in `words` but not in the grid."""
    missing = puzzle.data.get("missing_word")
    words = {_grid_form(word) for word in puzzle.data["words"]}
    return words - {_grid_form(missing)} if missing else words


def format_version_of(story: dict | None) -> int:
    """7 for a story with the richer board (ADR 0009), else the format every other book keeps."""
    cases = story["cases"] if story else []
    return (
        RICH_FORMAT_VERSION if any("motives" in case["value"] for case in cases) else FORMAT_VERSION
    )


def build_document(
    data: BookSpec,
    config: Config,
    book_info: dict,
    print_puzzles: list[Puzzle],
    story: dict | None,
    assets: dict,
    video_grids: tuple[tuple[int, str], ...] = VIDEO_GRIDS,
) -> dict:
    """The video pack as a dict. Pure: no database, no PDF, no file. Raises ValueError when a
    grid fails the placement check, so nothing wrong is ever written."""
    plugin = REGISTRY[data.type_id]
    puzzles = []
    skipped = []
    for index, (content, printed) in enumerate(zip(data.puzzles, print_puzzles, strict=True)):
        position = index + 1
        grids = [
            _grid_entry(
                f"p{position}-print", "print", printed.seed, printed.params["difficulty"], printed
            )
        ]
        problems = placement_problems(
            grids[0]["rows"], grids[0]["placements"], _expected_words(printed)
        )
        for size, difficulty in video_grids:
            grid_id = f"p{position}-v{size}-{difficulty}"
            seed = video_seed(data.seed, index, size, difficulty)
            params = plugin.params_model(
                **{**data.params, "size": size, "difficulty": difficulty},
                min_font_pt=config.kdp.fonts.min_pt,
            )
            try:
                video = plugin.generate(params, plugin_input(plugin, content), Random(seed))
            except PlacementError as error:
                skipped.append(
                    {
                        "grid_id": grid_id,
                        "size": size,
                        "difficulty": difficulty,
                        "reason": str(error),
                    }
                )
                continue
            entry = _grid_entry(grid_id, "video", seed, difficulty, video)
            problems += [
                f"{grid_id}: {problem}"
                for problem in placement_problems(
                    entry["rows"], entry["placements"], _expected_words(video)
                )
            ]
            grids.append(entry)
        if problems:
            raise ValueError(f"Puzzle {position} fails the placement check: " + "; ".join(problems))
        entry = {
            "position": position,
            "type": data.type_id,
            "subtheme": content.subtheme,
            "words": sorted(printed.data["words"]),
            "grids": grids,
        }
        found = mystery_of(data.story, index) if data.story else None
        if data.type_id == CASE_FILE.id and found:
            # `mystery` is the case's position in the pack's story, which counts from 1.
            entry |= {
                "mystery": found[0] + 1,
                "missing_word": content.missing_word,
                "clue": content.clue,
            }
        puzzles.append(entry)
    document = {
        "format_version": format_version_of(story),
        "book": book_info,
        "puzzles": puzzles,
        "skipped": skipped,
        "assets": assets,
    }
    if story:
        document["story"] = story
    return document


def render_document(document: dict) -> bytes:
    """Sorted keys, UTF-8, strict JSON: `allow_nan=False` because Python's default is not strict."""
    text = json.dumps(document, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return (text + "\n").encode("utf-8")  # bytes, so Windows does not turn "\n" into "\r\n"


def sha256_of(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def _asset(shown_path: str, file: Path, licence: str | None) -> dict:
    return {"licence": licence, "path": shown_path, "sha256": sha256_of(file)}


def character_assets(
    pack_id: str | None, rigs_dir: Path | None = None, palette: list[str] | None = None
) -> list[dict] | None:
    """The rigs of the character and the companion that the book's story pack names (ADR 0036,
    ADR 0042), or None when neither has a rig. A rig that fails its gate raises DesignError: the
    pack is not written without it. `palette` is for tests; the gate loads the character's."""
    if not pack_id:
        return None
    pack = load_pack(pack_id).pack
    folder = rigs_dir or RIGS_DIR
    names = [pack.character, pack.companion.id if pack.companion else None]
    found = [
        rig_asset(load_rig(name, folder, palette))
        for name in names
        if name and (folder / name).is_dir()
    ]
    return found or None


def companion_problem(book: Book, root: Path, rigs_dir: Path | None = None) -> str | None:
    """Why the companion's rig does not fit this book: two books may each have a companion with
    one id, so the rig names the master it was cut from (ADR 0042)."""
    companion = load_pack(book.story_pack).pack.companion if book.story_pack else None
    folder = rigs_dir or RIGS_DIR
    if not companion or not (folder / companion.id).is_dir():
        return None
    master = companion_folder(root, book.slug) / MASTER_ART
    cut_from = load_rig(companion.id, folder).spec.master_sha256
    if not master.is_file() or sha256_of(master) != cut_from:
        return f"the rig {companion.id!r} was not cut from this book's companion master ({master})"
    return None


def suspect_figures(notes: CaseNotes, kit_dir: Path | None = None) -> list[tuple[dict, Suspect]]:
    """Each suspect's pack entry and composed parts, from the kit (ADR 0040). Empty when the notes
    choose no figure. A kit that fails its gate, or an unknown choice, raises DesignError."""
    chosen = notes.figures()
    if not chosen:
        return []
    name = notes.kit or KIT_NAME
    kit = load_kit(kit_dir or RIGS_DIR / name)
    found = []
    for number, one in enumerate(chosen, 1):
        figure = suspect(kit, one.body, one.head, one.colour)
        found.append((suspect_asset(kit, number, one.name, figure, name), figure))
    return found


def render_sheet(
    parts: dict[str, Piece],
    view_box: tuple[float, ...],
    png: Path,
    config: Config,
    drawn: dict[str, bytes] | None = None,
    poses: dict | None = None,
    expressions: dict | None = None,
) -> None:
    """Every pose and expression of one figure on one picture. `drawn` keeps each picture of a
    run, so the detective is not drawn again for every case. A person's poses and expressions
    are the shared ones; a dog's caller passes its own poses and no expression."""
    poses = load_poses() if poses is None else poses
    expressions = load_expressions() if expressions is None else expressions
    html = sheet_html(parts, view_box, poses, expressions)
    if drawn is not None and html in drawn:
        png.write_bytes(drawn[html])
        return
    screenshot_html(html, png, SHEET_WIDTH, SHEET_HEIGHT, config)
    if drawn is not None:
        drawn[html] = png.read_bytes()


def pack_path(file: Path, root: Path, pack_folder: Path) -> str:
    """The path a pack gives for a file of the export folder: relative to the project root, or
    relative to the pack for a folder outside the project. Never an absolute path, which would hold
    a user name."""
    try:
        return file.resolve().relative_to(repo_root(root).resolve()).as_posix()
    except ValueError:
        return file.resolve().relative_to(pack_folder.resolve(), walk_up=True).as_posix()


def collect_assets(
    book: Book,
    data: BookSpec,
    folder: Path,
    root: Path,
    pack_folder: Path,
    cover_changed: bool = False,
) -> dict:
    """The cover PDF, the cover art, the case pictures the printed book uses and, when its story
    pack names a character with a rig, the rig (ADR 0036). Paths are
    relative to the project root with forward slashes: an absolute path would hold a user name.
    The cover PDF follows the export folder (`pack_path`).

    With `cover_changed`, the design folder no longer describes the exported cover, so neither its
    art nor its licence file is named."""
    exported = read_book_json(folder) or {}
    cover = exported.get("cover")
    name = design_name(cover) if isinstance(cover, dict) and not cover_changed else None
    assets: dict = {}
    design_licence = None
    if name:
        design = load_design(book_assets(root, name))
        if (design.folder / LICENCES_FILE).is_file():  # a path to a missing file is never given
            design_licence = f"assets/books/{name}/{LICENCES_FILE}"
        if design.settings.art:
            assets["cover_art"] = _asset(
                f"assets/books/{name}/{design.settings.art}",
                design.folder / design.settings.art,
                design_licence,
            )
    cover_pdf = folder / "cover.pdf"
    cover_path = pack_path(cover_pdf, root, pack_folder)
    assets["cover_pdf"] = _asset(cover_path, cover_pdf, design_licence)
    art = interior_art_for(root, book, data)
    cases = []
    if art:
        base = f"assets/books/{art.folder}/{INTERIOR_FOLDER}"
        pictures = {number: f"case-{number}.svg" for number in art.cases}
        pictures |= {number: f"scene-{number}.svg" for number in art.scenes}
        for number, name in sorted(pictures.items()):
            entry = _asset(
                f"{base}/{name}", repo_root(root) / base / name, f"{base}/{LICENCES_FILE}"
            )
            cases.append(entry | {"mystery": number})
    assets["case_art"] = cases
    problem = companion_problem(book, root)
    if problem:
        raise ValueError(problem)
    characters = character_assets(book.story_pack)
    if characters:
        assets["characters"] = characters
    return assets


def _story_entry(session: Session, book: Book) -> dict | None:
    """The saved cases as `book.json` holds them, with the finale (part 0) split out."""
    if not book.story_pack:
        return None
    saved = [
        {"position": case.position, "subtheme": case.subtheme, "value": case.value}
        for case in saved_cases(session, book.id)
    ]
    finale = next(case for case in saved if case["position"] == 0)
    return {
        "pack": book.story_pack,
        "cases": sorted(
            (case for case in saved if case["position"] > 0), key=lambda case: case["position"]
        ),
        "finale": finale,
    }


def export_hashes(folder: Path) -> dict:
    """What a pack records of the export it describes, so `status` can tell when it is stale."""
    return {
        "book_json_sha256": sha256_of(folder / "book.json"),
        "interior_sha256": sha256_of(folder / "interior.pdf"),
    }


def _case_file_number(name: str) -> int | None:
    """The case of a file this command writes, or None: it removes no other file."""
    match = CASE_FILE_NAME.fullmatch(name)
    if not match:
        return None
    figure = match.group(2)
    known = figure == _BACKGROUND or (figure and _SUSPECT_ID.fullmatch(figure))
    if figure and not (known or (RIGS_DIR / figure).is_dir()):
        return None
    return int(match.group(1))


def _remove_case_files(pack_folder: Path, wanted: Callable[[str, int], bool]) -> list[str]:
    """Removes the case files that `wanted` picks by name and case number; returns their names."""
    removed = []
    for path in sorted(pack_folder.glob("case-*")):
        number = _case_file_number(path.name)
        if number is not None and wanted(path.name, number):
            path.unlink()
            removed.append(path.name)
    return removed


def _case_marks(
    cases: list[dict], slug: str, root: Path, pack_folder: Path
) -> tuple[dict[int, tuple[CaseNotes, bytes]], list[str]]:
    """Every printed case's checked notes, and the files removed. Refuses unless each case is
    marked, one is video and at most half are video or made.

    The files of a case now marked `book_only` are removed before any refusal: such a pack must
    not stay on disk to be handed over."""
    found = {}
    for case in cases:
        number = case["position"]
        found[number] = load_notes(notes_path(root, slug, number), case["value"]["suspects"])
    kept_back = {number for number, (notes, _) in found.items() if notes.use == BOOK_ONLY}
    removed = _remove_case_files(pack_folder, lambda _, number: number in kept_back)
    unmarked = [number for number, (notes, _) in sorted(found.items()) if not notes.use]
    # A made case is a video too, so it counts toward the limit that keeps half the book unseen.
    videos = sum(notes.use in (VIDEO, MADE) for notes, _ in found.values())
    problem = None
    if unmarked:
        problem = (
            f"Mark case {', '.join(map(str, unmarked))} as {VIDEO!r}, {BOOK_ONLY!r} or {MADE!r} "
            f'(`use = "..."` in designs/{slug}/case_notes)'
        )
    elif not any(notes.use == VIDEO for notes, _ in found.values()):
        problem = f"No case is marked {VIDEO!r}, so there is no pack to write"
    elif videos * 2 > len(found):
        problem = (
            f"{videos} of {len(found)} cases are marked {VIDEO!r} or {MADE!r}; at most half may be"
        )
    if problem:
        gone = f". Removed packs of {BOOK_ONLY} cases: {', '.join(removed)}" if removed else ""
        raise ValueError(problem + gone)
    return found, removed


def _write(path: Path, data: bytes) -> bool:
    """Write one file whole, or not at all. A file with the same bytes is left alone, so a second
    run changes nothing. Returns whether the file changed."""
    if path.is_file() and path.read_bytes() == data:
        return False
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)
    return True


def _figure_sheets(
    case: dict,
    number: int,
    notes: CaseNotes,
    pack_folder: Path,
    root: Path,
    config: Config,
    scratch: str,
    drawn: dict[str, bytes],
) -> list[tuple[Path, bytes]]:
    """Adds the case's suspects and a sprite sheet for each posable figure to the case's
    `assets.characters`, and returns the sheets to write (ADR 0040)."""
    characters = [dict(entry) for entry in case["assets"].get("characters", [])]
    figures = []
    for entry in characters:
        if entry.get("poses"):
            rig = load_rig(entry["id"])
            own = (load_dog_poses(rig.folder), {}) if rig.spec.kind == DOG else (None, None)
            figures.append((entry, rig.pieces(), rig.spec.viewbox, *own))
    for entry, chosen in suspect_figures(notes):
        characters.append(entry)
        figures.append((entry, chosen.pieces, chosen.view_box, None, None))
    sheets = []
    for entry, parts, view_box, poses, expressions in figures:
        name = f"case-{number:03}-{entry['id']}.png"
        png = Path(scratch) / name
        render_sheet(parts, view_box, png, config, drawn, poses, expressions)
        shown = pack_path(pack_folder / name, root, pack_folder)
        licence = entry["parts"][0]["licence"]
        entry["sheet"] = _asset(shown, png, licence)
        sheets.append((pack_folder / name, png.read_bytes()))
    if characters:
        case["assets"] = case["assets"] | {"characters": characters}
    return sheets


def _approve_case_art(case: dict, records: Path) -> list[str]:
    """Marks each case picture as approved for video, or says why it is not (ADR 0042)."""
    problems = []
    approved = []
    for entry in case["assets"]["case_art"]:
        problem = approval_problem(records, Path(entry["path"]).name, entry["sha256"])
        if problem:
            problems.append(problem)
        approved.append(entry | {"video_use": True})
    case["assets"] = case["assets"] | {"case_art": approved}
    return problems


def _background(
    case: dict,
    number: int,
    pack_folder: Path,
    root: Path,
    records: Path,
    config: Config,
    scratch: str,
) -> list[tuple[Path, bytes]]:
    """Adds the case's background, when it has one, and returns its picture to write."""
    found = load_background(records, number)
    if found is None:
        return []
    file, digest = found
    name = f"case-{number:03}-{_BACKGROUND}.png"
    png = Path(scratch) / name
    render_picture(file, png, config)
    shown = records.relative_to(repo_root(root))
    licence = (shown / LICENCES_FILE).as_posix()
    entry = {
        "licence": licence,
        "mystery": number,
        "path": (shown / file.name).as_posix(),
        "sha256": digest,
        "video_use": True,
        "png": _asset(pack_path(pack_folder / name, root, pack_folder), png, licence),
    }
    case["assets"] = case["assets"] | {"backgrounds": [entry]}
    return [(pack_folder / name, png.read_bytes())]


def contract_problems(document: dict) -> list[str]:
    """What the video project's parser says about this pack: a refusal, or a warning that the
    writer does not expect. An unknown key is one, so a field written here is read there."""
    text = render_document(document).decode("utf-8")
    try:
        book = parse_pack(text, video_grid_sizes=VIDEO_SIZES)
    except PackError as error:
        return [str(error)]
    return unexpected_warnings(book)


def _pack_problems(path: Path, document: dict, root: Path, narrative: bool) -> list[str]:
    """Every check of one finished pack: this project's own rules, then the shared parser."""
    problems = character_file_problems(document["assets"].get("characters", []), repo_root(root))
    problems += document_problems(document, narrative)
    problems += contract_problems(document)
    return [f"{path.name}: {problem}" for problem in problems]


@dataclass
class CaseResult:
    number: int
    path: Path
    document: dict | None  # None when the case is held
    pictures: list[tuple[Path, bytes]]
    problems: list[str]


def _case_packs(
    document: dict,
    marks: dict[int, tuple[CaseNotes, bytes]],
    pack_folder: Path,
    root: Path,
    config: Config,
    slug: str,
    narrative: bool = False,
) -> tuple[list[CaseResult], list[str]]:
    """Each video case judged on its own, and the files removed. Writes no file. A case that
    fails a check has `problems` and no document. A case whose picture is not approved loses its
    earlier files, as a withdrawn approval must not stay on disk to be handed over. A missing or
    failing cold open sheet holds only that case (ADR 0043)."""
    videos = [number for number, (notes, _) in sorted(marks.items()) if notes.use == VIDEO]
    book_only = sum(notes.use == BOOK_ONLY for notes, _ in marks.values())
    results: list[CaseResult] = []
    drawn: dict[str, bytes] = {}
    unapproved: set[int] = set()
    records = video_folder(root, slug)
    with tempfile.TemporaryDirectory(prefix="puzzlebook-video-") as scratch:
        for number in videos:
            notes, raw = marks[number]
            path = pack_folder / f"case-{number:03}.json"
            case = case_document(document, number, notes.filled(), book_only)
            case["export"] = document["export"] | {"notes_sha256": hashlib.sha256(raw).hexdigest()}
            if found := _approve_case_art(case, records):
                unapproved.add(number)
                results.append(CaseResult(number, path, None, [], found))
                continue
            pictures: list[tuple[Path, bytes]] = []
            try:
                value = case["story"]["cases"][0]["value"]
                sheet = load_sheet(sheet_path(root, slug, number), value, number)
                # The saved prologue is the book's page. The sheet carries it to the video side,
                # and the pack format has no key for it. A new dict: `value` is shared.
                case["story"]["cases"][0]["value"] = {
                    key: item for key, item in value.items() if key != "prologue"
                }
                pictures.append((pack_folder / pack_name(number), sheet))
                for entry in case["assets"]["case_art"]:
                    name = f"case-{number:03}.png"
                    png = Path(scratch) / name
                    render_picture(repo_root(root) / entry["path"], png, config)
                    shown = pack_path(pack_folder / name, root, pack_folder)
                    entry["png"] = _asset(shown, png, entry["licence"])
                    pictures.append((pack_folder / name, png.read_bytes()))
                pictures += _background(case, number, pack_folder, root, records, config, scratch)
                pictures += _figure_sheets(
                    case, number, notes, pack_folder, root, config, scratch, drawn
                )
                problems = _pack_problems(path, case, root, narrative)
            except ValueError as error:  # a sheet, a rig, the kit or Edge fails: this case only
                problems = [f"{path.name}: {error}"]
            results.append(CaseResult(number, path, None if problems else case, pictures, problems))
    removed = []
    if unapproved:
        removed = _remove_case_files(pack_folder, lambda _, number: number in unapproved)
    return results, removed


@dataclass(frozen=True)
class VideoPacks:
    written: list[tuple[Path, dict]]  # each new pack file and its document
    cover_cause: str | None  # why a published book's stale cover was accepted (ADR 0034)
    book_only: list[int]  # cases that got no pack
    made: list[int]  # cases whose video exists: their files were kept as they were (ADR 0044)
    removed: list[str]  # case files of an earlier run that no longer belong
    old_pack: Path | None  # a whole-book pack a case book no longer writes
    no_background: list[int]  # video cases whose pack has no background (ADR 0042)
    held: dict[int, list[str]]  # video cases that failed a check, with the reasons (ADR 0005)
    changed: list[Path]  # files whose bytes differ from the last run


def _index_bytes(held: list[int]) -> bytes:
    return render_document({"format_version": INDEX_FORMAT, "held_cases": sorted(held)})


def _check_the_book(
    fresh: list[tuple[Path, dict]], held: list[int], pack_folder: Path, index: bytes
) -> None:
    """Read the whole folder as the video project will, before any file is written. A held case
    brings its older pack as it is on disk."""
    texts = {
        f"video_pack/{path.name}": render_document(document).decode("utf-8")
        for path, document in fresh
    }
    for number in held:
        older = pack_folder / f"case-{number:03}.json"
        if older.is_file():
            texts[f"video_pack/{older.name}"] = older.read_text(encoding="utf-8")
    texts[f"video_pack/{INDEX_NAME}"] = index.decode("utf-8")
    try:
        parse_book_files(texts, video_grid_sizes=VIDEO_SIZES)
    except PackError as error:
        raise ValueError(f"The packs together fail the shared parser: {error}") from error


def write_video_pack(
    session: Session,
    book: Book,
    config: Config,
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen],
    folder: Path,
    root: Path,
) -> VideoPacks:
    """Checks everything, then writes the pack or the case packs. Raises ValueError, and writes
    nothing, when the export is missing or out of date, a case mark is missing, or a fault holds
    for the whole book. A fault in one case holds only that case (`VideoPacks.held`).

    A published book whose cover alone changed since the export is accepted (ADR 0034). A book
    with no ASIN yet gets a pack with no Amazon link (ADR 0005); `release` refuses its video."""
    config = book_config(config, book)  # the book's trim and type scale (ADR 0035)
    state = export_state(session, book, folder, root)
    cover_cause = None
    if state != EXPORT_CURRENT:
        cover_cause = published_cover_cause(session, book, config, folder, root)
        if cover_cause is None:
            raise ValueError(
                f"The export in {folder} is {state}. Run `status` for the export command, "
                "then run video-pack again: the pack must match the files you upload."
            )
    event = latest_publish(session, book.id, config.kdp.quota.formats[0])
    data = book_spec(session, book, spec, rules, screens, config)
    printed = generate_puzzles(data, config)
    reader = PdfReader(folder / "interior.pdf")
    problems = pdf_problems(
        [page.extract_text() or "" for page in reader.pages], [p.data["grid"] for p in printed]
    )
    if problems:
        raise ValueError("interior.pdf and the rebuilt grids disagree: " + "; ".join(problems))
    story = _story_entry(session, book)
    pack_folder = folder / CASE_FOLDER if story else folder
    marks, removed = {}, []
    if story:
        # A case saved beyond the lists is not printed, so it is neither counted nor offered.
        printed_cases = len(data.story.mysteries)
        story["cases"] = [case for case in story["cases"] if case["position"] <= printed_cases]
        marks, removed = _case_marks(story["cases"], book.slug, root, pack_folder)
    pack = load_pack(book.story_pack).pack if book.story_pack else None
    book_info = {
        "slug": book.slug,
        "title": book.title,
        "theme": book.theme,
        "grid_size": book.grid_size,
        "difficulty": data.params["difficulty"],
        "seed": book.seed,
        "amazon_url": AMAZON_URL.format(asin=event.asin) if event and event.asin else None,
        "series_line": series_line(pack.character) if pack else None,
        # Counted from the built book, never from the plan.
        "puzzle_count": len(printed),
        "mystery_count": len(story["cases"]) if story else 0,
    }
    assets = collect_assets(
        book, data, folder, root, pack_folder, cover_changed=cover_cause is not None
    )
    document = build_document(data, config, book_info, printed, story, assets)
    document["export"] = export_hashes(folder)
    narrative = pack is not None and pack.narrative is not None
    held: dict[int, list[str]] = {}
    pictures: list[tuple[Path, bytes]] = []
    if story:
        results, gone = _case_packs(
            document, marks, pack_folder, root, config, book.slug, narrative
        )
        removed += gone
        written = [(item.path, item.document) for item in results if item.document is not None]
        held = {item.number: item.problems for item in results if item.document is None}
        pictures = [picture for item in results if item.document for picture in item.pictures]
        if not written:
            reasons = " | ".join(line for lines in held.values() for line in lines)
            raise ValueError("No case pack passes its checks, so nothing is written: " + reasons)
    else:
        path = folder / FILE_NAME
        found = _pack_problems(path, document, root, narrative)
        if found:
            raise ValueError("The video pack fails its checks: " + "; ".join(found))
        written = [(path, document)]

    made = sorted(number for number, (notes, _) in marks.items() if notes.use == MADE)
    index = _index_bytes([*held, *made])
    if story:
        _check_the_book(written, [*held, *made], pack_folder, index)
    pack_folder.mkdir(exist_ok=True)
    files = [*pictures, *((path, render_document(item)) for path, item in written)]
    if story:
        files.append((pack_folder / INDEX_NAME, index))
    changed = [path for path, content in files if _write(path, content)]
    if story:
        kept = {path.name for path, _ in files}
        # The earlier files of a held case stay: its older pack is what the video side keeps.
        removed += _remove_case_files(
            pack_folder,
            lambda name, number: name not in kept and number not in made and number not in held,
        )
    old = folder / FILE_NAME
    book_only = sorted(number for number, (notes, _) in marks.items() if notes.use == BOOK_ONLY)
    no_background = [
        pack_document["case"]["number"]
        for _, pack_document in written
        if story and "backgrounds" not in pack_document["assets"]
    ]
    old_pack = old if story and old.is_file() else None
    return VideoPacks(
        written, cover_cause, book_only, made, removed, old_pack, no_background, held, changed
    )
