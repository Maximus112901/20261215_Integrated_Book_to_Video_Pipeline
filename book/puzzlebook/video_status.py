"""Whether the written video packs still match what they describe (ADR 0038).

A pack is read back from disk, so it is untrusted: anything unreadable counts as out of date.
"""

import json
import tomllib
from pathlib import Path

from sqlmodel import Session

from puzzlebook.case_notes import BOOK_ONLY, MADE, VIDEO, notes_path
from puzzlebook.cold_open import pack_name, sheet_path
from puzzlebook.compliance.publishing import latest_publish
from puzzlebook.config import Config
from puzzlebook.core.models import Book
from puzzlebook.design.character import series_line
from puzzlebook.design.kit import KIT_NAME, load_kit, suspect, suspect_asset
from puzzlebook.design.rig import RIGS_DIR
from puzzlebook.design.video_art import approval_problem, load_background, video_folder
from puzzlebook.story import load_pack
from puzzlebook.video_pack import (
    AMAZON_URL,
    CASE_FILE_NAME,
    CASE_FOLDER,
    FILE_NAME,
    character_assets,
    companion_problem,
    export_hashes,
    format_version_of,
    sha256_of,
)


def _mark(notes: Path) -> str | None:
    try:
        return tomllib.loads(notes.read_text(encoding="utf-8-sig")).get("use")
    except (OSError, ValueError):
        return None


def _figures_are_current(recorded: list[dict], story_pack: str | None) -> bool:
    """Whether each figure still matches its rig, the kit and the pose and expression files."""
    entries = [{key: value for key, value in entry.items() if key != "sheet"} for entry in recorded]
    suspects = [entry for entry in entries if entry["role"] == "suspect"]
    fresh = character_assets(story_pack) or []
    if suspects:
        # The part paths say which kit: assets/rigs/<kit>/<figure>/<file>.
        name = suspects[0]["parts"][0]["path"].split("/")[2]
        if name not in (KIT_NAME, f"{KIT_NAME}-1893"):
            return False
        kit = load_kit(RIGS_DIR / name)
        fresh += [
            suspect_asset(kit, number, entry["name"], suspect(kit, **entry["kit"]), name)
            for number, entry in enumerate(suspects, 1)
        ]
    return entries == json.loads(json.dumps(fresh))


