"""Where a book is on the path from niche to upload, and the one command that moves it on.

`status` prints this; an agent reads the `Stage:` and `Next:` lines instead of working it out. It
only reads: the database and the export folder are never written (ARCHITECTURE section 8).
"""

from dataclasses import dataclass
from pathlib import Path

from sqlmodel import Session

from puzzlebook.compliance import PublishState, publish_state
from puzzlebook.config import Config
from puzzlebook.content import (
    latest_brief,
    saved_case_scenes,
    saved_cases,
    saved_illustrations,
    saved_items,
    suggested_names,
)
from puzzlebook.core.books import book_config, book_fill
from puzzlebook.core.models import Book, ResearchBrief
from puzzlebook.design import DesignError, drawn_pictures
from puzzlebook.export import (
    EXPORT_FILES,
    cover_change,
    design_name,
    interior_art_record,
    read_book_json,
    saved_listing_inputs,
    story_record,
    unused_interior_art,
)
from puzzlebook.story import load_pack

# Export state, as `status` prints it.
EXPORT_NONE = "none yet"
EXPORT_STALE = "out of date"
EXPORT_CURRENT = "current"


@dataclass(frozen=True)
class BookStage:
    name: str
    next_step: str
    export: str  # EXPORT_NONE, EXPORT_STALE or EXPORT_CURRENT
    fill: dict
    ready_names: list[str]
    names_needed: int
    brief: ResearchBrief | None
    publish: PublishState
    # (saved, needed) for a story book: the finale plus its mysteries (ADR 0019); None otherwise.
    cases: tuple[int, int] | None = None
    cover_cause: str | None = None  # why the cover makes the export out of date
    note: str | None = None  # worth saying, but changes neither the stage nor the export state
    case_pictures: str | None = None  # likewise; only a book whose mysteries have openings


def _quote(text: str) -> str:
    # PowerShell double quotes; a backtick escapes an inner quote.
    return '"' + text.replace('"', '`"') + '"'


def _exported_data(folder: Path) -> dict | None:
    """The saved book.json when all six files are there; anything unreadable counts as no export."""
    if not all((folder / name).is_file() for name in EXPORT_FILES):
        return None
    return read_book_json(folder)


def _export_is_current(data: dict, session: Session, book: Book, root: Path) -> bool:
    saved = [
        {"position": item.position, "subtheme": item.subtheme, "words": item.value}
        for item in saved_items(session, book.id)
    ]
    recorded_book = data.get("book")
    pages = recorded_book.get("page_count") if isinstance(recorded_book, dict) else None
    # Title and author are printed on the cover and in the listing, so a change makes it stale.
    same_names = isinstance(recorded_book, dict) and (
        recorded_book.get("title"),
        recorded_book.get("author"),
    ) == (book.title, book.author)
    # A story book also compares its pack and cases; the printed total is derived, so left out.
    recorded_story = data.get("story")
    if isinstance(recorded_story, dict):
        recorded_story = {
            key: value for key, value in recorded_story.items() if key != "printed_pages"
        }
    try:
        current_story = story_record(session, book)
    except ValueError:  # a pack that no longer loads cannot match anything exported
        return False
    if not (
        data.get("lists") == saved
        and pages == book.page_count
        and same_names
        and recorded_story == current_story
    ):
        return False
    # An export from before ADR 0024 has no entry, which matches a book that has not opted in.
    try:
        return data.get("interior_art") == interior_art_record(session, book, root)
    except (OSError, ValueError):  # art that no longer loads cannot match anything exported
        return False


def _art_problem(session: Session, book: Book, root: Path) -> str | None:
    """Why the interior art does not load, on one line; None when it loads."""
    try:
        interior_art_record(session, book, root)
    except (DesignError, OSError) as error:
        return " ".join(str(error).split())
    except ValueError:  # the story, not the art; the export comparison covers it
        return None
    return None


def _unused_art_note(session: Session, book: Book, root: Path) -> str | None:
    try:
        tags = unused_interior_art(session, book, root)
    except ValueError:  # the story does not load yet, so what it calls for is unknown
        return None
    if not tags:
        return None
    return (
        f"pack {book.story_pack} has tag art for {len(tags)} of this book's tags; "
        "this book has not opted in"
    )


