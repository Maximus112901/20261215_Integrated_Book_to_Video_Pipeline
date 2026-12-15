"""Writes the six files of out/<slug>/ (FR-80, ARCHITECTURE section 8). Nothing else is written."""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from sqlmodel import Session

from puzzlebook.compliance import (
    book_disclosure,
    book_events,
    book_name_events,
    render_disclosure,
)
from puzzlebook.config import Config, ContentRules
from puzzlebook.content import (
    Screen,
    book_spec,
    record_cover_design,
    record_interior_art,
    saved_cases,
    saved_items,
    saved_listing_copy,
)
from puzzlebook.content.story_book import FINAL_PUZZLE_SECTION, story_content
from puzzlebook.core.books import book_config
from puzzlebook.core.build import build_interior
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.cover_pdf import PALETTES, TEMPLATES, render_cover, subtitle_lines
from puzzlebook.core.layout import max_puzzles, notes_pages
from puzzlebook.core.models import Book, BookSpec
from puzzlebook.core.paths import book_assets
from puzzlebook.core.seeds import ornament_seed, puzzle_seed
from puzzlebook.core.story_shape import StoryShape, opening_numbers, prop_tags
from puzzlebook.design import (
    CoverDesign,
    EdgeError,
    InteriorArt,
    check_full_cover,
    cover_fingerprint,
    find_edge,
    load_design,
    load_interior_art,
    load_template,
    pop_subtitle,
    render_html_cover,
    require_full_design,
    story_subtitle,
    unused_pack_art,
)
from puzzlebook.listing import (
    Listing,
    ListingCopy,
    ListingInputs,
    build_listing,
    render_categories,
    render_listing_md,
    render_print_setup,
    render_upload_steps,
    upload_steps,
)
from puzzlebook.puzzles.base import ContentSpec
from puzzlebook.story import load_pack

# 2: the cover entry records the renderer and the design (step 3). 3: interior_art (ADR 0024).
BOOK_JSON_VERSION = 3
_TEXT_FILES = ("listing.md", "disclosure.md", "provenance.json", "book.json")
EXPORT_FILES = ("interior.pdf", "cover.pdf", *_TEXT_FILES)
EDGE = "edge"
REPORTLAB = "reportlab"  # the fallback (ADR 0015); only used when asked for


_FOLDER_NAME = re.compile(r"[A-Za-z0-9_-]+")


@dataclass(frozen=True)
class CoverChoice:
    template: str
    palette: str
    renderer: str = EDGE
    design: CoverDesign | None = None
    writer: str | None = None  # who drew the template, for the images disclosure (Edge only)


@dataclass(frozen=True)
class ExportResult:
    paths: list[Path]
    # Already built for listing.md; handed back so the web page can show copy boxes for KDP's
    # form fields without parsing the Markdown back.
    listing: Listing
    interior_art: InteriorArt | None = None  # set when the book opted in (ADR 0024)
    cover_warnings: tuple[str, ...] = ()  # the full cover template's (ADR 0028)


def _story_art(
    root: Path, book: Book, story: StoryShape | None, art_root: Path | None = None
) -> InteriorArt | None:
    tags = prop_tags(story) if story else set()
    cases = opening_numbers(story) if story else []
    return load_interior_art(root, book.slug, book.story_pack, tags, art_root, cases)


def interior_art_for(
    root: Path, book: Book, data: BookSpec, art_root: Path | None = None
) -> InteriorArt | None:
    """The book's interior art under `root`, checked; None when it has not opted in.

    `art_root` replaces the folder of the packs' art, for a preview of art not installed yet.
    """
    return _story_art(root, book, data.story, art_root)


def _saved_story(session: Session, book: Book) -> StoryShape | None:
    if not book.story_pack:
        return None
    items, cases = saved_items(session, book.id), saved_cases(session, book.id)
    return story_content(book, items, cases)[1]


def interior_art_record(session: Session, book: Book, root: Path) -> dict | None:
    """The book.json entry a build would write now; `status` compares it with the last export.

    Raises ValueError when the story or the art no longer loads.
    """
    art = _story_art(root, book, _saved_story(session, book))
    return art.record if art else None


