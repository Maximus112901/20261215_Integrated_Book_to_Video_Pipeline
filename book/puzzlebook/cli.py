"""Command line entry. Calls the pipeline; holds no book logic itself."""

import argparse
import json
import sys
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path

from sqlmodel import Session, select

import puzzlebook.puzzles  # noqa: F401  (importing registers the puzzle plugins)
from puzzlebook.case_notes import MADE, VIDEO, load_notes, notes_path, write_notes
from puzzlebook.cold_open import load_sheet, sheet_path, write_sheets
from puzzlebook.compliance import (
    Match,
    PublishState,
    book_disclosure,
    publish_state,
    record_published,
    render_disclosure,
    similarity_warnings,
)
from puzzlebook.compliance.preflight import FAIL, preflight, record_previewer_approval
from puzzlebook.config import (
    DEFAULT_CONFIG_PATH,
    Config,
    ContentRules,
    ResearchRules,
    load_config,
)
from puzzlebook.content import (
    FINALE,
    Screen,
    book_prompt,
    book_spec,
    brief_reference,
    case_label,
    case_prompt,
    case_scene_jobs,
    case_scene_prompt,
    check_brief,
    check_case_reply,
    check_case_scene_reply,
    check_concept_reply,
    check_illustration_reply,
    check_listing_copy_reply,
    check_reply,
    check_snapshot_reply,
    check_subthemes,
    check_themes_reply,
    edit_list,
    illustration_prompt,
    latest_brief,
    listing_copy_prompt,
    load_screens,
    record_cover_design,
    render_subthemes_prompt,
    research_brief_prompt,
    research_concept_prompt,
    research_snapshot_prompt,
    research_themes_prompt,
    save_brief,
    save_case_reply,
    save_case_scene_reply,
    save_concept_reply,
    save_illustration_reply,
    save_listing_copy_reply,
    save_reply,
    save_subthemes,
    save_themes_reply,
    save_typed_list,
    saved_cases,
    saved_items,
    set_story_pack,
    used_names,
    words_at_limit,
)
from puzzlebook.content.real_names import load_real_names, real_names_path
from puzzlebook.core.books import (
    book_config,
    book_content_spec,
    create_book,
    link_niche,
    update_book_details,
)
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.cover_pdf import PALETTES, TEMPLATES, render_cover
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import POINTS_PER_INCH, effective_solutions_per_page, max_puzzles
from puzzlebook.core.models import Book, Niche
from puzzlebook.core.pdf import large_print_beat_problem
from puzzlebook.design import (
    CoverDesign,
    DesignError,
    EdgeError,
    InteriorArt,
    cover_fingerprint,
    load_character,
    load_template,
    render_html_cover,
    require_full_design,
    resolve_design,
    template_ids,
)
from puzzlebook.export import (
    EDGE,
    REPORTLAB,
    CoverChoice,
    build_book_interior,
    export_book,
    interior_art_for,
    saved_copy,
)
from puzzlebook.listing import (
    ListingInputs,
    build_listing,
    render_categories,
    render_listing_md,
    render_print_setup,
)
from puzzlebook.preview import CoverFlags, preview_book
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.research import (
    collect_themes,
    draw_pairs,
    find_niche,
    parents_of,
    ranked_combinations,
    ranked_rows,
    read_chart,
    read_search_page,
    render_report,
    save_snapshot,
    stored_snapshots,
    stored_theme_files,
)
from puzzlebook.research.concepts import (
    APPROVED,
    DROPPED,
    PUBLISHED,
    approved_concept,
    set_status,
    start_production,
    stored_concepts,
)
from puzzlebook.stage import book_stage
from puzzlebook.video_pack import VideoPacks, write_video_pack
from puzzlebook.video_status import pack_status

# Self-reported and unchecked (ADR 0013); the flag keeps its old name so saved commands still work.
# `video-pack` wrote some packs and held others (ADR 0005). Exit 1 means it wrote none.
HELD_STATUS = 3
WRITER_HELP = "Who wrote the reply: 'Claude Code (<model id>)' or a chatbot name, as you report it"


def _part(value: str) -> int:
    """`--part`: the finale is 0 or the word finale; a mystery is its number."""
    if value.lower() == "finale":
        return FINALE
    try:
        number = int(value)
    except ValueError:
        number = -1
    if number < 0:
        raise argparse.ArgumentTypeError("use 'finale' (or 0), or a mystery number such as 1")
    return number