def _case_pictures(session: Session, book: Book, capacity: int, root: Path) -> str | None:
    if not book.story_pack:
        return None
    try:
        pack = load_pack(book.story_pack).pack
    except ValueError:  # the stage already says the pack is unusable
        return None
    if pack.narrative is None:
        return None
    mysteries = capacity // pack.puzzles_per_mystery
    numbers = set(range(1, mysteries + 1))
    cases, scenes = drawn_pictures(root, book.slug)
    phrases = len(saved_illustrations(session, book.id))
    line = f"{phrases} of {mysteries} phrases saved, {len(cases & numbers)} drawn"
    if pack.character:
        described = len(saved_case_scenes(session, book.id))
        line += f"; scenes: {described} of {mysteries} described, {len(scenes & numbers)} drawn"
    return line


def _cover_flags(slug: str, cover: dict) -> str | None:
    """The cover flags that rebuild the saved cover, or None when the entry is not usable.

    A format 1 file has no `renderer`: it was made by the ReportLab cover. The entry is read back
    from disk, so every field is checked, and the design is only ever named by a plain folder name.
    """
    renderer = cover.get("renderer", "reportlab")
    template, palette = cover.get("template"), cover.get("palette")
    design, writer = cover.get("design"), cover.get("writer")
    if renderer == "reportlab":
        if isinstance(template, str) and isinstance(palette, str):
            return f"--renderer reportlab --template {template} --palette {palette}"
        return None
    if renderer != "edge" or not (writer is None or isinstance(writer, str)):
        return None
    flags = []
    if design is not None and design_name(cover) is None:
        return None  # a path or anything odd is never copied into a command
    if isinstance(design, str):
        # designs/<slug> is found by itself; another folder name has to be given.
        flags.append("" if design == slug else f"--design assets/books/{design}")
    elif isinstance(template, str) and isinstance(palette, str):
        flags.append(f"--template {template} --palette {palette}")
    else:
        return None
    if writer:
        flags.append(f"--chatbot {_quote(writer)}")
    return " ".join(flag for flag in flags if flag)


def _export_command(slug: str, data: dict | None) -> str:
    """Fill the command from the last export when there is one, else show the blanks to fill."""
    cover = data.get("cover") if data else None
    flags = _cover_flags(slug, cover) if isinstance(cover, dict) else None
    inputs = saved_listing_inputs(data) if data else None
    if flags is not None and inputs is not None:
        parts = [
            f"export --book {slug} {flags}",
            f"--keyword {_quote(inputs.keyword)}",
            *(f"--related {_quote(word)}" for word in inputs.related),
            *(f"--backend {_quote(word)}" for word in inputs.backend),
        ]
        return " ".join(parts)
    return (
        f'export --book {slug} --template <template> --keyword "<keyword>" '
        '--related "<related 1>" --related "<related 2>" --chatbot "<who drew the cover>"'
    )


def export_state(session: Session, book: Book, folder: Path, root: Path) -> str:
    """EXPORT_NONE, EXPORT_STALE or EXPORT_CURRENT for the export in `folder`, on its own.

    `book_stage` only reports this once no earlier stage applies, so a book with lists still to
    fill shows none there. The rule is the one its published branch uses."""
    data = _exported_data(folder)
    if data is None:
        return EXPORT_NONE
    change = cover_change(data.get("cover"), root)
    current = change is None and _export_is_current(data, session, book, root)
    return EXPORT_CURRENT if current else EXPORT_STALE


def published_cover_cause(
    session: Session, book: Book, config: Config, folder: Path, root: Path
) -> str | None:
    """Why the cover alone makes a published book's export out of date; None in every other case.

    `video-pack` may then describe the published files (ADR 0034). A changed list, case, name or
    interior art returns None: the pack would describe a book that was never printed.
    """
    data = _exported_data(folder)
    if data is None or publish_state(session, book, config.kdp.quota).event is None:
        return None
    change = cover_change(data.get("cover"), root)
    if change is None or not _export_is_current(data, session, book, root):
        return None
    return change.cause