def unused_interior_art(session: Session, book: Book, root: Path) -> list[str]:
    """The tags this book calls for that its pack has art for, while the book has not opted in.

    Raises ValueError when the story no longer loads.
    """
    story = _saved_story(session, book)
    if story is None:
        return []
    return unused_pack_art(root, book.slug, book.story_pack, prop_tags(story))


def build_book_interior(
    session: Session,
    book: Book,
    data: BookSpec,
    config: Config,
    path: Path,
    art: InteriorArt | None,
) -> Path:
    """Builds the interior; art it uses is recorded for the images disclosure first."""
    if art and art.record:
        record_interior_art(
            session,
            book,
            art.pack,
            art.art_hash,
            sorted(art.props),
            art.writer,
            sorted(art.cases),
            sorted(art.scenes),
        )
    if art is None:
        return build_interior(data, config, path)
    return build_interior(data, config, path, art.props, art.cases, art.scenes)


def story_record(session: Session, book: Book) -> dict | None:
    """What a story book is built from: the pack (id and hash, ADR 0019 item 8) and every saved
    case. `status` compares it with the last export, so a changed case marks the export stale."""
    if not book.story_pack:
        return None
    loaded = load_pack(book.story_pack)
    return {
        "pack": loaded.pack.id,
        "pack_sha256": loaded.sha256,
        "cases": [
            {"position": case.position, "subtheme": case.subtheme, "value": case.value}
            for case in saved_cases(session, book.id)
        ],
    }


