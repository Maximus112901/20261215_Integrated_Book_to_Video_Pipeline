"""The local web page for one book (FR-90, part). Calls the same pipeline as cli.py and holds no
book logic: every rule (lists, disclosure, listing limits) lives in the modules it calls.

Pages are stateless. Each form posts everything it needs, and every action re-renders the whole
book page with what the owner typed kept in the boxes, so a rejected paste is never lost. Errors
come back with status 200 because htmx does not swap 4xx responses into the page.
"""

import re
import secrets
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

import puzzlebook.puzzles  # noqa: F401  (importing registers the puzzle plugins)
from puzzlebook.compliance import (
    book_disclosure,
    item_origins,
    last_chatbot,
    name_origins,
    publish_state,
    similarity_warnings,
)
from puzzlebook.compliance.preflight import Check, preflight
from puzzlebook.config import DEFAULT_CONFIG_PATH, Config
from puzzlebook.content import (
    book_prompt,
    book_spec,
    brief_reference,
    check_reply,
    check_subthemes,
    edit_list,
    load_screens,
    render_subthemes_prompt,
    save_reply,
    save_subthemes,
    save_typed_list,
    saved_items,
    suggested_names,
    used_names,
    words_at_limit,
)
from puzzlebook.core.books import (
    book_config,
    book_content_spec,
    book_fill,
    create_book,
    resize_book,
    suggest_slug,
    valid_slug,
)
from puzzlebook.core.cover_pdf import PALETTES, TEMPLATES
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import effective_solutions_per_page
from puzzlebook.core.models import Book
from puzzlebook.core.paths import book_assets
from puzzlebook.design import has_cover_design, load_design, template_ids
from puzzlebook.export import (
    EDGE,
    EXPORT_FILES,
    REPORTLAB,
    CoverChoice,
    build_book_interior,
    export_book,
    interior_art_for,
)
from puzzlebook.listing import ListingInputs, upload_steps
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.research.concepts import approved_concept, start_production
from puzzlebook.web.guard import install_guard

WEB_DIR = Path(__file__).resolve().parent
# Of the six exported files, only these two are uploaded to KDP as files. listing.md and
# disclosure.md are typed or copied into KDP's forms; the last two are the owner's records.
UPLOAD_FILES = ("interior.pdf", "cover.pdf")
KEEP_FILES = ("provenance.json", "book.json")
_LINES = re.compile(r"[\r\n]+")
NEWLINE = chr(10)
_WORDS = re.compile(r"[,\r\n]+")


def _lines(text: str) -> list[str]:
    return [line.strip() for line in _LINES.split(text) if line.strip()]


def _words(text: str) -> list[str]:
    return [word.strip() for word in _WORDS.split(text) if word.strip()]


def _preflight_panel(root: Path, slug: str, folder: Path, config: Config) -> list:
    """The checks on the last export; empty before there is one (book B5)."""
    if not (folder / "book.json").is_file():
        return []
    try:
        return preflight(root, slug, folder, config)
    except ValueError as error:
        return [Check("warn", "Pre-flight", str(error))]