def _cover_and_listing_flags(command: argparse.ArgumentParser, *, listing_required: bool) -> None:
    """The choices `export` takes; `preview` takes the same, and may leave the listing out."""
    command.add_argument(
        "--renderer",
        choices=(EDGE, REPORTLAB),
        default=EDGE,
        help="edge: the HTML cover, with designs/<slug> when it holds a design (default); "
        "reportlab: the type-only fallback",
    )
    # Not argparse `choices`: the valid ids depend on the renderer, so export checks them.
    command.add_argument(
        "--template", help=f"edge: {', '.join(template_ids())}; reportlab: {', '.join(TEMPLATES)}"
    )
    command.add_argument("--palette", choices=sorted(PALETTES), default="navy")
    command.add_argument("--design", type=Path, help="Design folder (ADR 0020), edge only")
    command.add_argument("--chatbot", help=WRITER_HELP + " (the cover template; edge only)")
    command.add_argument("--keyword", required=listing_required)
    command.add_argument(
        "--related", action="append", required=listing_required, help="Give it twice"
    )
    command.add_argument("--backend", action="append", default=[])
    command.add_argument("--audience", default="for Adults", help="Subtitle audience; '' for none")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="puzzlebook")
    parser.add_argument("--db", type=Path, help="SQLite file; defaults to [storage] in config.toml")
    commands = parser.add_subparsers(dest="command", required=True)

    serve = commands.add_parser("serve", help="Start the local web page (127.0.0.1 only)")
    serve.add_argument("--port", type=int, default=8000)
    serve.add_argument("--out", type=Path, help="Export folder; defaults to out/")

    character = commands.add_parser(
        "check-character", help="Run the licence gate over a series character's folder (ADR 0029)"
    )
    character.add_argument("--id", required=True, help="Folder in assets/characters/")

    new = commands.add_parser("new-book", help="Create a book to hold word lists")
    new.add_argument("--slug", required=True)
    new.add_argument("--title", required=True)
    new.add_argument("--author", required=True)
    new.add_argument("--theme", required=True)
    new.add_argument("--seed", type=int, required=True)
    new.add_argument("--puzzles", type=int, default=60, help="Target puzzle count; sets the pages")
    new.add_argument("--size", type=int, default=15, help="Grid size")
    new.add_argument("--human-only", action="store_true", help="No prompts, no pasted replies")
    new.add_argument("--niche", help="A keyword already stored by `research import`")
    new.add_argument(
        "--concept", help="Id of an approved concept (needed for a book in your own database)"
    )
    new.add_argument("--trim", help="A trim key from config.toml [layout.trims], e.g. 8.5x11")
    new.add_argument(
        "--large-print",
        action="store_true",
        help="Large print edition (ADR 0035): its own trim, 16 pt type floor, one solution a page",
    )

    research = commands.add_parser(
        "research", help="Niche research: claude.ai prompts, snapshots and pairs (ADR 0014, 0039)"
    )
    research_steps = research.add_subparsers(dest="research_command", required=True)
    prompt = research_steps.add_parser(
        "prompt", help="Print a fixed prompt to run in claude.ai by hand (ADR 0039)"
    )
    kinds = prompt.add_subparsers(dest="prompt_kind", required=True)
    brief_kind = kinds.add_parser("brief", help="A book's vocabulary brief")
    brief_kind.add_argument("--book", required=True)
    kinds.add_parser("snapshot", help="Read screenshots of one search keyword").add_argument(
        "--keyword", required=True
    )
    kinds.add_parser("themes", help="Read screenshots of the book charts")
    kinds.add_parser("concept", help="Research one book concept").add_argument(
        "--niche", required=True
    )
    concept = research_steps.add_parser(
        "concept", help="Store a book concept from claude.ai, set its status, or list them"
    )
    action = concept.add_mutually_exclusive_group()
    action.add_argument("--file", help="Reply file, or - for stdin")
    action.add_argument(
        "--status", choices=(APPROVED, PUBLISHED, DROPPED), help="New status of --id"
    )
    concept.add_argument("--id", help="Concept id (with --status)")
    concept.add_argument("--chatbot", help="Who wrote the reply (needed to save)")
    concept.add_argument("--check", action="store_true", help="Check only, save nothing")
    concept.add_argument("--folder", type=Path, help="Research folder; defaults to research")
    themes = research_steps.add_parser(
        "themes", help="Check a themes reply from claude.ai and store it"
    )
    themes.add_argument("--file", required=True, help="Reply file, or - for stdin")
    themes.add_argument("--chatbot", help="Who wrote the reply (needed to save)")
    themes.add_argument("--check", action="store_true", help="Check only, save nothing")
    themes.add_argument("--folder", type=Path, help="Research folder; defaults to research")
    pairs = research_steps.add_parser(
        "pairs", help="Draw niche pairs never drawn before and add them to pairs.md"
    )
    pairs.add_argument("--count", type=int, help="Defaults to research.pair_draw_count")
    pairs.add_argument("--seed", type=int, help="Defaults to today's date as YYYYMMDD")
    pairs.add_argument("--folder", type=Path, help="Research folder; defaults to research")
    snapshot = research_steps.add_parser(
        "import", help="Check a snapshot JSON file and store it; a repeat keyword replaces it"
    )
    snapshot.add_argument("--file", required=True, help="Snapshot JSON file, or - for stdin")
    snapshot.add_argument("--check", action="store_true", help="Check only, save nothing")
    report = research_steps.add_parser("report", help="Rank the stored niches; writes report.md")
    report.add_argument("--out", type=Path, help="Folder; defaults to out/research")
    charts = research_steps.add_parser(
        "charts", help="Print the top of saved Best Sellers and New Releases pages (ADR 0022)"
    )
    charts.add_argument("--folder", type=Path, required=True, help="Folder of saved pages")
    search = research_steps.add_parser(
        "search", help="Draft a snapshot file from a saved search results page (ADR 0022)"
    )
    search.add_argument("--page", type=Path, required=True, help="Saved search results page")
    search.add_argument("--out", type=Path, required=True, help="Draft snapshot JSON to write")
    search.add_argument("--keyword", help="Defaults to the search words in the page title")
    search.add_argument(
        "--captured", type=date.fromisoformat, help="YYYY-MM-DD; defaults to the file's date"
    )

    def book_command(
        name: str,
        help_text: str,
        *,
        subthemes: bool = False,
        reply: bool = False,
        count: bool = False,
        quiet: bool = False,
        part: bool = False,
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--book", required=True, help="Book slug")
        if subthemes:
            command.add_argument("--subtheme", action="append", required=True, dest="subthemes")
        if count:
            command.add_argument("--count", type=int, required=True, help="Most names to ask for")
        if part:
            command.add_argument(
                "--part", type=_part, required=True, help="finale, or a mystery 1..n"
            )
        if reply:
            command.add_argument("--file", required=True, help="Reply file, or - for stdin")
        if quiet:
            # Hides what a success repeats back; problems and skipped words always print.
            command.add_argument("--quiet", action="store_true", help="Short result, for an agent")
        return command

    status = book_command("status", "Show the book's stage and the one command that comes next")
    status.add_argument("--out", type=Path, help="Export folder to check; defaults to out/<slug>")
    checks = book_command("preflight", "Check the export before you upload it (warns only)")
    checks.add_argument("--out", type=Path, help="Export folder to check; defaults to out/<slug>")
    approved = book_command(
        "previewer-approved",
        "Owner only: record that KDP's Print Previewer passed the exported files",
    )
    approved.add_argument(
        "--out", type=Path, help="Export folder that was checked; defaults to out/<slug>"
    )
    brief = book_command(
        "research-brief",
        "Show the research brief, or check and save one from a JSON file (ADR 0013, 0016)",
        quiet=True,
    )
    brief.add_argument("--file", help="Brief JSON file, or - for stdin; leave out to show")
    brief.add_argument("--chatbot", help=WRITER_HELP + " (needed with --file)")
    brief.add_argument("--check", action="store_true", help="With --file: check only, save nothing")
    book_command("prompt", "Print a prompt for Claude Code or a chatbot", subthemes=True)
    book_command(
        "check-reply",
        "Dry run: check a reply, save nothing",
        subthemes=True,
        reply=True,
        quiet=True,
    )
    save = book_command(
        "save-reply", "Save a reply (file or pasted)", subthemes=True, reply=True, quiet=True
    )
    save.add_argument("--chatbot", required=True, help=WRITER_HELP)
    book_command("subthemes-prompt", "Print a prompt asking for sub-theme names", count=True)
    book_command(
        "check-subthemes",
        "Dry run: check a reply of sub-theme names, save nothing",
        count=True,
        reply=True,
        quiet=True,
    )
    names = book_command(
        "save-subthemes",
        "Save the sub-theme names from a reply",
        count=True,
        reply=True,
        quiet=True,
    )
    names.add_argument("--chatbot", required=True, help=WRITER_HELP)
    names.add_argument(
        "--name",
        action="append",
        dest="names",
        help="Keep only these names; default: all that pass",
    )
    story = book_command("set-story", "Give the book a story pack, such as cruise.v1 (ADR 0019)")
    story.add_argument("--pack", required=True, help="Pack id, a file in puzzlebook/stories/")
    book_command("case-prompt", "Print the prompt for the finale or one mystery", part=True)
    check_cases = book_command(
        "check-cases",
        "Dry run: check a case reply, save nothing",
        part=True,
        reply=True,
    )
    cases = book_command(
        "save-cases",
        "Save a case reply (file or pasted)",
        part=True,
        reply=True,
    )
    cases.add_argument("--chatbot", required=True, help=WRITER_HELP)
    for case_command in (check_cases, cases):
        case_command.add_argument(
            "--revise",
            action="store_true",
            help="Save a part that is already saved as a new revision (ADR 0037)",
        )
    book_command("listing-prompt", "Print the prompt for the listing headline and hook")
    book_command(
        "check-listing-copy",
        "Dry run: check a reply of listing headline and hook, save nothing",
        reply=True,
    )
    listing_copy = book_command(
        "save-listing-copy",
        "Save the listing headline and hook from a reply (file or pasted)",
        reply=True,
    )
    listing_copy.add_argument("--chatbot", required=True, help=WRITER_HELP)
    book_command("illustration-prompt", "Print the prompt for the case picture objects")
    book_command(
        "check-illustrations",
        "Dry run: check a reply of case picture objects, save nothing",
        reply=True,
    )
    pictures = book_command(
        "save-illustrations",
        "Save the case picture objects from a reply (file or pasted)",
        reply=True,
    )
    pictures.add_argument("--chatbot", required=True, help=WRITER_HELP)
    book_command("scene-prompt", "Print the prompt for the case scene descriptions (ADR 0029)")
    book_command(
        "check-scenes", "Dry run: check a reply of scene descriptions, save nothing", reply=True
    )
    scenes = book_command(
        "save-scenes",
        "Save the scene descriptions from a reply (file or pasted); a later reply corrects",
        reply=True,
    )
    scenes.add_argument("--chatbot", required=True, help=WRITER_HELP)
    jobs = book_command(
        "scene-jobs", "Print image jobs for the saved scene descriptions; calls no model"
    )
    jobs.add_argument("--first-seed", type=int, required=True, help="Seed of the first job")
    jobs.add_argument("--seeds", type=int, default=4, help="Images for each mystery (default 4)")
    details = book_command(
        "set-book", "Change a book's title, author or linked niche (until it is submitted)"
    )
    details.add_argument("--title")
    details.add_argument("--author")
    details.add_argument("--niche", help="A keyword already stored by `research import`")
    typed = book_command("type-list", "Save a list you typed by hand")
    typed.add_argument("--subtheme", required=True)
    edit = book_command("edit-list", "Replace a saved list")
    edit.add_argument("--position", type=int, required=True)
    for command in (typed, edit):
        command.add_argument("--words", required=True, help="Comma-separated")
    book_command("disclosure", "Show the KDP AI-disclosure answers")
    build = book_command("build", "Build interior.pdf from the saved word lists")
    build.add_argument("--out", type=Path, help="Folder; defaults to out/<slug>")
    book_command("cover-size", "Show spine width and full-wrap cover size")
    cover = book_command("cover", "Build cover.pdf (type-only template)")
    cover.add_argument("--template", choices=TEMPLATES, required=True)
    cover.add_argument("--palette", choices=sorted(PALETTES), default="navy")
    cover.add_argument("--subtitle")
    cover.add_argument("--out", type=Path, help="Folder; defaults to out/<slug>")
    html_cover = book_command(
        "html-cover", "Build cover.pdf from an HTML template with Edge (ADR 0015)"
    )
    html_cover.add_argument("--template", choices=template_ids())
    html_cover.add_argument("--palette", choices=sorted(PALETTES), default="navy")
    html_cover.add_argument(
        "--design",
        type=Path,
        help="Design folder (ADR 0020); defaults to designs/<slug> when that folder holds a design",
    )
    html_cover.add_argument("--subtitle")
    html_cover.add_argument("--chatbot", required=True, help=WRITER_HELP)
    html_cover.add_argument("--out", type=Path, help="Folder; defaults to out/<slug>")
    listing = book_command("listing", "Preview listing.md (prints; writes nothing)")
    listing.add_argument("--keyword", required=True, help="Main niche keyword, also in the title")
    listing.add_argument("--related", action="append", required=True, help="Give it twice")
    listing.add_argument("--backend", action="append", default=[], help="Backend keyword; up to 7")
    listing.add_argument("--audience", default="for Adults", help="Subtitle audience; '' for none")
    export = book_command("export", "Write all six files to out/<slug>/")
    preview = book_command(
        "preview",
        "Export a copy of the book into a new folder, with and without interior art",
    )
    preview.add_argument(
        "--to",
        type=Path,
        help="New or empty folder, under previews/ or outside the project; "
        "defaults to previews/<slug>/<UTC time>/",
    )
    preview.add_argument(
        "--pack-art",
        type=Path,
        help="Folder holding <pack id>/ art to try instead of the installed pack art",
    )
    preview.add_argument(
        "--case-art",
        type=Path,
        help="Folder with LICENCES.toml, case-<n>.svg, scene-<n>.svg and reference/ to try "
        "instead of the book's interior folder",
    )
    for command in (export, preview):
        _cover_and_listing_flags(command, listing_required=command is export)
    export.add_argument("--out", type=Path, help="Folder; defaults to out/<slug>")
    book_command(
        "case-notes",
        "Write the missing case notes files for you to fill, and show each case's mark (ADR 0038)",
    )
    book_command(
        "cold-open",
        "Write the missing cold open sheets of video cases for you to fill, and check each sheet "
        "(ADR 0043)",
    )
    video = book_command(
        "video-pack",
        "Write the video pack beside an up-to-date export. A case that fails a check is held and "
        "the others are written: exit 3 (ADR 0027, 0038, 0005)",
    )
    video.add_argument("--out", type=Path, help="Export folder; defaults to out/<slug>")
    published = book_command(
        "mark-published", "Record that you submitted the book to KDP; uses a weekly slot (ADR 0017)"
    )
    published.add_argument("--format", default="paperback", help="Book format; default paperback")
    published.add_argument(
        "--on",
        type=date.fromisoformat,
        help="UTC date you submitted it (YYYY-MM-DD); default today. Use it to back-fill",
    )
    published.add_argument("--asin", help="KDP's ASIN, once you have it; may be added later")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "check-character":  # reads one folder; no database, no config
        return _check_character(args.id)
    config = load_config()
    root = DEFAULT_CONFIG_PATH.parent
    # These two open the database themselves; `preview` only ever copies it.
    own_database = {"serve": _serve, "preview": _preview_command}.get(args.command)
    if own_database:
        try:
            return own_database(args, config, root)
        except ValueError as error:  # e.g. a database from another schema version
            print(f"Error: {error}", file=sys.stderr)
            return 1
    engine = open_db(args.db or root / config.storage.database)
    with Session(engine) as session:
        try:
            return _book_command(args, config, session)
        except ValueError as error:  # includes HumanOnlyBook; rule violations are shown, not hidden
            print(f"Error: {error}", file=sys.stderr)
            return 1


def _check_character(character_id: str) -> int:
    try:
        character = load_character(character_id)
    except DesignError as error:
        print(f"Problem: {error}", file=sys.stderr)
        return 1
    print(f"Character {character.spec.id}: {character.spec.description}")
    for line in character.licences:
        print(f"Licence: {line}")
    print(f"Folder hash: {character.folder_hash}")
    return 0


def _serve(args, config: Config, root: Path) -> int:
    import uvicorn  # only the web page needs it

    from puzzlebook.web.app import create_app

    app = create_app(config, args.db or root / config.storage.database, args.out or root / "out")
    # No --host option on purpose: the page can write to the book database, so it stays on this PC.
    uvicorn.run(app, host="127.0.0.1", port=args.port)
    return 0


def _read_reply(file: str) -> str:
    return sys.stdin.read() if file == "-" else Path(file).read_text(encoding="utf-8")


def _slot_line(state: PublishState) -> str:
    own = state.event
    if own is not None:
        asin = f", ASIN {own.asin}" if own.asin else ", no ASIN recorded"
        return f"Publish: submitted {own.published_on} ({state.format}{asin})"
    return (
        f"Publish: not submitted; {state.format} slots this week: {state.used} of {state.limit} "
        f"used, reset {state.reset:%Y-%m-%d %H:%M} UTC"
    )


def _print_similarity(session: Session, book: Book, config: Config) -> None:
    """A warning only (ADR 0018); it never changes an exit code."""
    matches = similarity_warnings(session, book, config.similarity)
    if not matches:
        print("Similarity: no submitted book is close")
    for match in matches:
        print(f"Similarity warning: {_match_text(match)}")


def _match_text(match: Match) -> str:
    reasons = []
    if match.same_theme:
        reasons.append("same theme")
    if match.words_close:
        reasons.append(
            f"{match.containment:.0%} of this book's words are in it, "
            f"{match.jaccard:.0%} resemblance"
        )
    return f"close to submitted book {match.slug} ({'; '.join(reasons)})"


def _niche_text(session: Session, book: Book) -> str:
    """The researched niche the book is linked to, and its parents if it is a combination."""
    niche = session.get(Niche, book.niche_id) if book.niche_id is not None else None
    if niche is None:
        return "not linked (set-book --niche, once the keyword is in `research report`)"
    pairs = parents_of(niche.keyword, stored_snapshots(session))
    if not pairs:
        return niche.keyword
    return f"{niche.keyword} (combination of " + "; or ".join(f"{a} + {b}" for a, b in pairs) + ")"


def _print_status(session: Session, book: Book, config: Config, folder: Path, root: Path) -> None:
    """The same numbers as the web page's gauge, then the stage and the one next command."""
    rules = config.content
    solutions_per_page = _solutions_per_page(config)
    stage = book_stage(session, book, config, solutions_per_page, folder, root)
    fill, brief = stage.fill, stage.brief
    print(f'Book {book.slug}: "{book.title}" (theme: {book.theme})')
    print(f"Niche: {_niche_text(session, book)}")
    print(f"Content: {'human-only, no prompts' if book.human_only else 'prompts allowed'}")
    layout = config.layout
    if book.trim or book.large_print:
        kind = "large print, " if book.large_print else ""
        print(f"Trim: {kind}{layout.trim_width_in:g} x {layout.trim_height_in:g} in")
    print(f"Pages: {book.page_count} planned, room for {fill['capacity']} puzzles")
    print(f"Lists saved: {fill['saved']} of {fill['capacity']} ({fill['missing']} missing)")
    print(
        f"Names stored, not yet used: {len(stage.ready_names)}; still needed: {stage.names_needed}"
    )
    print(
        f"Research brief: {len(brief.sources)} sources, {len(brief.vocabulary)} words, "
        f"read {brief.accessed_on}"
        if brief
        else "Research brief: missing (no prompt can be made without one)"
    )
    # Export refuses a book whose lists leave too many blank Notes pages (export.py).
    can_export = fill["saved"] > 0 and fill["notes_pages"] <= rules.max_notes_pages
    print(
        f"Blank Notes pages if built now: {fill['notes_pages']} (limit {rules.max_notes_pages}); "
        f"export {'would pass this check' if can_export else 'would be refused'}"
    )
    state = stage.publish
    print(_slot_line(state))
    cause = f" ({stage.cover_cause})" if stage.cover_cause else ""
    print(f"Export in {folder}: {stage.export}{cause}")
    if stage.note:
        print(f"Note: {stage.note}")
    if stage.case_pictures:
        print(f"Case pictures: {stage.case_pictures}")
    video = pack_status(session, book, config, folder, root)
    if video:
        print(video)
    _print_similarity(session, book, config)
    if fill["missing"] == 0 and state.blocked:
        # Export only writes local files; the limit bites when you submit on KDP.
        print(
            f"Blocked from submitting: no {state.format} slot until "
            f"{state.reset:%Y-%m-%d %H:%M} UTC. Export is still allowed."
        )
    if stage.cases is not None:
        print(f"Story pack: {book.story_pack}; cases saved: {stage.cases[0]} of {stage.cases[1]}")
    print(f"Stage: {stage.name}")
    print(f"Next: {stage.next_step}")


def _preflight_command(args, config: Config, book: Book, folder: Path, root: Path) -> int:
    if args.command == "previewer-approved":
        # The owner's word. A pipe or an agent shell has no terminal, so it cannot record it.
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise ValueError("previewer-approved needs an interactive terminal: run it yourself")
        answer = input(f"Did KDP's Print Previewer pass the files in {folder}? (yes/no) ")
        if answer.strip().lower() != "yes":
            print("Nothing recorded.")
            return 1
        path = record_previewer_approval(root, book.slug, folder, date.today())
        print(f"Recorded in {path}")
        return 0
    found = preflight(root, book.slug, folder, config)
    for check in found:
        print(f"{check.status:5} {check.name}: {check.detail}")
    return 1 if any(check.status == FAIL for check in found) else 0


def _print_video_packs(packs: VideoPacks, folder: Path, root: Path) -> None:
    if packs.cover_cause:
        print(
            f"Published book, {packs.cover_cause}: the pack describes the cover.pdf now in "
            f"{folder}, with no cover art and no cover licence. "
            "Confirm that it is the file you uploaded."
        )
    for path, document in packs.written:
        grids = sum(len(puzzle["grids"]) for puzzle in document["puzzles"])
        verb = "Wrote" if path in packs.changed else "Unchanged"
        print(f"{verb} {path} ({len(document['puzzles'])} puzzles, {grids} grids)")
        for skipped in document["skipped"]:
            print(f"Skipped {skipped['grid_id']}: no placement found")
    if not packs.written[0][1]["book"]["amazon_url"]:
        print(
            "The book has no ASIN yet, so the pack has no Amazon link. `release` refuses a video."
        )
    for number, reasons in sorted(packs.held.items()):
        print(f"HELD case {number}: no new pack. {' | '.join(reasons)}")
    if packs.no_background:
        print(f"No background in the pack of case(s) {', '.join(map(str, packs.no_background))}")
    if packs.book_only:
        print(f"No pack for book_only case(s) {', '.join(map(str, packs.book_only))}")
    if packs.made:
        print(f"Kept the packs of made case(s) {', '.join(map(str, packs.made))} as they were")
    if packs.removed:
        print(f"Removed files of an earlier run: {', '.join(packs.removed)}")
    if packs.old_pack:
        print(f"{packs.old_pack} is an older whole-book pack. Delete it; do not hand it over.")
    if not folder.resolve().is_relative_to(root.resolve()):
        print(
            "The folder is outside the project, so the paths of cover.pdf and the case PNG are "
            "relative to the pack. Other paths stay relative to the project folder."
        )


def _case_notes_command(session: Session, book: Book, root: Path) -> int:
    """Writes missing notes files, then says what each one still lacks (ADR 0038)."""
    cases = sorted(
        (case.position, case.value) for case in saved_cases(session, book.id) if case.position > 0
    )
    if not cases:
        raise ValueError(f"{book.slug} has no saved cases, so it takes no case notes")
    for path in write_notes(root, book.slug, cases):
        print(f"Wrote {path}")
    failed = False
    for number, value in cases:
        try:
            notes, _ = load_notes(notes_path(root, book.slug, number), value["suspects"])
        except ValueError as error:
            print(error)
            failed = True
            continue
        blanks = ", ".join(notes.blanks()) or "none"
        print(f"Case {number}: {notes.use or 'unmarked'}; blank: {blanks}")
    print(f"Fill the files in {notes_path(root, book.slug, 1).parent}, then run video-pack.")
    return 1 if failed else 0


def _cold_open_command(session: Session, book: Book, root: Path) -> int:
    """Writes the missing sheets of cases marked video, then checks their sheets (ADR 0043). A
    made case needs no sheet, so its sheet is not checked (ADR 0044)."""
    cases = sorted(
        (case.position, case.value) for case in saved_cases(session, book.id) if case.position > 0
    )
    if not cases:
        raise ValueError(f"{book.slug} has no saved cases, so it takes no cold open sheets")
    videos, made = [], []
    for number, value in cases:
        try:
            notes, _ = load_notes(notes_path(root, book.slug, number), value["suspects"])
        except ValueError as error:
            print(error)
            continue
        if notes.use == VIDEO:
            videos.append((number, value))
        elif notes.use == MADE:
            made.append(number)
    for path in write_sheets(root, book.slug, videos):
        print(f"Wrote {path}")
    failed = False
    for number, value in cases:
        path = sheet_path(root, book.slug, number)
        if number in made:
            print(f"Case {number}: made, so its sheet is not checked")
            continue
        if not path.exists():
            continue
        try:
            load_sheet(path, value, number)
            print(f"Case {number}: passes its checks")
        except ValueError as error:
            print(error)
            failed = True
    if not videos:
        print("No case is marked video in the case notes, so no sheet is needed yet.")
    return 1 if failed else 0


def _brief_command(
    args, session: Session, book: Book, rules: ContentRules, screens: list[Screen]
) -> int:
    """Show the stored brief for the owner's review, or check and save a new one (ADR 0016)."""
    if args.file is None:
        brief = latest_brief(session, book.id)
        if brief is None:
            print(f"No research brief for {book.slug}.")
            return 1
        print(f"Research brief for {book.slug} (read {brief.accessed_on}, by {brief.model}):")
        print("Queries:")
        for query in brief.queries:
            print(f"  {query}")
        print("Sources:")
        for source in brief.sources:
            print(f"  {source}")
        print(f"Vocabulary ({len(brief.vocabulary)}): {', '.join(brief.vocabulary)}")
        return 0
    raw = _read_reply(args.file)
    if args.check:
        _, problems = check_brief(book, raw, rules, screens)
        for problem in problems:
            print(f"Problem: {problem}")
        print("Checked: brief passes" if not problems else f"Checked: {len(problems)} problems")
        return 0 if not problems else 1
    if not args.chatbot:
        raise ValueError("--chatbot is needed to save a brief: say who wrote it")
    saved = save_brief(session, book, raw, args.chatbot, rules, screens)
    print(
        f"Saved brief: {len(saved.sources)} sources, {len(saved.vocabulary)} words. "
        f"Review it with: research-brief --book {book.slug}"
    )
    return 0


def _subthemes_command(
    args, session: Session, book: Book, rules: ContentRules, screens: list[Screen]
) -> int:
    """The sub-theme door (ADR 0012), same checks as the web page, one command per step."""
    if args.command == "subthemes-prompt":
        rendered = render_subthemes_prompt(
            book,
            args.count,
            used_names(session, book.id),
            rules,
            reference=brief_reference(session, book),
        )
        print(rendered.text)
        print(f"[template {rendered.template_id}]", file=sys.stderr)
        return 0
    raw = _read_reply(args.file)
    check = check_subthemes(session, book, args.count, raw, rules, screens)
    parsed = check.parsed
    name_problems = [
        f"{name}: {reason}" for name, reasons in parsed.name_errors.items() for reason in reasons
    ]
    problems = parsed.reply_errors + name_problems
    # A save reports a bad name once, as "Dropped"; a reply-level error is always a Problem.
    for problem in problems if args.command == "check-subthemes" else parsed.reply_errors:
        print(f"Problem: {problem}")
    if args.command == "check-subthemes":
        if not args.quiet and parsed.accepted:
            print(f"Pass: {', '.join(parsed.accepted)}")
        if args.quiet:
            print(f"Checked: {len(parsed.accepted)} pass, {len(problems)} problems")
        return 0 if not problems else 1
    # save-subthemes: keep the names that pass unless the caller names its own.
    names = args.names if args.names is not None else parsed.accepted
    if parsed.reply_errors or not names:
        print("Nothing saved.")
        return 1
    event = save_subthemes(session, book, args.count, raw, names, args.chatbot, rules, screens)
    shown = ", ".join(event.names)
    print(f"Saved {len(event.names)} names: {shown}" if args.quiet else f"Saved names: {shown}")
    for name, reasons in parsed.name_errors.items():
        print(f"Dropped {name}: {'; '.join(reasons)}")
    return 0


def _solutions_per_page(config: Config) -> int:
    """The book's count: `config` is the book's own, so large print gives one a page."""
    return effective_solutions_per_page(config, REGISTRY["wordsearch"].solutions_per_page)


def _story_puzzles(book: Book, config: Config) -> int:
    """How many puzzles a story book holds; every story command counts mysteries from it."""
    return max_puzzles(book.page_count, _solutions_per_page(config))


def _case_command(
    args,
    config: Config,
    session: Session,
    book: Book,
    rules: ContentRules,
    screens: list[Screen],
    root: Path,
) -> int:
    """The story layer's content door (ADR 0019): one command per step, like the word lists."""
    total = _story_puzzles(book, config)
    if args.command == "set-story":
        pack = set_story_pack(session, book, args.pack, total)
        print(
            f"Story pack {pack.id} set: {total // pack.puzzles_per_mystery} mysteries of "
            f"{pack.puzzles_per_mystery} puzzles, and a finale"
        )
        if pack.setting and used_names(session, book.id):
            print(
                "Note: sub-theme names were saved before the story pack; "
                "they were not written for its setting."
            )
        return 0
    if args.command == "case-prompt":
        rendered = case_prompt(session, book, args.part, total)
        print(rendered.text)
        print(f"[template {rendered.template_id}]", file=sys.stderr)
        return 0
    raw = _read_reply(args.file)
    min_pt = config.kdp.fonts.min_pt
    label = case_label(args.part)
    real_names = load_real_names(root, book.slug)
    if real_names is None:
        print(
            f"Note: no real-names list at {real_names_path(root, book.slug)}; "
            "no story text is checked against real names.",
            file=sys.stderr,
        )
    if args.command == "check-cases":
        check = check_case_reply(
            session,
            book,
            args.part,
            raw,
            total,
            min_pt,
            rules,
            screens,
            args.revise,
            real_names,
            partial(large_print_beat_problem, config=config),
        )
        for problem in check.errors:
            print(f"Problem: {problem}")
        print(f"Checked: {label} passes" if not check.errors else f"Checked: {label} has problems")
        return 0 if not check.errors else 1
    result = save_case_reply(
        session,
        book,
        args.part,
        raw,
        args.chatbot,
        total,
        min_pt,
        rules,
        screens,
        args.revise,
        real_names,
        partial(large_print_beat_problem, config=config),
    )
    for problem in result.errors:
        print(f"Problem: {problem}")
    print(f"Saved: {result.saved}" if result.saved else f"Nothing saved: {label}")
    return 0 if result.saved else 1


def _print_numbered_check(errors: list[str], entries: dict[int, str] | None, save: bool) -> int:
    """What a check or save of one text per mystery says; the exit code."""
    for problem in errors:
        print(f"Problem: {problem}")
    if entries is None:
        print("Nothing saved." if save else "Checked: the reply has problems")
        return 1
    for number, text in entries.items():
        print(f"{'Saved: ' if save else ''}case {number}: {text}")
    if not save:
        print("Checked: the reply passes")
    return 0


def _case_scene_command(
    args,
    config: Config,
    session: Session,
    book: Book,
    rules: ContentRules,
    screens: list[Screen],
    root: Path,
) -> int:
    """The case scene door (ADR 0029), and the image jobs made from what it saved."""
    total = _story_puzzles(book, config)
    if args.command == "scene-prompt":
        rendered = case_scene_prompt(session, book, total, root)
        print(rendered.text)
        print(f"[template {rendered.template_id}]", file=sys.stderr)
        return 0
    if args.command == "scene-jobs":
        jobs = case_scene_jobs(session, book, total, args.first_seed, args.seeds, root)
        # ASCII escapes: the file is written by a shell redirect, whose encoding is not ours.
        print(json.dumps(jobs, indent=2))
        return 0
    raw = _read_reply(args.file)
    save = args.command == "save-scenes"
    if save:
        check = save_case_scene_reply(session, book, raw, args.chatbot, total, rules, screens, root)
    else:
        check = check_case_scene_reply(session, book, raw, total, rules, screens, root)
    return _print_numbered_check(check.errors, check.descriptions, save)


def _illustration_command(
    args, config: Config, session: Session, book: Book, rules: ContentRules, screens: list[Screen]
) -> int:
    """The case picture door (ADR 0024): the object of each picture, one command per step."""
    total = _story_puzzles(book, config)
    if args.command == "illustration-prompt":
        rendered = illustration_prompt(session, book, total)
        print(rendered.text)
        print(f"[template {rendered.template_id}]", file=sys.stderr)
        return 0
    raw = _read_reply(args.file)
    save = args.command == "save-illustrations"
    if save:
        check = save_illustration_reply(session, book, raw, args.chatbot, total, rules, screens)
    else:
        check = check_illustration_reply(session, book, raw, total, rules, screens)
    return _print_numbered_check(check.errors, check.phrases, save)


def _listing_copy_command(
    args, config, session: Session, book: Book, spec, rules: ContentRules, screens: list[Screen]
) -> int:
    """The listing copy door: the headline and hook, one command per step."""
    data = book_spec(session, book, spec, rules, screens, config)
    if args.command == "listing-prompt":
        rendered = listing_copy_prompt(book, data, book.grid_size)
        print(rendered.text)
        print(f"[template {rendered.template_id}]", file=sys.stderr)
        return 0
    raw = _read_reply(args.file)
    banned = config.kdp.listing.description_banned_words
    if args.command == "save-listing-copy":
        check = save_listing_copy_reply(
            session, book, data, book.grid_size, raw, args.chatbot, rules, banned, screens
        )
    else:
        check = check_listing_copy_reply(book, data, book.grid_size, raw, rules, banned, screens)
    save = args.command == "save-listing-copy"
    for problem in check.errors:
        print(f"Problem: {problem}")
    if check.copy is None:
        print("Nothing saved." if save else "Checked: the reply has problems")
        return 1
    for name, text in check.copy.items():
        print(f"{'Saved ' if save else ''}{name}: {text}")
    if not save:
        print("Checked: the reply passes")
    return 0


def _charts_command(folder: Path, rules: ResearchRules, session: Session) -> int:
    """Prints what is selling beside what we already have; nothing is stored (ADR 0022)."""
    # Other books' titles hold any character; a piped Windows stdout is cp1252 and would fail.
    sys.stdout.reconfigure(encoding="utf-8")
    read = 0
    for path in sorted(folder.glob("*.htm*")):
        try:
            if path.stat().st_size > rules.max_chart_page_bytes:
                raise ValueError("larger than research.max_chart_page_bytes")
            chart = read_chart(path.read_text(encoding="utf-8"), rules.chart_top)
        except ValueError as error:  # includes a file that is not UTF-8
            print(f"Skipped {path.name}: {error}")
            continue
        read += 1
        print(f"\n{chart.kind}: {chart.page_title}")
        for entry in chart.entries:
            reviews = "?" if entry.reviews is None else entry.reviews
            shape = entry.format or "?"
            print(f"#{entry.position} | {shape} | {reviews} reviews | {entry.title}")
        for problem in chart.problems:
            print(f"Problem: {problem}")
    if not read:
        print(f"No chart page could be read in {folder}")
        return 1
    books = session.exec(select(Book).order_by(Book.id)).all()
    print("\nOur books:" if books else "\nOur books: none")
    for book in books:
        print(f"- {book.title} (theme: {book.theme})")
    keywords = [niche.keyword for niche in session.exec(select(Niche).order_by(Niche.id))]
    print(f"Researched keywords: {', '.join(keywords) or 'none'}")
    return 0


def _search_command(args, rules: ResearchRules) -> int:
    """Writes a draft for the owner to review; `research import` is what stores it."""
    try:
        status = args.page.stat()
        if status.st_size > rules.max_chart_page_bytes:
            raise ValueError("larger than research.max_chart_page_bytes")
        # UTC, as the import's "captured is in the future" check uses.
        captured = args.captured or datetime.fromtimestamp(status.st_mtime, UTC).date()
        html = args.page.read_text(encoding="utf-8")
        draft = read_search_page(html, captured, rules.max_books, args.keyword)
    except ValueError as error:  # includes a file that is not UTF-8
        print(f"Nothing written: {error}")
        return 1
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(draft.snapshot.model_dump_json(indent=2) + "\n", encoding="utf-8")
    snapshot = draft.snapshot
    print(f"Keyword: {snapshot.keyword}")
    print(f"Captured: {snapshot.captured} | results: {snapshot.result_count}")
    print("Position | sponsored | reviews | age")
    for book in snapshot.books:
        advert = "yes" if book.sponsored else "no"
        print(f"{book.rank_position} | {advert} | {book.review_band} | {book.age_band}")
    for problem in draft.problems:
        print(f"Problem: {problem}")
    print(f"Wrote {args.out}")
    return 0


def _find_book(session: Session, slug: str) -> Book:
    book = session.exec(select(Book).where(Book.slug == slug)).first()
    if book is None:
        raise ValueError(f"No book with slug {slug!r}")
    return book


def _research_prompt_command(args, config: Config, session: Session) -> int:
    """Prints the prompt and nothing else, so it can be piped to the clipboard."""
    if args.prompt_kind == "snapshot":
        prompt = research_snapshot_prompt(args.keyword, config.research)
    elif args.prompt_kind == "concept":
        prompt = research_concept_prompt(args.niche, config.content)
    elif args.prompt_kind == "themes":
        prompt = research_themes_prompt(config.content, config.research)
    else:
        prompt = research_brief_prompt(_find_book(session, args.book), config.content)
    print(prompt.text)
    return 0


def _themes_command(args, config: Config, root: Path) -> int:
    folder = (args.folder or root / "research") / "themes"
    raw = _read_reply(args.file)
    screens = load_screens(root, config.content)
    reply, problems = check_themes_reply(raw, config.content, config.research, screens)
    for problem in problems:
        print(f"Problem: {problem}")
    if problems:
        print(f"Nothing saved: {len(problems)} problems")
        return 1
    if args.check:
        print(f"Checked: {len(reply.themes)} theme entries pass")
        return 0
    if not args.chatbot:
        raise ValueError("--chatbot is needed to save themes: say who wrote the reply")
    path, count = save_themes_reply(
        folder, raw, args.chatbot, config.content, config.research, screens
    )
    print(f"Saved {count} theme entries to {path}")
    return 0


def _concept_command(args, config: Config, root: Path) -> int:
    folder = (args.folder or root / "research") / "concepts"
    if args.status:
        if not args.id:
            raise ValueError("--status needs --id")
        # Approval starts a book, so it is the owner's: a pipe or an agent shell has no terminal.
        if args.status == APPROVED and not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise ValueError(
                "Approving a concept needs an interactive terminal: run it yourself, "
                "or use `factory approve propose --kind concept` and answer the question"
            )
        record = set_status(folder, args.id, args.status)
        print(f"{record.concept.id}: {record.status}")
        return 0
    if not args.file:
        for record in stored_concepts(folder):
            book = f" (book {record.book_slug})" if record.book_slug else ""
            print(f"{record.concept.id}  {record.status}{book}  {record.concept.title}")
        return 0
    raw = _read_reply(args.file)
    screens = load_screens(root, config.content)
    concept, problems = check_concept_reply(raw, folder, config.content, screens)
    for problem in problems:
        print(f"Problem: {problem}")
    if problems:
        print(f"Nothing saved: {len(problems)} problems")
        return 1
    if args.check:
        print(f"Checked: concept {concept.id!r} passes")
        return 0
    if not args.chatbot:
        raise ValueError("--chatbot is needed to save a concept: say who wrote the reply")
    path = save_concept_reply(folder, raw, args.chatbot, concept.niche, config.content, screens)
    print(
        f"Saved {path} as proposed. You approve it with: research concept --id {concept.id} "
        "--status approved"
    )
    return 0


def _is_own_database(path: Path, config: Config) -> bool:
    """A `--db` elsewhere is a scratch book (tests, the run-app skill), which needs no concept."""
    return path.resolve() == (DEFAULT_CONFIG_PATH.parent / config.storage.database).resolve()


def _pairs_command(args, config: Config, root: Path) -> int:
    folder = args.folder or root / "research"
    themes = collect_themes(stored_theme_files(folder / "themes"))
    if len(themes) < 2:
        raise ValueError(
            f"{len(themes)} themes stored; run `research prompt themes` in claude.ai, "
            "then `research themes`"
        )
    today = date.today()
    seed = args.seed if args.seed is not None else int(f"{today:%Y%m%d}")
    count = args.count if args.count is not None else config.research.pair_draw_count
    ledger = folder / "pairs.md"
    draw = draw_pairs(ledger, themes, count, seed, today.isoformat())
    print(f"{len(themes)} themes, seed {seed}")
    for first, second in draw.pairs:
        print(f"  {first.name} + {second.name}")
    if draw.pairs:
        print(f"Added {len(draw.pairs)} pairs to {ledger}; {draw.left} never drawn are left")
    else:
        print("No new pair: every pair of the stored themes was drawn. Add themes first.")
    return 0


def _research_command(args, config: Config, session: Session, root: Path) -> int:
    """Snapshots hold counts and bands only (ADR 0014); the report ranks them, it never predicts."""
    rules = config.research
    if args.research_command == "prompt":
        return _research_prompt_command(args, config, session)
    if args.research_command == "themes":
        return _themes_command(args, config, root)
    if args.research_command == "concept":
        return _concept_command(args, config, root)
    if args.research_command == "pairs":
        return _pairs_command(args, config, root)
    if args.research_command == "charts":
        return _charts_command(args.folder, rules, session)
    if args.research_command == "search":
        return _search_command(args, rules)
    if args.research_command == "import":
        snapshot, problems = check_snapshot_reply(
            _read_reply(args.file),
            config.content,
            rules,
            max(date.today(), datetime.now(UTC).date()),
        )
        for problem in problems:
            print(f"Problem: {problem}")
        if snapshot is None:
            print(f"Nothing saved: {len(problems)} problems")
            return 1
        if args.check:
            print(
                f"Checked: snapshot for {snapshot.keyword!r} passes ({len(snapshot.books)} books)"
            )
            return 0
        _, replaced = save_snapshot(session, snapshot)
        print(
            f"Saved snapshot for {snapshot.keyword!r}"
            + (" (replaced the earlier one)" if replaced else "")
        )
        return 0
    snapshots = stored_snapshots(session)
    text = render_report(ranked_rows(snapshots, rules), ranked_combinations(snapshots, rules))
    folder = args.out or root / "out" / "research"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.md").write_text(text, encoding="utf-8")
    print(text, end="")
    print(f"Wrote {folder / 'report.md'}")
    return 0


def _export_command(args, config, session, book, spec, rules, screens, root: Path) -> int:
    design = None
    if args.renderer == EDGE:
        # A DesignError is a ValueError: main prints it and returns 1, and nothing is written.
        design = resolve_design(args.design, args.template, root, book.slug)
    folder = args.out or root / "out" / book.slug
    result = export_book(
        session,
        book,
        config,
        spec,
        rules,
        screens,
        _solutions_per_page(config),
        CoverChoice(args.template or "", args.palette, args.renderer, design, args.chatbot),
        ListingInputs(args.keyword, args.related, args.backend, args.audience),
        folder,
        root,
    )
    for path in result.paths:
        print(f"Wrote {path}")
    _print_art_lines(design, result.interior_art)
    _print_cover_warnings(result.cover_warnings)
    print(render_disclosure(book_disclosure(session, book.id)), end="")
    print(_slot_line(publish_state(session, book, config.kdp.quota)))
    _print_similarity(session, book, config)
    return 0


def _print_art_lines(design: CoverDesign | None, art: InteriorArt | None) -> None:
    """The licence of every cover asset, then what the build says about the interior art."""
    for line in design.licences if design else []:
        print(f"Licence: {line}")
    for line in art.report() if art else []:
        print(line)


def _print_cover_warnings(warnings: tuple[str, ...]) -> None:
    """What the full cover template noticed but did not refuse (ADR 0028)."""
    for warning in warnings:
        print(f"Warning: cover: {warning}")


def _preview_command(args, config: Config, root: Path) -> int:
    listing_given = args.keyword or args.related or args.backend
    if listing_given and not (args.keyword and args.related):
        raise ValueError("Give --keyword and --related together, or neither")
    preview = preview_book(
        config,
        args.db or root / config.storage.database,
        root,
        args.book,
        args.to,
        CoverFlags(args.renderer, args.template, args.palette, args.design, args.chatbot),
        ListingInputs(args.keyword, args.related, args.backend, args.audience)
        if listing_given
        else None,
        args.pack_art,
        case_art=args.case_art,
    )
    print(f"Wrote {preview.noart} (without interior art)")
    if preview.art:
        print(f"Wrote {preview.art} (with interior art)")
    else:
        print("No second export: the book would use no interior art")
    _print_art_lines(preview.design, preview.interior_art)
    _print_cover_warnings(preview.cover_warnings)
    images = preview.disclosure["images"]
    print(f"Images disclosure: {'YES, AI-generated' if images.ai_generated else 'No'}")
    print(f"Preview folder: {preview.folder}")
    print("Review copy only: run `export` to make the files you upload.")
    return 0


def _html_cover_command(args, config, session, book, spec, rules, screens, root: Path) -> int:
    try:
        design = resolve_design(args.design, args.template, root, book.slug)
    except DesignError as error:
        print(f"Problem: {error}")
        return 1
    template_id = design.settings.template if design else args.template
    subtitle = args.subtitle or (design.settings.subtitle if design else None)
    template = load_template(template_id)
    require_full_design(template_id, design)  # before a design event is recorded
    meta = template.metadata
    # The design hash covers the template, the font, the art and the licence file, so redrawing
    # the art records a new design event.
    fingerprint = cover_fingerprint(template, design)
    # Recorded before the build: a failed build then over-claims "yes", the safe direction.
    recorded = record_cover_design(
        session, book, meta.id, meta.version, fingerprint, meta.origin, args.chatbot
    )
    book_data = book_spec(session, book, spec, rules, screens, config)
    folder = args.out or root / "out" / book.slug
    try:
        build = render_html_cover(
            book_data, config, template_id, args.palette, subtitle, folder / "cover.pdf", design
        )
    except (EdgeError, DesignError) as error:
        print(f"Problem: {error}")
        return 1
    cover = cover_geometry(config, book_data.page_count)
    print(
        f"Wrote {build.path} ({cover.width / POINTS_PER_INCH:.3f} x "
        f"{cover.height / POINTS_PER_INCH:.3f} in; template {meta.id}.v{meta.version}, "
        f"Edge {build.edge_version})"
    )
    for line in design.licences if design else []:
        print(f"Licence: {line}")
    _print_cover_warnings(build.warnings)
    if recorded:
        print("Recorded: this cover template was written by Claude Code, so images = YES")
    return 0


def _book_command(args, config: Config, session: Session) -> int:
    if args.command == "research":
        return _research_command(args, config, session, DEFAULT_CONFIG_PATH.parent)
    if args.command == "new-book":
        # Looked up before the book is made, so an unknown keyword creates nothing.
        niche = find_niche(session, args.niche) if args.niche else None
        root = DEFAULT_CONFIG_PATH.parent
        concepts = root / "research" / "concepts"
        own = _is_own_database(args.db or root / config.storage.database, config)
        # Checked before the book is made, so a refused concept creates nothing.
        concept = approved_concept(concepts, args.concept) if own or args.concept else None
        create_book(
            session,
            config,
            slug=args.slug,
            title=args.title,
            author=args.author,
            theme=args.theme,
            seed=args.seed,
            puzzles=args.puzzles,
            solutions_per_page=REGISTRY["wordsearch"].solutions_per_page,
            grid_size=args.size,
            min_grid_size=REGISTRY["wordsearch"].content_spec.min_len,
            human_only=args.human_only,
            niche_id=niche.id if niche else None,
            trim=args.trim,
            large_print=args.large_print,
        )
        if concept:
            start_production(concepts, concept, args.slug)
        notes = [
            note
            for note, on in (
                ("human-only", args.human_only),
                ("large print", args.large_print),
                (f"trim {args.trim}", bool(args.trim)),
            )
            if on
        ]
        print(f"Created book {args.slug!r}" + (f" ({', '.join(notes)})" if notes else ""))
        return 0

    book = _find_book(session, args.book)
    config = book_config(config, book)  # the book's trim and type scale (ADR 0035)
    spec = book_content_spec(config, book, REGISTRY["wordsearch"].content_spec)
    rules = config.content
    root = DEFAULT_CONFIG_PATH.parent
    screens = load_screens(root, rules)

    if args.command == "prompt":
        at_limit = words_at_limit(saved_items(session, book.id), rules)
        rendered = book_prompt(
            book, args.subthemes, spec, rules, at_limit, brief_reference(session, book)
        )
        print(rendered.text)
        print(f"[template {rendered.template_id}]", file=sys.stderr)
    elif args.command == "check-reply":
        check = check_reply(
            session, book, args.subthemes, _read_reply(args.file), spec, rules, screens
        )
        for problem in check.errors:
            print(f"Problem: {problem}")
        if not args.quiet:
            for subtheme, entries in check.accepted:
                print(f"{subtheme}: {', '.join(entry.display for entry in entries)}")
        for subtheme, notes in check.skipped.items():
            for note in notes:
                print(f"Skipped in {subtheme}: {note}")
        if args.quiet:
            print(f"Checked: {len(check.accepted)} pass, {len(check.errors)} problems")
        return 0 if not check.errors else 1
    elif args.command == "save-reply":
        result = save_reply(
            session,
            book,
            args.subthemes,
            _read_reply(args.file),
            args.chatbot,
            spec,
            rules,
            screens,
        )
        if args.quiet:
            print(f"Saved {len(result.saved)} lists: {', '.join(result.saved) or '(none)'}")
        else:
            for name in result.saved:
                print(f"Saved: {name}")
        for subtheme, notes in result.skipped.items():
            for note in notes:
                print(f"Skipped in {subtheme}: {note}")
        for problem in result.errors:
            print(f"Problem: {problem}")
        if result.follow_up and args.quiet:
            # The author fixes these and runs the command again; the long prompt is not needed.
            print(f"Not saved: {', '.join(result.failed_subthemes)}")
        elif result.follow_up:
            print("\nPaste this to ask again for the rest:\n")
            print(result.follow_up.text)
        return 0 if not result.errors else 1
    elif args.command == "status":
        _print_status(session, book, config, args.out or root / "out" / book.slug, root)
    elif args.command in {"preflight", "previewer-approved"}:
        folder = args.out or root / "out" / book.slug
        return _preflight_command(args, config, book, folder, root)
    elif args.command == "research-brief":
        return _brief_command(args, session, book, rules, screens)
    elif args.command in {"subthemes-prompt", "check-subthemes", "save-subthemes"}:
        return _subthemes_command(args, session, book, rules, screens)
    elif args.command in {"set-story", "case-prompt", "check-cases", "save-cases"}:
        return _case_command(args, config, session, book, rules, screens, root)
    elif args.command in {
        "illustration-prompt",
        "check-illustrations",
        "save-illustrations",
    }:
        return _illustration_command(args, config, session, book, rules, screens)
    elif args.command in {"listing-prompt", "check-listing-copy", "save-listing-copy"}:
        return _listing_copy_command(args, config, session, book, spec, rules, screens)
    elif args.command in {"scene-prompt", "check-scenes", "save-scenes", "scene-jobs"}:
        return _case_scene_command(args, config, session, book, rules, screens, root)
    elif args.command == "set-book":
        if publish_state(session, book, config.kdp.quota).event is not None:
            raise ValueError(
                f"Book {book.slug!r} is recorded as submitted; fix its title or author in KDP"
            )
        if args.niche:
            niche = find_niche(session, args.niche)  # raises before anything is changed
            link_niche(session, book, niche.id)
            print(f"Linked {book.slug} to niche {niche.keyword!r}")
        if args.title is not None or args.author is not None or not args.niche:
            update_book_details(session, book, title=args.title, author=args.author)
            print(f"Updated {book.slug}: title {book.title!r}, author {book.author!r}")
            print("An existing export is now out of date: run the export command `status` prints.")
    elif args.command == "type-list":
        words = [word for word in args.words.split(",") if word.strip()]
        item = save_typed_list(session, book, args.subtheme, words, spec, rules, screens)
        print(f"Saved list {item.position}: {item.subtheme}")
    elif args.command == "edit-list":
        words = [word for word in args.words.split(",") if word.strip()]
        item = edit_list(session, book, args.position, words, spec, rules, screens)
        print(f"Updated list {item.position}: {item.subtheme}")
    elif args.command == "disclosure":
        print(render_disclosure(book_disclosure(session, book.id)), end="")
    elif args.command == "build":
        book_data = book_spec(session, book, spec, rules, screens, config)
        folder = args.out or root / "out" / book.slug
        art = interior_art_for(root, book, book_data)
        target = folder / "interior.pdf"
        path = build_book_interior(session, book, book_data, config, target, art)
        print(f"Wrote {path} ({book_data.page_count} pages, {len(book_data.puzzles)} puzzles)")
        for line in art.report() if art else []:
            print(line)
    elif args.command == "cover":
        book_data = book_spec(session, book, spec, rules, screens, config)
        folder = args.out or root / "out" / book.slug
        path = render_cover(
            book_data, config, args.template, args.palette, args.subtitle, folder / "cover.pdf"
        )
        cover = cover_geometry(config, book_data.page_count)
        width_in, height_in = cover.width / POINTS_PER_INCH, cover.height / POINTS_PER_INCH
        print(f"Wrote {path} ({width_in:.3f} x {height_in:.3f} in)")
        if not cover.has_spine_text:
            print("No spine text: too few pages")
        # Choices are not stored yet, so print the command that rebuilds this cover.
        subtitle = f' --subtitle "{args.subtitle}"' if args.subtitle else ""
        print(
            f"Rebuild with: puzzlebook cover --book {book.slug} --template {args.template}"
            f" --palette {args.palette}{subtitle}"
        )
    elif args.command == "html-cover":
        return _html_cover_command(args, config, session, book, spec, rules, screens, root)
    elif args.command == "listing":
        book_data = book_spec(session, book, spec, rules, screens, config)
        inputs = ListingInputs(args.keyword, args.related, args.backend, args.audience)
        listing = build_listing(
            book_data,
            book.grid_size,
            inputs,
            config.kdp.listing,
            screens,
            saved_copy(session, book),
        )
        setup = render_print_setup(config, book_data.page_count, book_data.author)
        categories = render_categories(config.kdp.listing, story=bool(book.story_pack))
        setup = f"{setup}\n{categories}"
        print(render_listing_md(listing, setup), end="")
    elif args.command == "export":
        return _export_command(args, config, session, book, spec, rules, screens, root)
    elif args.command == "video-pack":
        folder = args.out or root / "out" / book.slug
        packs = write_video_pack(session, book, config, spec, rules, screens, folder, root)
        _print_video_packs(packs, folder, root)
        if packs.held:
            return HELD_STATUS
    elif args.command == "case-notes":
        return _case_notes_command(session, book, root)
    elif args.command == "cold-open":
        return _cold_open_command(session, book, root)
    elif args.command == "mark-published":
        event = record_published(
            session,
            book,
            args.format,
            args.on or datetime.now(UTC).date(),
            args.asin,
            config.kdp.quota,
        )
        print(f"Recorded: {book.slug} submitted {event.published_on} ({event.format})")
        print(_slot_line(publish_state(session, book, config.kdp.quota)))
        _print_similarity(session, book, config)
    elif args.command == "cover-size":
        # A story book is longer than its planned puzzle section; the spine follows the built one.
        pages = (
            book_spec(session, book, spec, rules, screens, config).page_count
            if book.story_pack
            else book.page_count
        )
        cover = cover_geometry(config, pages)
        inches = {
            name: getattr(cover, name) / POINTS_PER_INCH
            for name in ("spine_width", "width", "height")
        }
        print(f"Paper: {config.layout.paper}, {pages} pages")
        print(f"Spine width: {inches['spine_width']:.4f} in")
        print(f"Full cover: {inches['width']:.4f} x {inches['height']:.4f} in")
        print(f"Full cover: {cover.width:.2f} x {cover.height:.2f} pt")
        print("Spine text allowed" if cover.has_spine_text else "Too few pages for spine text")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