def read_book_json(folder: Path) -> dict | None:
    """A saved book.json, or None when it does not read. It comes from disk, so it is untrusted:
    check every field before use."""
    try:
        data = json.loads((folder / "book.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def saved_listing_inputs(data: dict) -> ListingInputs | None:
    """The listing choices a book.json records, or None when the entry is not usable."""
    inputs = data.get("listing_inputs")
    if not isinstance(inputs, dict):
        return None
    keyword, related, backend = (inputs.get(key) for key in ("keyword", "related", "backend"))
    if not (isinstance(keyword, str) and isinstance(related, list) and isinstance(backend, list)):
        return None
    if not all(isinstance(word, str) for word in [*related, *backend]):
        return None
    return ListingInputs(keyword, related, backend)


def design_name(cover: dict) -> str | None:
    """The design folder a saved cover entry names; only a plain folder name is ever used."""
    name = cover.get("design")
    return name if isinstance(name, str) and _FOLDER_NAME.fullmatch(name) else None


@dataclass(frozen=True)
class CoverChange:
    cause: str  # one line, for `status`
    loads: bool = True  # False: an export with the same cover choice would be refused


def cover_change(record: object, root: Path) -> CoverChange | None:
    """Why an export now, with the same cover choice, would not write the saved Edge cover.

    None when it would, or when there is no fingerprint to compare (the ReportLab cover). The
    record is read back from disk, so every field is checked. A design is looked for only in
    designs/<name>, as the record never holds a path.
    """
    if not isinstance(record, dict) or record.get("renderer") != EDGE:
        return None
    saved, template_id = record.get("fingerprint"), record.get("template")
    if not (isinstance(saved, str) and isinstance(template_id, str)):
        return None
    name = design_name(record)
    if record.get("design") is not None and name is None:
        return CoverChange("the saved cover entry names no usable design folder")
    try:
        design = load_design(book_assets(root, name)) if name else None
        template = load_template(design.settings.template if design else template_id)
    except (OSError, ValueError) as error:  # DesignError is a ValueError
        problem = " ".join(str(error).split())
        return CoverChange(f"the cover no longer loads: {problem}", loads=False)
    if cover_fingerprint(template, design) == saved:
        return None
    if design and design.design_hash != record.get("design_hash"):
        changed = f"assets/books/{name}"
    else:
        changed = f"the {template.metadata.id} cover template"
    return CoverChange(f"{changed} changed since the export")


def _write_json(path: Path, data: dict) -> None:
    # Sorted keys and a fixed layout: the same database gives the same bytes.
    path.write_text(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n", "utf-8")


def _check_cover(cover: CoverChoice, config: Config) -> None:
    """Refuse an unusable cover choice before any file or event exists."""
    if cover.renderer == REPORTLAB:
        if cover.design is not None:
            raise ValueError("A design folder needs the edge renderer, not reportlab")
        if cover.template not in TEMPLATES or cover.palette not in PALETTES:
            raise ValueError(f"The reportlab cover needs a template from {', '.join(TEMPLATES)}")
        return
    if cover.renderer != EDGE:
        raise ValueError(f"Unknown cover renderer {cover.renderer!r}; use {EDGE} or {REPORTLAB}")
    template = load_template(_edge_template_id(cover))  # ValueError for an unknown id
    if cover.design is None and cover.palette not in PALETTES:
        raise ValueError(f"Unknown palette {cover.palette!r}; choose from {', '.join(PALETTES)}")
    require_full_design(template.metadata.id, cover.design)
    try:
        find_edge(config)
    except EdgeError as error:
        raise ValueError(f"{error} (or export with --renderer reportlab)") from error
    if template.metadata.origin == "claude" and not (cover.writer or "").strip():
        raise ValueError(
            "Say who drew this cover template, for example 'Claude Code (<model id>)' "
            "(--chatbot on the command line). It sets the images answer on KDP."
        )


def _edge_template_id(cover: CoverChoice) -> str:
    return cover.design.settings.template if cover.design else cover.template


def _cover_record(cover: CoverChoice, edge_version: str | None, fingerprint: str | None) -> dict:
    """The same keys for both renderers, so a reader never has to guess which fields exist."""
    template_version = None
    if cover.renderer == EDGE:
        template_version = load_template(_edge_template_id(cover)).metadata.version
    design = cover.design
    return {
        "renderer": cover.renderer,
        "template": _edge_template_id(cover) if cover.renderer == EDGE else cover.template,
        "template_version": template_version,
        # A design may carry its own colours instead of a named palette.
        "palette": design.settings.palette if design else cover.palette,
        # The folder name only: an absolute path would put the owner's user name in the export.
        "design": design.folder.name if design else None,
        "design_hash": design.design_hash if design else None,
        "fingerprint": fingerprint,
        "edge_version": edge_version,
        "writer": cover.writer.strip() if cover.renderer == EDGE and cover.writer else None,
    }


def saved_copy(session: Session, book: Book) -> ListingCopy | None:
    """The newest saved headline and hook, or None: the listing then uses its plain template."""
    item = saved_listing_copy(session, book.id)
    return ListingCopy(item.value["headline"], item.value["hook"]) if item else None


def export_book(
    session: Session,
    book: Book,
    config: Config,
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen],
    solutions_per_page: int,
    cover: CoverChoice,
    inputs: ListingInputs,
    folder: Path,
    root: Path,
    art_root: Path | None = None,
) -> ExportResult:
    """Everything that can fail on bad input runs before the first file is written.

    Export is allowed at any time: the weekly quota bites when the owner submits on KDP, and
    `mark-published` is where it is enforced (ADR 0017). The similarity check only warns, and the
    caller prints it (ADR 0018). `root` is the folder holding designs/, where a book opts into
    interior art (ADR 0024); `art_root` is as for `interior_art_for`.
    """
    config = book_config(config, book)  # the book's trim and type scale (ADR 0035)
    data = book_spec(session, book, spec, rules, screens, config)
    blank = notes_pages(len(data.puzzles), solutions_per_page, book.page_count)
    if blank > rules.max_notes_pages:
        missing = max_puzzles(book.page_count, solutions_per_page) - len(data.puzzles)
        raise ValueError(
            f"{len(data.puzzles)} lists would leave {blank} blank Notes pages (limit "
            f"{rules.max_notes_pages}). Add the {missing} missing lists, or lower the puzzle "
            "count so the book is smaller."
        )
    listing = build_listing(
        data, book.grid_size, inputs, config.kdp.listing, screens, saved_copy(session, book)
    )
    subtitle_lines(listing.subtitle, config, data.page_count)  # refuses before any file exists
    _check_cover(cover, config)
    art = interior_art_for(root, book, data, art_root)
    if cover.renderer == EDGE and _edge_template_id(cover) in ("story", "pop"):
        # These covers set the subtitle uppercase and spaced out, so each has its own check.
        fit = story_subtitle if _edge_template_id(cover) == "story" else pop_subtitle
        fit(listing.subtitle, config, cover_geometry(config, data.page_count))
    cover_warnings: list[str] = []
    if cover.renderer == EDGE and _edge_template_id(cover) == "full":
        # Draws the art, so a title zone or a subtitle that fails stops here too.
        try:
            cover_warnings = check_full_cover(data, config, listing.subtitle, cover.design)
        except EdgeError as error:
            raise ValueError(str(error)) from error

    fingerprint = None
    edge_version = None
    if cover.renderer == EDGE:
        template = load_template(_edge_template_id(cover))
        fingerprint = cover_fingerprint(template, cover.design)
        # Recorded before the build, as `html-cover` does: a build that fails then over-claims
        # "yes", which is the safe direction. A bad writer name raises here, before any file.
        record_cover_design(
            session,
            book,
            template.metadata.id,
            template.metadata.version,
            fingerprint,
            template.metadata.origin,
            cover.writer or "",
        )

    folder.mkdir(parents=True, exist_ok=True)
    interior_path = build_book_interior(session, book, data, config, folder / "interior.pdf", art)
    cover_path = folder / "cover.pdf"
    # The cover carries the listing subtitle, so cover and metadata cannot disagree.
    if cover.renderer == EDGE:
        try:
            built = render_html_cover(
                data,
                config,
                _edge_template_id(cover),
                cover.palette,
                listing.subtitle,
                cover_path,
                cover.design,
                check_art=False,  # checked above, before anything was recorded
            )
        except EdgeError as error:  # the CLI and the web page only handle ValueError
            raise ValueError(str(error)) from error
        edge_version = built.edge_version
    else:
        render_cover(data, config, cover.template, cover.palette, listing.subtitle, cover_path)
    cover_record = _cover_record(cover, edge_version, fingerprint)
    paths = [interior_path, cover_path]
    print_setup = render_print_setup(config, data.page_count, data.author)
    categories = render_categories(config.kdp.listing, story=bool(book.story_pack))
    steps = upload_steps(listing, data.author, book.large_print, story=bool(book.story_pack))
    print_setup = f"{render_upload_steps(steps)}\n{print_setup}\n{categories}"
    (folder / "listing.md").write_text(render_listing_md(listing, print_setup), "utf-8")
    (folder / "disclosure.md").write_text(
        render_disclosure(book_disclosure(session, book.id)), "utf-8"
    )
    _write_json(
        folder / "provenance.json",
        {
            "events": book_events(session, book.id),
            "name_events": book_name_events(session, book.id),
            # Made by code from stored seeds, not by a chatbot: they leave no per-item event.
            "algorithm": {
                "puzzle_seeds": [puzzle_seed(book.seed, 0, i) for i in range(len(data.puzzles))],
                # The boxes of the final puzzle come from this seed (a story book only).
                **(
                    {"final_puzzle_seed": puzzle_seed(book.seed, FINAL_PUZZLE_SECTION, 0)}
                    if data.story
                    else {}
                ),
                "ornament_seed": ornament_seed(book.seed),
                "cover": cover_record,
                "listing": "template",
            },
        },
    )
    _write_json(
        folder / "book.json",
        {
            "format_version": BOOK_JSON_VERSION,
            "book": {
                "slug": book.slug,
                "title": book.title,
                "author": book.author,
                "theme": book.theme,
                "seed": book.seed,
                "page_count": book.page_count,
                "grid_size": book.grid_size,
                "human_only": book.human_only,
                "trim": book.trim,
                "large_print": book.large_print,
            },
            "layout": {
                "trim_width_in": config.layout.trim_width_in,
                "trim_height_in": config.layout.trim_height_in,
                "paper": config.layout.paper,
            },
            "params": data.params,
            "lists": [
                {"position": item.position, "subtheme": item.subtheme, "words": item.value}
                for item in saved_items(session, book.id)
            ],
            "cover": cover_record,
            "interior_art": art.record if art else None,
            "listing_inputs": asdict(inputs),
            # Only a story book has these. `page_count` above is the planned puzzle section; the
            # printed total is here, and is what the listing and the cover spine use.
            **(
                {"story": {**story_record(session, book), "printed_pages": data.page_count}}
                if data.story
                else {}
            ),
        },
    )
    return ExportResult(
        [*paths, *(folder / name for name in _TEXT_FILES)], listing, art, tuple(cover_warnings)
    )