def create_app(
    config: Config, database: Path, out_root: Path, root: Path = DEFAULT_CONFIG_PATH.parent
) -> FastAPI:
    # A book in the owner's own database starts from an approved concept; a scratch one need not.
    own_database = (
        database.resolve() == (DEFAULT_CONFIG_PATH.parent / config.storage.database).resolve()
    )
    concepts = root / "research" / "concepts"
    app = FastAPI(title="Puzzle Book Factory", docs_url=None, redoc_url=None, openapi_url=None)
    install_guard(app)
    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    templates = Jinja2Templates(directory=WEB_DIR / "templates")
    engine = open_db(database)
    plugin = REGISTRY["wordsearch"]
    spec = plugin.content_spec
    rules = config.content
    screens = load_screens(root, rules)

    def spec_for(book: Book):
        return book_content_spec(config, book, spec)

    def get_session():
        with Session(engine) as session:
            yield session

    Db = Annotated[Session, Depends(get_session)]

    def newest_books(session: Session) -> list[Book]:
        return list(session.exec(select(Book).order_by(Book.created_at.desc())))

    def find_book(session: Session, slug: str) -> Book:
        book = (
            session.exec(select(Book).where(Book.slug == slug)).first()
            if valid_slug(slug)
            else None
        )
        if book is None:
            raise HTTPException(status_code=404, detail="No such book")
        return book

    def cover_choices(book: Book) -> list[tuple[str, str]]:
        """(value, label) pairs for the export form; only these values are accepted."""
        choices = []
        if has_cover_design(book_assets(root, book.slug)):
            choices.append(("design", f"Illustrated design (designs/{book.slug})"))
        # "full" is nothing without its art, so only the design choice above can offer it.
        plain = [name for name in template_ids() if name != "full"]
        choices += [(f"{EDGE}:{name}", f"{name} (HTML cover)") for name in plain]
        choices += [(f"{REPORTLAB}:{name}", f"{name} (type-only fallback)") for name in TEMPLATES]
        return choices

    def cover_choice(book: Book, cover: str, palette: str, writer: str) -> CoverChoice:
        if cover not in {value for value, _ in cover_choices(book)}:
            raise ValueError("Pick a cover.")
        design = None
        if cover == "design":
            design = load_design(book_assets(root, book.slug))  # a DesignError is a ValueError
            renderer, template = EDGE, design.settings.template
        else:
            renderer, _, template = cover.partition(":")
        if design is None and palette not in PALETTES:
            raise ValueError("Pick a palette.")
        return CoverChoice(template, palette, renderer, design, writer.strip() or None)

    def per_page(book_cfg: Config) -> int:
        return effective_solutions_per_page(book_cfg, plugin.solutions_per_page)

    def book_page(request: Request, session: Session, book: Book, **panels):
        files = out_root / book.slug
        items = saved_items(session, book.id)
        # The book's own trim and type scale (ADR 0035); the page only reads them.
        book_cfg = book_config(config, book)
        fill = book_fill(book.page_count, per_page(book_cfg), len(items), book_cfg)
        suggested = suggested_names(session, book.id)
        # Default to the names still needed: lists missing, less names already stored.
        names_default = min(max(fill["missing"] - len(suggested), 1), rules.max_names_per_prompt)
        context = {
            "book": book,
            "items": items,
            "fill": fill,
            "origins": item_origins(session, book.id),
            "name_origins": name_origins(session, book.id),
            "suggested": suggested,
            "names_default": names_default,
            "disclosure": book_disclosure(session, book.id),
            "files": [name for name in EXPORT_FILES if (files / name).exists()],
            "upload_files": UPLOAD_FILES,
            "keep_files": KEEP_FILES,
            # What the owner must set on KDP's content page so it matches the built PDFs.
            "print_setup": {
                "trim": f"{book_cfg.layout.trim_width_in:g} x "
                f"{book_cfg.layout.trim_height_in:g} in"
                + (", large print" if book.large_print else ""),
                "bleed": f"{config.kdp.bleed_in:g} in",
                "paper": book_cfg.layout.paper,
            },
            "cover_choices": cover_choices(book),
            "palettes": sorted(PALETTES),
            "spec": spec_for(book),
            "max_names": rules.max_names_per_prompt,
            "max_lists": rules.max_lists_per_prompt,
            "last_chatbot": last_chatbot(session),
            "publish": publish_state(session, book, config.kdp.quota),
            "similar": similarity_warnings(session, book, config.similarity),
            "preflight": _preflight_panel(root, book.slug, files, book_cfg),
            "form": {},
            **panels,
        }
        return templates.TemplateResponse(request, "book.html", context)

    @app.get("/")
    def index(request: Request, session: Db):
        books = newest_books(session)
        seed = secrets.randbelow(900_000) + 100_000
        return templates.TemplateResponse(
            request, "index.html", {"books": books, "seed": seed, "form": {}, "error": None}
        )

    @app.get("/slug")
    def slug_for(session: Db, title: str = ""):
        # The only copy of the slug rule is in Python; the page asks here as the owner types.
        return PlainTextResponse(suggest_slug(session, title))

    @app.post("/books")
    def new_book(
        request: Request,
        session: Db,
        slug: Annotated[str, Form()] = "",
        title: Annotated[str, Form()] = "",
        author: Annotated[str, Form()] = "",
        theme: Annotated[str, Form()] = "",
        seed: Annotated[str, Form()] = "",
        puzzles: Annotated[str, Form()] = "60",
        size: Annotated[str, Form()] = "15",
        human_only: Annotated[str, Form()] = "",
        concept: Annotated[str, Form()] = "",
    ):
        form = {
            "slug": slug,
            "title": title,
            "author": author,
            "theme": theme,
            "seed": seed,
            "puzzles": puzzles,
            "size": size,
            "human_only": human_only,
            "concept": concept,
        }

        def again(message: str):
            books = newest_books(session)
            return templates.TemplateResponse(
                request,
                "index.html",
                {"books": books, "seed": seed, "form": form, "error": message},
            )

        try:
            numbers = {"seed": int(seed), "puzzles": int(puzzles), "size": int(size)}
        except ValueError:
            return again("Seed, puzzle count and grid size must be whole numbers.")
        try:
            record = (
                approved_concept(concepts, concept.strip() or None)
                if own_database or concept.strip()
                else None
            )
            book = create_book(
                session,
                config,
                slug=slug,
                title=title,
                author=author,
                theme=theme,
                seed=numbers["seed"],
                puzzles=numbers["puzzles"],
                solutions_per_page=plugin.solutions_per_page,
                grid_size=numbers["size"],
                min_grid_size=spec.min_len,
                human_only=bool(human_only),
            )
        except ValueError as error:
            return again(str(error))
        if record:
            start_production(concepts, record, book.slug)
        return RedirectResponse(f"/books/{book.slug}", status_code=303)

    @app.get("/books/{slug}")
    def show_book(request: Request, session: Db, slug: str):
        return book_page(request, session, find_book(session, slug))

    @app.post("/books/{slug}/size")
    def size(
        request: Request,
        session: Db,
        slug: str,
        puzzles: Annotated[str, Form()] = "",
    ):
        book = find_book(session, slug)
        try:
            if not (puzzles.strip().isascii() and puzzles.strip().isdigit()):
                raise ValueError("The puzzle count must be a whole number.")
            book_cfg = book_config(config, book)
            resize_book(
                session,
                book_cfg,
                book,
                puzzles=int(puzzles),
                solutions_per_page=per_page(book_cfg),
                saved_lists=len(saved_items(session, book.id)),
            )
        except ValueError as error:
            return book_page(request, session, book, size_error=str(error))
        return book_page(request, session, book, size_ok=True)

    @app.post("/books/{slug}/content/{action}")
    def content(
        request: Request,
        session: Db,
        slug: str,
        action: str,
        subthemes: Annotated[str, Form()] = "",
        reply: Annotated[str, Form()] = "",
        chatbot: Annotated[str, Form()] = "",
    ):
        # One handler for the three buttons of the paste door, which share one form.
        if action not in {"prompt", "check", "save"}:
            raise HTTPException(status_code=404)
        book = find_book(session, slug)
        form = {"subthemes": subthemes, "reply": reply, "chatbot": chatbot}
        names = _lines(subthemes)
        try:
            if action == "prompt":
                at_limit = words_at_limit(saved_items(session, book.id), rules)
                reference = brief_reference(session, book)
                prompt = book_prompt(book, names, spec_for(book), rules, at_limit, reference)
                return book_page(request, session, book, form=form, prompt=prompt)
            if action == "check":
                check = check_reply(session, book, names, reply, spec_for(book), rules, screens)
                return book_page(request, session, book, form=form, check=check)
            result = save_reply(
                session, book, names, reply, chatbot, spec_for(book), rules, screens
            )
        except ValueError as error:  # includes HumanOnlyBook; shown beside the form, not hidden
            return book_page(request, session, book, form=form, content_error=str(error))
        if result.follow_up:
            # The next paste must answer the follow-up prompt, so its sub-themes are pre-filled.
            # A paste that saved nothing stays in its box, so the owner can see what was wrong.
            failed = NEWLINE.join(result.failed_subthemes)
            kept = "" if result.saved else reply
            form = {"subthemes": failed, "reply": kept, "chatbot": chatbot}
        else:
            form = {"subthemes": "", "reply": "", "chatbot": chatbot}
        return book_page(request, session, book, form=form, saved=result)

    @app.post("/books/{slug}/subthemes/{action}")
    def subthemes(
        request: Request,
        session: Db,
        slug: str,
        action: str,
        count: Annotated[str, Form()] = "5",
        reply: Annotated[str, Form()] = "",
        names: Annotated[str, Form()] = "",
        chatbot: Annotated[str, Form()] = "",
    ):
        # The sub-theme door (ADR 0012). Stateless like the others: the reply is parsed again on
        # save, so what is stored always comes with the reply that produced it.
        if action not in {"prompt", "check", "save", "use"}:
            raise HTTPException(status_code=404)
        book = find_book(session, slug)
        form = {"names_count": count, "names_reply": reply, "names_text": names, "chatbot": chatbot}
        try:
            if action == "use":
                # Hand the stored names to the words prompt; nothing is written.
                ready = suggested_names(session, book.id)[: rules.max_lists_per_prompt]
                form = {"subthemes": NEWLINE.join(ready), "chatbot": chatbot}
                return book_page(request, session, book, form=form)
            # isascii: str.isdigit() accepts characters such as "²" that int() then rejects.
            if not (count.strip().isascii() and count.strip().isdigit()):
                raise ValueError("The number of sub-themes must be a whole number.")
            number = int(count)
            if action == "prompt":
                prompt = render_subthemes_prompt(
                    book,
                    number,
                    used_names(session, book.id),
                    rules,
                    reference=brief_reference(session, book),
                )
                return book_page(request, session, book, form=form, names_prompt=prompt)
            if action == "check":
                check = check_subthemes(session, book, number, reply, rules, screens)
                # Pre-fill only an empty box: names the owner already edited must not be lost.
                if not names.strip():
                    form["names_text"] = NEWLINE.join(check.parsed.accepted)
                return book_page(request, session, book, form=form, names_check=check)
            event = save_subthemes(
                session, book, number, reply, _lines(names), chatbot, rules, screens
            )
        except ValueError as error:  # includes HumanOnlyBook; shown beside the form
            return book_page(request, session, book, form=form, names_error=str(error))
        form = {"names_count": count, "chatbot": chatbot}
        return book_page(request, session, book, form=form, names_saved=event)

    @app.post("/books/{slug}/typed")
    def typed(
        request: Request,
        session: Db,
        slug: str,
        subtheme: Annotated[str, Form()] = "",
        words: Annotated[str, Form()] = "",
    ):
        book = find_book(session, slug)
        try:
            save_typed_list(session, book, subtheme, _words(words), spec_for(book), rules, screens)
        except ValueError as error:
            form = {"typed_subtheme": subtheme, "typed_words": words}
            return book_page(request, session, book, form=form, typed_error=str(error))
        return book_page(request, session, book, typed_ok=subtheme.strip())

    @app.post("/books/{slug}/lists/{position}")
    def edit(
        request: Request,
        session: Db,
        slug: str,
        position: int,
        words: Annotated[str, Form()] = "",
    ):
        book = find_book(session, slug)
        if position not in {item.position for item in saved_items(session, book.id)}:
            raise HTTPException(status_code=404, detail="No such list")
        try:
            edit_list(session, book, position, _words(words), spec_for(book), rules, screens)
        except ValueError as error:
            return book_page(
                request, session, book, edit_error=(position, str(error)), edit_text=words
            )
        return book_page(request, session, book, edit_ok=position)

    @app.post("/books/{slug}/build")
    def build(request: Request, session: Db, slug: str):
        book = find_book(session, slug)
        try:
            book_cfg = book_config(config, book)
            data = book_spec(session, book, spec_for(book), rules, screens, book_cfg)
            art = interior_art_for(root, book, data)
            target = out_root / book.slug / "interior.pdf"
            path = build_book_interior(session, book, data, book_cfg, target, art)
        except ValueError as error:
            return book_page(request, session, book, build_error=str(error))
        note = f"Wrote {path.name}: {data.page_count} pages, {len(data.puzzles)} puzzles."
        if art:
            note = " ".join([note, *(f"{line}." for line in art.report())])
        return book_page(request, session, book, build_ok=note, built=True)

    @app.post("/books/{slug}/export")
    def export(
        request: Request,
        session: Db,
        slug: str,
        cover: Annotated[str, Form()] = "",
        palette: Annotated[str, Form()] = "",
        chatbot: Annotated[str, Form()] = "",
        keyword: Annotated[str, Form()] = "",
        related: Annotated[str, Form()] = "",
        backend: Annotated[str, Form()] = "",
    ):
        book = find_book(session, slug)
        form = {
            "cover": cover,
            "palette": palette,
            "chatbot": chatbot,
            "keyword": keyword,
            "related": related,
            "backend": backend,
        }
        try:
            inputs = ListingInputs(keyword.strip(), _lines(related), _lines(backend))
            book_cfg = book_config(config, book)
            exported = export_book(
                session,
                book,
                book_cfg,
                spec_for(book),
                rules,
                screens,
                per_page(book_cfg),
                cover_choice(book, cover, palette, chatbot),
                inputs,
                out_root / book.slug,
                root,
            )
        except ValueError as error:
            return book_page(request, session, book, form=form, export_error=str(error))
        steps = upload_steps(
            exported.listing, book.author, book.large_print, story=bool(book.story_pack)
        )
        return book_page(
            request, session, book, form=form, export_ok=True, listing=exported.listing, steps=steps
        )

    @app.get("/books/{slug}/files/{name}")
    def download(session: Db, slug: str, name: str):
        book = find_book(session, slug)
        if name not in EXPORT_FILES:  # a fixed list, so no path the browser sends is ever opened
            raise HTTPException(status_code=404)
        path = out_root / book.slug / name
        if not path.is_file():
            raise HTTPException(status_code=404)
        # A PDF opens in the browser's viewer (the "Open interior.pdf" link); the rest download.
        disposition = "inline" if name.endswith(".pdf") else "attachment"
        return FileResponse(path, filename=name, content_disposition_type=disposition)

    return app