def book_stage(
    session: Session,
    book: Book,
    config: Config,
    solutions_per_page: int,
    folder: Path,
    root: Path,
) -> BookStage:
    """Checked in order; the first stage that applies wins. `folder` is the book's export folder,
    `root` the folder holding designs/ (as for `export_book`)."""
    config = book_config(config, book)
    rules = config.content
    fill = book_fill(
        book.page_count, solutions_per_page, len(saved_items(session, book.id)), config
    )
    ready = suggested_names(session, book.id)
    names_needed = max(fill["missing"] - len(ready), 0)
    brief = latest_brief(session, book.id)
    publish = publish_state(session, book, config.kdp.quota)
    slug = book.slug

    cases: tuple[int, int] | None = None
    data = _exported_data(folder)
    change = cover_change(data.get("cover"), root) if data else None
    # A published book must not change on a rebuild, so it is never told to opt in.
    note = None if publish.event else _unused_art_note(session, book, root)
    pictures = _case_pictures(session, book, fill["capacity"], root)

    def stage(name: str, next_step: str, export: str = EXPORT_NONE) -> BookStage:
        cause = change.cause if change else None
        return BookStage(
            name,
            next_step,
            export,
            fill,
            ready,
            names_needed,
            brief,
            publish,
            cases,
            cause,
            note,
            pictures,
        )

    if publish.event is not None:
        export = EXPORT_NONE
        if data is not None:
            current = change is None and _export_is_current(data, session, book, root)
            export = EXPORT_CURRENT if current else EXPORT_STALE
        next_step = "none; published. Run mark-published again only to correct the record."
        problem = _art_problem(session, book, root)
        if problem:
            next_step += f" The interior art no longer loads: {problem}"
        return stage("published", next_step, export)
    if fill["missing"] > 0:
        if book.human_only:
            return stage(
                "lists needed",
                f"type-list --book {slug} --subtheme <name> --words <word1,word2,...>"
                " (human-only book)",
            )
        if brief is None:
            return stage(
                "brief missing",
                f"research, then research-brief --book {slug} --file <brief.json>"
                " --chatbot <writer>",
            )
        if not ready:
            count = min(names_needed, rules.max_names_per_prompt)
            return stage("names needed", f"subthemes-prompt --book {slug} --count {count}")
        batch = ready[: min(rules.max_lists_per_prompt, fill["missing"])]
        subthemes = " ".join(f"--subtheme {_quote(name)}" for name in batch)
        return stage("lists needed", f"prompt --book {slug} {subthemes}")

    if book.story_pack:
        try:
            per_mystery = load_pack(book.story_pack).pack.puzzles_per_mystery
        except ValueError as error:
            return stage("story pack unusable", f"fix the pack ({error}) or run set-story again")
        needed = fill["capacity"] // per_mystery + 1  # the mysteries, and the finale at part 0
        saved_parts = {item.position for item in saved_cases(session, book.id)}
        cases = (len(saved_parts), needed)
        # The finale comes first, because every mystery prompt carries its phrase.
        missing = next((part for part in range(needed) if part not in saved_parts), None)
        if missing is not None:
            return stage("cases needed", f"case-prompt --book {slug} --part {missing}")
        # All parts are saved: the book falls through to the export stages like any other.

    problem = _art_problem(session, book, root)
    if problem:  # export would refuse, so naming it as the next command would not help
        return stage(
            "interior art unusable",
            f"fix the interior art, then run status again: {problem}",
            EXPORT_NONE if data is None else EXPORT_STALE,
        )
    if data is None:
        return stage("ready to export", _export_command(slug, None))
    if change and not change.loads:
        return stage(
            "cover unusable",
            "fix the cover, or export with another --design or --template",
            EXPORT_STALE,
        )
    if change or not _export_is_current(data, session, book, root):
        return stage("ready to export", _export_command(slug, data), EXPORT_STALE)
    if publish.blocked:
        return stage(
            "blocked by the quota",
            f"wait until {publish.reset:%Y-%m-%d %H:%M} UTC for a free {publish.format} slot,"
            f" then upload and run mark-published --book {slug}",
            EXPORT_CURRENT,
        )
    return stage(
        "ready to upload",
        f"follow the upload checklist (serve), then mark-published --book {slug}",
        EXPORT_CURRENT,
    )