def _is_current(
    path: Path, folder: Path, link: str | None, line: str | None, story_pack: str | None
) -> bool:
    """The parts every pack shares: the export, the cover, the link, the series line and the
    figures."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        recorded = dict(document["export"])
        recorded.pop("notes_sha256", None)
        return (
            document["format_version"] == format_version_of(document.get("story"))
            and recorded == export_hashes(folder)
            and document["assets"]["cover_pdf"]["sha256"] == sha256_of(folder / "cover.pdf")
            and document["book"]["amazon_url"] == link
            and document["book"]["series_line"] == line
            and _figures_are_current(document["assets"].get("characters", []), story_pack)
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _case_is_current(path: Path, notes: Path, book_only: int, records: Path) -> bool:
    """What only a case pack has: its notes, the count of book_only cases, its picture, that
    picture's video approval and its background."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        assets = document["assets"]
        background = load_background(records, document["case"]["number"])
        recorded = assets.get("backgrounds", [])
        pictures = path.with_name(f"{path.stem}-background.png")
        return (
            document["export"]["notes_sha256"] == sha256_of(notes)
            and [entry["sha256"] for entry in recorded] == ([background[1]] if background else [])
            and all(entry["png"]["sha256"] == sha256_of(pictures) for entry in recorded)
            and not any(
                approval_problem(records, Path(entry["path"]).name, entry["sha256"])
                for entry in assets["case_art"]
            )
            and document["case"]["book_only_remaining"] == book_only
            and all(
                entry["png"]["sha256"] == sha256_of(path.with_suffix(".png"))
                for entry in document["assets"]["case_art"]
            )
            and all(
                entry["sheet"]["sha256"]
                == sha256_of(path.with_name(f"{path.stem}-{entry['id']}.png"))
                for entry in document["assets"].get("characters", [])
                if "sheet" in entry
            )
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _held_cases(index: Path) -> list[int]:
    """The cases that the last `video-pack` run held, from its index. Unreadable counts as none."""
    try:
        held = json.loads(index.read_text(encoding="utf-8"))["held_cases"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [number for number in held if isinstance(number, int)]


def _sheet_is_current(copy: Path, source: Path) -> bool:
    """The pack's cold open sheet is still the approved sheet, byte for byte (ADR 0043)."""
    try:
        return copy.read_bytes() == source.read_bytes()
    except OSError:
        return False


def pack_status(
    session: Session, book: Book, config: Config, folder: Path, root: Path
) -> str | None:
    """The line `status` prints about written packs, or None when there are none."""
    case_packs = {
        int(match.group(1)): path
        for path in sorted((folder / CASE_FOLDER).glob("case-*.json"))
        if (match := CASE_FILE_NAME.fullmatch(path.name))
    }
    book_pack = folder / FILE_NAME
    if not case_packs and not book_pack.is_file():
        return None
    event = latest_publish(session, book.id, config.kdp.quota.formats[0])
    link = AMAZON_URL.format(asin=event.asin) if event and event.asin else None
    try:
        line = series_line(load_pack(book.story_pack).pack.character) if book.story_pack else None
    except ValueError:  # a pack or series file that no longer loads
        line = None

    missing, made, note = [], [], ""
    if case_packs:
        # video-pack no longer writes the whole-book file, so a rerun cannot fix it.
        note = f"; delete the older {FILE_NAME}" if book_pack.is_file() else ""
        notes_folder = notes_path(root, book.slug, 1).parent
        marks = {
            int(path.stem.removeprefix("case-")): _mark(path)
            for path in notes_folder.glob("case-*.toml")
            if path.stem.removeprefix("case-").isdigit()
        }
        book_only = sum(mark == BOOK_ONLY for mark in marks.values())
        try:
            wrong_dog = companion_problem(book, root) is not None
        except ValueError:  # a rig or pack that no longer loads
            wrong_dog = True
        # A made case's pack is what its video used, so it is kept as it is (ADR 0044).
        made = [number for number, mark in sorted(marks.items()) if mark == MADE]
        stale = [
            path.name
            for number, path in case_packs.items()
            if number not in made
            and (
                wrong_dog
                or marks.get(number) != VIDEO
                or not _is_current(path, folder, link, line, book.story_pack)
                or not _case_is_current(
                    path,
                    notes_path(root, book.slug, number),
                    book_only,
                    video_folder(root, book.slug),
                )
                or not _sheet_is_current(
                    path.with_name(pack_name(number)), sheet_path(root, book.slug, number)
                )
            )
        ]
        missing = [
            f"case-{number:03}.json"
            for number, mark in sorted(marks.items())
            if mark == VIDEO and number not in case_packs
        ]
    else:
        current = _is_current(book_pack, folder, link, line, book.story_pack)
        stale = [] if current else [FILE_NAME]
    problems = [f"out of date: {', '.join(stale)}"] if stale else []
    problems += [f"not written: {', '.join(missing)}"] if missing else []
    # A case that failed a check at the last run keeps its older pack or has none. Say so, or the
    # owner may film the old words (ADR 0005). Run video-pack again to see why.
    held = (
        [
            f"case {number}"
            for number in _held_cases(folder / CASE_FOLDER / "index.json")
            if marks.get(number) == VIDEO
        ]
        if case_packs
        else []
    )
    problems += [f"held back at the last run: {', '.join(held)}"] if held else []
    if made:
        note = f"; kept as made: case {', '.join(map(str, made))}{note}"
    if not problems:
        return f"Video pack: current ({len(case_packs) or 1} file(s)){note}"
    return f"Video pack: {'; '.join(problems)} (run video-pack again){note}"
