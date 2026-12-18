# Architecture: Puzzle Book Factory

How the app is built. For what it must do, see [REQUIREMENTS.md](REQUIREMENTS.md); for the order of work, see [ROADMAP.md](../../docs/ROADMAP.md).

---

## 1. Overview

A single local Python app. The CLI (Claude Code's path, ADR 0013) and the web page (review and the fallback paste) both call the same pipeline; `serve` starts the page.

```mermaid
flowchart LR
    R[Research<br/>owner-taken screenshots · saved pages] --> N[(Niches)]
    N --> B[Book builder<br/>sections · trim · pages]
    B --> C[Content<br/>prompt out, reply in from Claude Code via the CLI or an outside chatbot pasted in, or hand-typed]
    C --> V[Validate lists]
    V --> P[Puzzle plugins<br/>generate]
    P --> L[Layout + PDF<br/>interior.pdf]
    B --> CV[Cover<br/>cover.pdf]
    B --> LS[Listing<br/>title · keywords · description]
    C -. provenance .-> PR[(Provenance log)]
    CV -. provenance .-> PR
    LS -. provenance .-> PR
    L --> G{Compliance<br/>disclosure · similarity warning}
    CV --> G
    LS --> G
    PR --> G
    G --> E[Export<br/>out/&lt;slug&gt;/]
    E --> K[Manual KDP upload]
    K --> Q[mark-published<br/>weekly quota]
```

## 2. Stack

| Concern | Choice | Why |
|---|---|---|
| Language | Python 3.12+ | Strong PDF and data libraries; one language end to end |
| Web | FastAPI + Jinja2 templates + HTMX | Server-rendered pages with no separate frontend build (ADR-3) |
| Storage | SQLite via SQLModel | One file, no server, enough for a single user |
| PDF | ReportLab | Precise point-level drawing for grids and print sizes |
| PDF checks | pypdf | Checks page count, page size and embedded fonts in tests |
| LLM | **Claude Code through the CLI** (ADR 0013): the app renders a structured prompt, Claude Code writes the reply to a file, and the app parses the JSON. **Copy-paste** to an outside chatbot stays as the fallback (ADR-7), through the same module | Budget: no paid API, and the app itself makes no model call. Themed word lists, clues, listing copy. A direct API client stays possible behind the same module |
| Config | `config.toml` (`.env` only if a secret is ever needed) | KDP rules change, so they live in config (NFR-3) |
| Tests | pytest | |

## 3. Module layout

```
puzzlebook/
  config.py            # loads config.toml (no .env is read); KDP rule values live there
  core/
    models.py          # SQLModel tables + pydantic DTOs (§5)
    books.py           # the one door for creating a book, for the CLI and the web page; `book_config` gives a book's own trim and type scale (ADR 0035)
    db.py              # opens the SQLite file; schema version guard (PRAGMA user_version) and append-only triggers on the provenance log
    migrations.py      # backs up and upgrades an older database file (ADR 0011)
    layout.py          # trim/bleed/margins, PagePlan (§6); `plan_pages` takes an optional `StoryShape` and with none gives the plain word search plan; `PageGeometry` carries the book's `TypeScale`
    line_floor.py      # `LineFloorCanvas`, the interior canvas: no line under `kdp.preflight.min_line_pt`
    type_floor.py      # ADR 0035: `FloorCanvas`, a canvas that refuses text under a large print book's floor
    story_shape.py     # ADR 0019 item 5: plain data for the story pages (mysteries, per-puzzle letter and box) and the printed page total; no plugin or pack import
    story_pages.py     # draws the story pages (how to play, case board, verdict, final puzzle, hints, final answer, and with narrative text a prologue, an opening per case, reveals, the epilogue and a beat under each puzzle note) from `StoryShape`; the wording is `StoryShape.wording` (`StoryWording`, built-in text unless a pack has a `[pages]` section)
    seeds.py           # per-puzzle seed from (book, section, puzzle) (§4)
    build.py           # interior pipeline: plan pages, generate puzzles, render
    pdf.py             # ReportLab document assembly, fonts, page numbers
    detective_style.py # detective-file decorations for story-book interiors, drawn in code
    scene/             # story-book desk scene: props drawn in code; svg_art.py draws traced grey art (ADR 0024)
    cover.py           # spine/cover math (spine width, panel geometry)
    text_art.py        # code-drawn ASCII ornaments (divider, diamond) from the book seed; source "algorithm", no AI disclosure
    cover_pdf.py       # type-only cover.pdf: 3 templates (band, frame, tiles), 9 palettes (3 bright ones for `pop`); the fallback, used by `export --renderer reportlab`
  design/
    cover_html.py      # ADR 0015 C1, built: fills `templates/<id>/cover.html.j2` from `cover_geometry`, has Edge print it 2 pt oversize, crops to the exact KDP size; templates `band`, `story` (dark, art on top), `pop` (flat bright field, title on top, art on an outlined card; solid colours and one two-stop gradient, no alpha or blur) and `full` (one flat composition over the whole front under a plain title zone, ADR 0028), with the per-book design folder (ADR 0020). `export` builds this cover by default and `html-cover` builds it alone; `cover_fingerprint` is the design hash recorded in provenance
    design_folder.py   # ADR 0020: loads assets/books/<slug>/; the font and art licence gate
    flat_style.py      # ADR 0023: the checks for the flat cover style
    colour.py          # contrast and colour-difference measures those checks use
    full_check.py      # ADR 0028: has Edge draw a `full` cover's art alone and reads the pixels (Pillow, imported only here): title zone and type over art are errors, trim edge and fold are warnings
    texture.py         # seeded vector texture for the story template
    templates/         # cover templates: band, full, pop, story
    interior_art.py    # ADR 0024, 0029: the opt-in and licence gate for traced interior art: a story pack's tag objects, a book's case pictures and case scenes
    character.py       # ADR 0029: the licence gate for a series character's folder (`check-character`); case prompts and builds with scenes run it
    companion.py       # ADR 0032: the licence gate for a book's companion in assets/books/<slug>/companion/; scene prompts, scene jobs and builds with scenes of a companion pack run it
    rig.py             # ADR 0036: the gate for a character's rig in assets/rigs/<id>/ (parts, pivots, licences, likeness); `video-pack` runs it and shows the rig in `assets.characters`
    pose.py            # ADR 0040: poses and expressions (assets/rigs/*.toml), the composer that turns joint angles into path data, and the sprite sheet page
    video_art.py       # ADR 0042: the gate for a book's assets/books/<slug>/video/: the owner's video approvals of case pictures, and the case backgrounds with the owner's likeness record
    kit.py             # ADR 0040: the suspect kit in assets/rigs/kit/ (swappable heads and bodies within a group (ADR 0041), colour variants, greys, the owner's record on the kit sheet)
    edge.py            # finds msedge.exe, prints a local HTML file to PDF or draws it to PNG with no network (host resolver blocked), fresh profile, timeout
  puzzles/
    base.py            # PuzzleType protocol, ContentSpec, registry (§4)
    wordsearch.py      # v1 plugin
    timeline.py        # root ADR 0012: put 4 to 7 events in order from clues that leave one order; registered; its `words` content is the events; the solver is `contract/pack_contract/timeline.py`; not in the video pack yet
    casefile.py        # ADR 0019 grid step: word search with a missing word and a hidden clue; registered; `book_spec` gives a story book `type_id="casefile"` and `core/build.py` hands it the missing word and clue
  story/
    solver.py          # ADR 0019: the closed fact grammar and a plain-Python solver; a mystery is accepted only when its facts leave one answer
    pack.py            # loads and validates a story pack (TOML in `puzzlebook/stories/`, never edited once used); renders a clue from a fact; an optional `[pages]` section holds the story pages' printed wording (`cruise.v3`, ADR 0021)
    finale.py          # seeded matching that gives each puzzle its own box of the final puzzle
  content/
    llm.py             # the ONLY door for model-written content (Claude Code or a chatbot): renders prompt templates, ingests replies (pasted or from a file); writes provenance
    prompts/           # `voice-style.v1` is added to every case prompt before its reply instruction (docs/voice-style.md), and the saved template id names it. Versioned prompt templates (one per ContentSpec kind, plus `cases-finale.v1` to `v4` and `cases-mystery.v1` to `v5`; v2 for a story pack with `[narrative]`, v3 with a `character` (ADR 0029), v4 with `[outline]` (`eras.v3`, ADR 0031), v5 for a mystery of a pack with `[rich]` (`cruise.v4`, repository ADR 0009: motive, window and method lists, a second fact per clue, herrings and deduction steps, a cap on clue letters); `illustrations.v1` for the case picture objects, ADR 0024; `scenes.v1` and `scene-image.v1` for case scenes, v2 of both for a pack with `[companion]`, ADR 0032), with an id and a hash
    research.py        # research brief checks that need no database: queries, source URLs, access date (ADR 0016)
    wordlists.py       # validation rules (FR-31)
    store.py           # reads saved lists (`saved_items`: kind wordlist only) cases (`saved_cases`) and picture phrases (`saved_illustrations`); book-wide repeat and duplicate sub-theme checks (writes nothing)
    cases.py           # ADR 0019: checks for a case reply with no database or prompt (board, one-answer solver, missing words, hints, a dry run of each grid, final-puzzle boxes), and for a picture phrase reply (ADR 0024); llm.py calls it
    story_book.py      # ADR 0019 item 5: turns a story book's saved lists and cases into case file puzzles and a `StoryShape` (boxes and letter positions come from the book seed); pure, no session
    story_setup.py     # `set_story_pack`: saves `Book.story_pack` after refusing a pack the book cannot use; not a model door
    manual.py          # the hand-typed door and list edits: always source="human"
  research/
    snapshot.py        # built: the strict screenshot snapshot (counts and bands, no listing data) and its checks (ADR 0014)
    scoring.py         # built: snapshot → score from four signals, pure; ranks niches, predicts no sales
    store.py           # built: one snapshot per niche in Niche.signals, no migration
    report.py          # built: ranked table, a Combinations section, and out/research/report.md
    charts.py          # built: reads saved Best Sellers and New Releases pages, stores nothing (ADR 0022)
    search.py          # built: drafts a snapshot (bands only) from a saved search page, stores nothing
    combinations.py    # built: finds A + B -> C among stored keywords and scores them, pure (ADR 0014 amendment); `Book.niche_id` is set by `new-book/set-book --niche`
    themes.py          # built: the strict chart-theme reply and its files in research/themes/ (ADR 0039)
    pairs.py           # built: seeded draw of niche pairs never drawn before, appended to research/pairs.md
    importers.py       # not built: CSV → Niche (Book Bolt, Publisher Rocket, Trends)
    trends.py          # not built: Google Trends CSV import only (no API, no network)
    seasonal.py        # not built: event calendar + lead time
  listing/
    categories.py      # the KDP category guidance written into listing.md
    print_setup.py     # the KDP print settings written into listing.md
    templates.py       # built: subtitle, 7 keywords and description from templates; owner inputs checked against KDP limits (config) and the trademark/profanity screens; no chatbot, no stored table
  compliance/
    provenance.py      # append-only log per book
    disclosure.py      # provenance → KDP answers
    similarity.py      # built: warns when a book is close to a submitted one by theme or word overlap (ADR 0018); a warning only
    quota.py           # built: weekly slot accounting, pure (ADR 0017)
    publishing.py      # built: records a submission, counts slots, refuses a full week (ADR 0017)
  stories/             # story packs (TOML)
  content/real_names.py # reads the owner's `assets/books/<slug>/real-names.txt`; `check-cases` and `save-cases` refuse a story that matches it (repository ADR 0009)
  assets/blocklists/   # trademark and profanity files
  assets/interior_art/ # traced tag art per story pack (ADR 0024)
  assets/characters/   # a series character: colour master, grey poses, licence and reference files (ADR 0029)
  assets/fonts/        # embedded TTFs (Atkinson Hyperlegible, Bebas Neue, Oswald; all OFL) with their licences and fonts.toml (ADR 0020)
  stage.py             # built: `book_stage` names where a book is (brief, names, lists, cases needed, export, upload, published) and the one next command; read-only, used by `status`
  preview.py           # built: the `preview` command; exports a database copy from a scratch root into a new folder under previews/ (the default, ADR 0025) or outside the project, with and without interior art (`--pack-art` and `--case-art` try candidate art that is not installed); the project's database, designs/ and out/ are only read
  export.py            # built: writes the six files of out/<slug>/; validates everything first; export is allowed at any time; the quota is enforced by `mark-published` (ADR 0017) and the similarity check only warns (ADR 0018)
  video_pack.py        # built: the `video-pack` command; writes the whole-book pack, or one pack per case marked `video`, beside a current export (or a published book's export that only a cover change made stale) for the video project (ADR 0027, ADR 0034, ADR 0038); writes only pack files
  video_case.py        # built: cuts one case's pack from the book's pack and draws its 1920x1080 picture with Edge (ADR 0038)
  video_status.py      # built: the `status` line that says whether written packs are stale or missing (ADR 0038)
  case_notes.py        # built: the `case-notes` command's files in book/designs/<slug>/case_notes/; only `video-pack` reads them (ADR 0038)
  cold_open.py         # built: the `cold-open` command's fact sheets in book/designs/<slug>/cold_open/, their checks against the saved case, and the fake-out pick (ADR 0043)
  web/                 # built: one-book page for review and the fallback paste (create, prompt and paste, typed lists, edits, build, export); no niche screens, previews or regenerate yet
    app.py             # create_app(): FastAPI routes; calls the same pipeline as cli.py and holds no book logic; stateless forms, errors shown with status 200 so htmx swaps them
    guard.py           # local-server guard: Host allow-list and the POST origin check (ADR-10)
    templates/         # base, index, book (Jinja, autoescaped); htmx swaps #book-main
    static/            # htmx 2.0.11 (vendored, 0BSD licence beside it), app.js (copy buttons), app.css
  cli.py               # every command (FR-91; `puzzlebook --help` lists them); serve binds 127.0.0.1 only
tests/
config.toml
```

**Dependency rule:** `web/` and `cli.py` call into the pipeline. `core/` never imports `puzzles/` directly, only the registry. `content/llm.py` is the only module that builds prompts or accepts a model reply.

## 4. Puzzle plugin contract

```python
# puzzles/base.py
@dataclass(frozen=True)
class ContentSpec:
    kind: Literal["words", "word_clue", "case"]   # shape of themed content needed
    per_puzzle: int                       # e.g. 15 words
    min_len: int
    max_len: int

class Puzzle(BaseModel):
    type_id: str
    seed: int
    params: dict
    data: dict          # plugin-specific (grid, placements, …)

class PuzzleType(Protocol):
    id: str                                   # "wordsearch"
    name: str                                 # "Word Search"
    content_spec: ContentSpec | None          # None → needs no themed content (sudoku, maze)
    params_model: type[BaseModel]             # grid size, difficulty, directions…
    puzzles_per_page: int                     # usually 1
    solutions_per_page: int                   # packed, e.g. 4 to 6 for word search
    def generate(self, params: BaseModel, content: list | None, rng: Random) -> Puzzle: ...  # content = this puzzle's own sub-theme list
    def render(self, puzzle: Puzzle, canvas, box: Rect, solution: bool) -> None: ...

REGISTRY: dict[str, PuzzleType] = {}
def register(pt: PuzzleType) -> PuzzleType: ...
```

- The pipeline reads `content_spec` to decide what prompt to render (or what to ask the owner to type). A plugin never sees a prompt or a reply.
- `render` draws into a box it's given, so the layout engine controls page geometry and plugins stay unaware of print sizes.
- `rng` is seeded by the pipeline from a hash of the tuple `(book_seed, section_index, puzzle_index)` (sha256, first 8 bytes as an int), so builds are reproducible (NFR-2). A plain sum would collide: section 0 puzzle 1 and section 1 puzzle 0 would share a seed.
- Plugins are loaded by importing `puzzlebook.puzzles` (each module registers itself). See ADR-2.

### Adding a puzzle type (checklist)
1. Create `puzzles/<type>.py` implementing `PuzzleType` and calling `register(...)` at import.
2. Add it to `puzzles/__init__.py`.
3. If it needs a new content shape, extend `ContentSpec.kind` and add a prompt plus validator in `content/`.
4. Write tests: same seed gives the same output, the solution matches the puzzle, and rendering fits inside the box.
5. No changes to `core/`.

### Word search (v1)
- Place words longest first. Try random direction and start positions (directions set by difficulty: easy = →↓, medium adds ↘, hard adds all 8). Retry with a new seed if a word can't be placed. Fill empty cells with random A–Z.
- `data`: `grid: list[str]`, `placements: [{word, row, col, dr, dc}]`.
- The solution render circles or highlights placements on the same grid.

## 5. Data model

```mermaid
erDiagram
    NICHE ||--o{ BOOK : "becomes"
    BOOK ||--|{ SECTION : has
    SECTION ||--|{ PUZZLE : has
    BOOK ||--o{ CONTENT_ITEM : uses
    CONTENT_ITEM ||--|{ PROVENANCE_EVENT : "history"
    BOOK ||--o| LISTING : has
    BOOK ||--o| PUBLISH_SLOT : "uses"
```

Built tables: Book (with `theme`, `grid_size`, `human_only`), ContentItem (with `position` and a folded `subtheme_key`, unique per book), ProvenanceEvent (sources `llm` and `human`), Niche (schema version 2; `research import` stores one snapshot per niche in `signals`), NameEvent and ResearchBrief (version 3), and PublishEvent (version 4). Schema version 6 adds `Book.trim` (nullable, a key of `[layout.trims]`) and `Book.large_print` (default false) (ADR 0035). Schema version 5 adds `Book.story_pack` (nullable) and uses ContentItem kind `case` for the story layer (ADR 0019): `position` 0 is the finale (`{phrase, confession}`) and 1..n are the mysteries (`{port, suspects, places, items, solution, clues, missing_words, hints}`, clues as facts of a closed grammar); `saved_items` returns word lists only, so every list reader ignores them. Kind `illustration` (ADR 0024, no schema change) holds `{object}` for mystery `position`. Section, Puzzle and Listing are not built. Until they are, the cover choice (template, palette) and the listing inputs (keyword, 2 related terms, backend keywords) are `export` flags, recorded in `book.json` and not in the database.

| Entity | Key fields |
|---|---|
| Niche | keyword, puzzle_type, two related terms, status, book_searches, book_grade, amazon_result_count, signals (JSON) |
| Book | slug, niche_id, trim, paper, page_count (setting), seed, cover_template, colours, price, isbn_choice, status |
| Section | book_id, order, type_id, count, params (JSON) |
| Puzzle | section_id, index, subtheme, seed, data (JSON) |
| ContentItem | book_id, kind (wordlist/clues/description/cover_image/…), category (text/image/translation), value (JSON), subtheme_event_id (nullable; the name event that gave its sub-theme) |
| NameEvent | kind (subthemes/niches), book_id, source (llm), model, template_id/hash, prompt_hash, prompt, raw_reply, names (JSON), diff, timestamp. Append-only (ADR-11, ADR-12) |
| ResearchBrief | book_id, queries (JSON), sources (JSON, URLs), accessed_on, vocabulary (JSON), model (self-reported), timestamp. Append-only; the latest row is in force (ADR-16) |
| ProvenanceEvent | content_item_id, source (human/llm/algorithm/stock), model, prompt_hash, prompt, timestamp, actor, diff |
| Listing | book_id, title, subtitle, keywords[7], description, categories |
| PublishEvent | book_id, format, published_on (UTC date the owner submitted), asin (optional), timestamp. Append-only; the latest row per (book, format) is in force; a slot is the book in that week (ADR-17) |

**Source of truth.** SQLite holds the working state. `book.json` is an export snapshot that can be re-imported to rebuild; if the two disagree, the database wins until a re-import is run on purpose.

## 6. Book pipeline and page plan

1. **Plan pages** (`layout.PagePlan`): front matter (title page, copyright, how-to-play) → puzzles in section order → solutions in the same order, packed `solutions_per_page` to a page → back matter (thank-you / review request). Pad with blank or notes pages to reach the target page count (M1: 80–100). The total must be even.
2. **Content:** for each puzzle whose plugin has a `content_spec`, get its sub-theme list (one prompt per sub-theme batch: Claude Code answers it through the CLI, or you copy it to an outside chatbot and paste the JSON reply back, or it is hand-typed), validate it, and let the owner edit it. Every step writes provenance.
3. **Generate** puzzles with seeded RNG.
4. **Render** `interior.pdf`. Page size = trim + bleed. Content stays within the safe margins from config.
5. **Cover:** `width = 2·bleed + 2·trim_w + pages·spine_factor[paper]`, `height = trim_h + 2·bleed`. Render the chosen template.
6. **Listing:** fill templates from the keyword, related terms and the actual counts from the PagePlan.
7. **Compliance** (§7). Export stops on input that fails validation. The similarity check only warns, and `mark-published` enforces the weekly quota.
8. **Export** (§8).

## 7. Compliance design

**Provenance at the boundary.** `content/llm.py` is the only path for model-written content. When a reply is saved (from a reply file or a paste), it writes a `ProvenanceEvent(source="llm", model, prompt…)` *in the same transaction* as the content it saves. `model` is `Claude Code (<model id>)` when Claude Code saved it, or the chatbot name the owner reports; either way it is self-reported and the app cannot verify it. The event also keeps the template id, the prompt hash, the rendered prompt and the raw reply. UI edits add `source="human"` events with a diff. Generated grids are `source="algorithm"`.

**Content round trip.** Render the prompt (niche + content spec + output schema), then the reply comes back by one of two paths: **(main)** Claude Code runs `prompt`, writes the reply to a file and runs `check-reply` then `save-reply`; **(fallback)** you copy the prompt into an outside chatbot and paste its reply on the web page or into the CLI. Both go through strict JSON parse and validation (FR-31) → errors are shown, never repaired silently → saved with provenance → you can edit. Prompts carry no personal data. **Research first (ADR 0013, 0016):** `content/llm.py` renders no prompt for a book that has no stored research brief (`BriefMissing`, "run research first"), on the CLI and on the web page alike. The brief (search queries, at least 3 different source URLs, access date, vocabulary of 1 to 3 word entries) comes in as strict JSON through `research-brief --file`, is checked and stored append-only, and its vocabulary goes into the `words.v3` and `subthemes.v2` prompts, so the stored prompt carries the research. The owner reads it with `research-brief --book <slug>`.

**Research in claude.ai (ADR 0039).** `research prompt brief|snapshot|themes` prints a fixed prompt from `content/llm.py`. You run it in claude.ai and bring the reply back: `research-brief --file` for a brief, `research import` for a snapshot, `research themes` for chart themes. Claude Code's own research stays as the fallback. The guard hook asks for a session web search only when an agent saves a brief whose writer is not claude.ai. `research pairs` draws new pairs from the stored themes into `research/pairs.md`. Themes and the ledger are tracked in git and write no database event.

**Concept handoff and pre-flight.** `research prompt concept` and `research concept --file` follow the same pattern. One concept is one tracked file in `research/concepts/` (`research/concepts.py`), and its status lives there, not in the database. `new-book` requires an approved concept when it writes to the configured database; a `--db` elsewhere is a scratch book. `preflight` (`compliance/preflight.py`, `compliance/pdf_facts.py`) reads the exported files and reports; the book page shows the same list. The owner's Previewer record is `previewer-approvals/<slug>.json`, git-ignored.

**Partial save.** A reply-level error (no or broken JSON, extra keys, sub-themes that do not match the prompt, too long) rejects the whole reply. Otherwise each list is judged alone: lists that pass are saved, and a follow-up prompt is printed for only the ones that failed or clashed with the book (sub-theme already saved, or a word past `content.max_word_repeats`). Saved lists and their events are written in one transaction.

**Append-only log.** SQLite triggers refuse UPDATE and DELETE on `provenanceevent`, so the evidence behind a disclosure cannot be edited by app code. `nameevent` has the same triggers. A database from an older build is backed up and upgraded step by step (`core/migrations.py`, ADR-11); a newer or unknown `user_version` is refused.

**Sub-theme names (ADR-12).** `content/llm.py` also renders the `subthemes` prompt and parses its reply. The accepted names are stored on one `NameEvent(source="llm")`. A list saved later, through either door, whose folded sub-theme matches a stored name gets `subtheme_event_id`, and `provenance.py` adds that name as a text first draft, so the disclosure says "yes" even for hand-typed words.

**What this control cannot do.** The reply door (paste or reply file) always records `llm`, and the hand-typed door records `human`. If model text, from Claude Code or a chatbot, goes through the hand-typed door, the disclosure would be wrong. The app cannot detect that, so the UI keeps the two doors separate and labelled, and offers no way to relabel a replied item. Claude Code is told not to use the hand-typed door for its own content (ADR 0013); a PreToolUse hook (the repository root's `.claude/hooks/guard_commands.py`) denies `puzzlebook type-list` run by an agent when the command has no `--db` option; `edit-list` stays allowed. It is text matching, not a boundary: an agent can pass `--db` pointing at the real file. A PostToolUse hook (`research_marker.py`) records each `WebSearch` query and `WebFetch` URL for the session in the system temp folder, and the same guard denies an agent's `research-brief --file` save in a session with no such record, unless `--chatbot` names claude.ai (`--db` does not exempt it; ADR 0039). That proves a search tool ran, not that its results were used, and a claude.ai writer name is taken on trust. Whether a subagent's call carries the parent's `session_id` was not confirmed in the hooks reference; if it does not, the guard errs toward denying.

**Disclosure derivation** (`disclosure.py`), applying the draft-one rule:

| Category | Answer "Yes, AI-generated" when… |
|---|---|
| Text | any text ContentItem's **first** event is `llm` (word lists, clues, title, description, how-to text). KDP's guidelines apply to "book content, including title, cover art, and product description", so listing text counts. The description is template-filled by default, so it does not trigger "yes" on its own. |
| Images | any image ContentItem's first event is `llm`/AI tool (cover art, page decorations) |
| Translations | any translated item's first event is `llm` |

Later human edits never flip a "yes" to "no" ([KDP Content Guidelines](https://kdp.amazon.com/en_US/help/topic/G200672390)). The output is `disclosure.md`, with the answers plus the item list behind each one.

**Cover fonts and art (ADR 0020).** `design/design_folder.py` loads `assets/books/<slug>/` (design.toml, art SVG, LICENCES.toml). It refuses a font not listed in `assets/fonts/fonts.toml`, art with no entry or a licence outside the allowed list, and an SVG with a script, raster, or outside link. This proves a licence is recorded, not that it is true; the entry names its source. The design hash is part of the cover-design provenance key.

**Traced model art and flat covers (ADR 0023).** Art licensed `model-traced` must list each traced object (model, an allowed model licence, seed, prompt, reference image in `assets/books/<slug>/reference/`, tracer); parts under another licence are refused, and the references are part of the design hash. The image model is an outside tool (`tools/image_art/`); the app never calls it. With `style = "flat"`, `design/flat_style.py` also refuses outlines, effects, fills outside `art_palette`, low text contrast, art too close to the background and a clue colour that is not set apart.

**Whole-cover compositions (ADR 0028).** A model draft may be a whole cover, traced or redrawn by hand over it. Each part then says `scope = "composition"` and its `method`, and the art needs an `[asset.likeness]` record signed by the owner. Interior art refuses a composition part. The record is checked by `design/design_folder.py`. A composition usually goes on the `full` template: the art covers the front from the spine fold to the outer bleed, under the title zone and over the `pop`-style rays. `design/full_check.py` draws the art without text in Edge. It refuses art in the title zone, and a colour behind the subtitle or author line with less than 3:1 contrast. It warns about art at the trim edges or the spine fold. `export` runs this check before it writes a file. Starter designs are in `assets/styles/`. No book uses one yet.

**Story outline (ADR 0031).** A pack with `[outline]` (`eras.v3`) has the finale reply plan one thread, its payoff and a setting, premise and step for each mystery. Each mystery prompt gets its part and every step. A mystery's `port` must equal its planned setting. The outline is not printed.

**Series character (ADR 0029).** A character folder in `assets/characters/<id>/` holds `character.toml`, a colour `master.svg`, grey `pose-p<n>.svg` files, `LICENCES.toml` and `reference/`. `design/character.py` refuses a file with no `model-traced` entry, a part that does not name the character, a changed master reference picture, art outside its palette, and a master with no `[asset.likeness]` record signed by the owner. `check-character` runs it. A story pack names its character with `character = "<id>"` (`eras.v2`). Its finale and mystery prompts are v3: they say the detective is an adult woman and give the character's description sentence. Its scene prompts and a build with case scenes run the gate too. The cover does not use a character yet.

**Interior picture art (ADR 0024).** A story book opts in with `assets/books/<slug>/interior/LICENCES.toml`; without it the interior draws all its props in code. `design/interior_art.py` then loads two kinds of art: a pack's tag objects, `assets/interior_art/<pack id>/<tag>.svg` (14 for `eras.v1`), and a book's case pictures, `assets/books/<slug>/interior/case-<n>.svg`, for the mysteries that have an opening page (a pack with `[narrative]`; there is no finale picture). A book on a pack with a character may also have case scenes (below). Each folder has its own `LICENCES.toml` and `reference/`, and both pass one gate: only `model-traced` entries, the SVG and flat checks against six greys, and `core/scene/svg_art.py`, which draws absolute M, L, C, Z and `translate` and refuses anything else. Anything else in a book's `interior/` folder stops the build. A case picture is drawn centred under its opening text, its longest side at most 216 pt (3 in); under 108 pt the build refuses. A tag with no art keeps the code drawing, a mystery with no picture keeps the plain page, and the build lists both. Art that is used is recorded as an images item with an `llm` event before the build. The check does not judge whether an outer edge is dark enough, or whether a picture hints at an answer.

**Case scenes (ADR 0029).** `assets/books/<slug>/interior/scene-<n>.svg` is a whole 4:3 picture of the series character for mystery `n`, in the six greys. It replaces that mystery's case picture: a mystery with both files stops the build. The gate adds to the interior art gate. The entry needs a part with `scope = "scene"` and the pack's `character`, and an `[asset.likeness]` record. The owner signs it, or Claude signs it as `claude` after a fixed check, with the interior-art skill's `sign_scene.py` (ADR 0030). The gate refuses `claude` on a composition cover and on a character master. The pack must name a character, and its folder must pass `load_character`. Cover art and character art refuse the scene scope, and no other interior file may hold it. `core/story_pages.py` draws the scene under the opening text, at most 360 x 270 pt (5.0 x 3.75 in); under 252 pt (3.5 in) wide the build refuses. The page plan and page count do not change. The art hash covers the scenes and the character folder; a book without scenes keeps the hash it had. The images item lists the scene numbers. The gate does not judge likeness, lettering in the picture, black share or a hint at an answer.

**Rich pack with a character (ADR 0029, amendment 2).** A `[rich]` pack may name a `character` (`wintermere.v2`); it still may not use `outline`. Its cases take the prompt `cases-mystery.v7`, or `v8` with a prologue. `set-story` moves a book with saved cases only to a pack that differs in `id` and `character` alone, from a pack with no character, and never after a publish event. Posed scenes may take another kit folder (`pose_scene.py --kit ../assets/rigs/kit-1893`).

**Book companion (ADR 0032).** A pack may add `[companion]` (`id` and a one-line `role`) to its `character` (`haunted.v1`, a ghost dog). The book then needs `assets/books/<slug>/companion/`: `companion.toml` (the fields of `character.toml`), a colour `master.svg`, a grey `grey.svg`, `LICENCES.toml` and `reference/`. `design/companion.py` refuses a missing or extra file, a part that does not say `companion = "<id>"`, a changed master reference picture, art outside its palette, and a master with no likeness record signed by the owner. Scene prompts and jobs use `scenes.v2` and `scene-image.v2`, and a job names two reference pictures: the character's grey pose, then `<slug>_<id>_grey.png`. A scene's part must name the pack's companion, and a scene of a pack without one may name none. The art hash then covers the companion folder. The gate does not judge whether the companion in a scene looks like its master or hints at an answer.

**Case scene descriptions (ADR 0029).** `content/llm.py` renders `scenes.v1` (theme, each mystery's port and opening, the rules; no solution) and takes strict JSON with one description per mystery, at most 240 characters, through the same screens as the phrases. Each is a `text` item of kind `scene` with an `llm` event. A corrected description is a new item with a revision in its key, and the latest counts; a correcting reply may name some mysteries only. `scene-jobs` prints image jobs for `tools/image_art/generate.py` from the saved descriptions, the style text `scene-image.v1` and the character sentence. The app calls no image model. Human-only books and books without a research brief get no prompt. As for the phrase commands, the research gate does not cover these; nor does the backup gate, because a description can be corrected. A correction saved after an export does not mark the export out of date: export again so that `provenance.json` lists it.

**Case picture phrases (ADR 0024).** `content/llm.py` renders `illustrations.v1` (theme, each mystery's port and opening, the rules; no solution) and takes strict JSON with one object phrase per mystery, at most 60 characters. A phrase naming its mystery's culprit, place or item is refused (whole names only, so a plural passes), as are hidden and control characters. All phrases are saved at once as `text` items with `llm` events, and cannot be replaced. Human-only books and books without a research brief get no prompt. The phrases are not printed and not in `book.json`; they are in the events (`provenance.json`). The agent hook denies `save-illustrations` on the real database without a recent backup, as for `save-cases`; the research gate does not cover these commands.

**Similarity** (`similarity.py`, ADR 0018): compare the book to every *other submitted* book (one with a `PublishEvent`). Same folded theme → warn. Jaccard resemblance, or the share of this book's words found in the other (containment), at or above `config.similarity.word_overlap` (default 0.5, our own guess, no KDP source) → warn. Words are compared in grid form over all saved lists; a book with no words is judged on theme alone. It only warns: `status`, `export` and `mark-published` print it and the book page shows a sentence; nothing is refused and there is no switch to turn it off. **Not built:** the cover template and palette comparison, because the cover choice is not stored.

**Quota** (`quota.py`): count distinct books per format with a `PublishEvent` in the current window (`config.kdp.quota`: `per_format_per_week = 2`, reset Sunday 00:00 UTC, from KDP's own page, ADR 0017). Export is allowed at any time; `mark-published` refuses a full week, with no override, and `status` shows the slots left. The queue (Phase 5) will show remaining slots.

## 8. Export contract

```
out/<slug>/
  interior.pdf       # trim + bleed, fonts embedded
  cover.pdf          # full wrap
  listing.md         # title, subtitle, 7 keywords, description, suggested categories
  disclosure.md      # KDP AI answers per category + evidence
  provenance.json    # full event log ("receipts")
  book.json          # everything needed to rebuild (seeds, params, content)
  video_pack.json    # optional, written only by `video-pack`, for a book with no cases; not for KDP
  video_pack/        # optional, case-<nnn>.json and .png, one per case marked video (ADR 0038), its sprite sheets (ADR 0040), its background picture (ADR 0042) and its cold open sheet `case-<nnn>-cold-open.md` (ADR 0043); not for KDP
```

The video pack (`format_version` 5) is for a separate video project and is not an upload file. A book with no cases gets `video_pack.json`. A case book gets `video_pack/case-<nnn>.json`, one per case that the owner marked `video` in `book/designs/<slug>/case_notes/case-<n>.toml` (`case-notes` writes those files). `video-pack --book <slug>` refuses unless the export is current, the publish record has an ASIN and, for a case book, every printed case is marked, at least one is `video` and at most half are. The one exception to a current export is a published book whose saved cover would not be rebuilt while everything else `status` compares still matches: then `assets.cover_pdf` describes the `cover.pdf` in the export folder with a null `licence`, `cover_art` is omitted, and the command says why (ADR 0034). Nothing stores a hash of the published cover, so the owner confirms that file. Keys are sorted, UTF-8, strict JSON.

Every pack holds `book` (`slug`, `title`, `theme`, `grid_size`, `difficulty`, `seed`, `amazon_url`, `series_line` or null, and the whole book's `puzzle_count` and `mystery_count`), `export` (sha256 of `book.json` and `interior.pdf`), `puzzles[]` (`position`, `type`, `subtheme`, `words` in printed order, `grids[]`), `skipped[]` and `assets`. Each puzzle has exactly one `print` grid, which equals the grid in `interior.pdf` letter for letter (the command reads the PDF to check), and `video` grids of 12 easy, 13 medium, 15 hard and 17 hard that could be placed. A grid is `grid_id`, `source`, `size`, `difficulty`, `seed`, `rows` and `placements[]` (`word`, `row`, `col`, `dr`, `dc`). A `casefile` puzzle entry also has `mystery`, `missing_word` and `clue`.

A case pack holds only its own puzzles, and `story` with its own case and a finale cut to `detective` and `prologue`. It adds `export.notes_sha256` and `case`: `number`, `book_only_remaining`, `notes` (blank fields left out), `clues` in reveal order, `solution` and `chapters` (opening, one per puzzle, reveal, from stored story text only). Its `assets.case_art[]` entry has `mystery`, `png` and `video_use`: the command refuses a picture that `assets/books/<slug>/video/LICENCES.toml` does not approve, or that changed since the approval. When that folder holds `background-<n>.svg`, `assets.backgrounds[]` gives it with `mystery`, `png` (1920x1080), `licence` and `video_use`, and the command names each video case that has none (ADR 0042). Each video case also needs a cold open fact sheet, `book/designs/<slug>/cold_open/case-<n>.md`, that passes the checks in `cold_open.py`. The command copies it byte for byte to `case-<nnn>-cold-open.md`. The pack JSON does not mention it, and `status` compares the copy with the source (ADR 0043).

`assets` gives the cover PDF, cover art and case art with their sha256 and the `LICENCES.toml` that covers them. Paths are from the project root. For an export folder outside the project, the cover PDF and PNG paths are relative to the pack. When the book's story pack names a character that has a rig in `assets/rigs/<id>/`, `assets.characters[]` also holds that rig: `id`, `name`, `name_source`, `viewbox`, `full` and `parts[]` sorted by `z` then `part`, each with `pivot`, `parent`, `z`, `swap` and `rest`. Parts with one `swap` value are alternatives, and exactly one has `rest: true` (ADR 0036). A rig with hands, brows and split legs is posable: its entry also lists `poses` (joint turns, swaps and the parts drawn in `front`) and `expressions` (swaps). A case pack also holds its suspects, when the case notes give each one a kit `body` and `head`: parts of two kit figures, with a `recolour` map for the colour variant and the head's skin. For each posable figure `video-pack` renders a sprite sheet PNG beside the pack, `case-<nnn>-<id>.png` (ADR 0040). When the story pack names a companion that has a dog rig, `assets.characters[]` also holds it with `role` `companion`, its `poses` and no expressions. The command refuses a rig that was not cut from the book's companion master (ADR 0042). Every placement is checked against its rows, and `video_pack_checks.py` checks each finished document before anything is written. A failed check writes nothing. The command removes the files of a case now marked `book_only`, even when it then refuses. A case marked `made` has a finished video: the command writes no pack for it, checks no sheet, and neither rewrites nor removes its files. It counts toward the half, and `status` never calls its pack stale (ADR 0044). `clue_cells`, the final-puzzle boxes and the sentence task are open (ADR 0027). The two fixtures in `tests/fixtures/video_pack/` (a whole-book pack and a case pack) are the contract that the video project copies. `status` says when a written pack is stale or a `video` case has none.

`book.json` (`format_version` 3) holds the book fields, trim and paper, params, the saved lists, the cover record and the listing inputs. `interior_art` is the pack id, the book's design folder name and a hash, or null (format 3); the hash covers the licence files and the art and references of every tag object, case picture and case scene used, the character folder when there is a scene, and the companion folder for a scene of a companion pack; a book with no case picture or scene keeps the hash it had before them; `status` calls an export out of date when a build would now write a different entry, or the art no longer loads, and then names the problem. It also calls an Edge export out of date, naming the cause, when the same cover choice would now give another `fingerprint` or no longer loads (a design is looked for only in `designs/<design>`; the ReportLab cover is not compared). A `Note:` line, which changes nothing, says when an unpublished book's pack has tag art the book has not opted into; a `Case pictures: k of n phrases saved, m drawn` line, which also changes nothing, shows for a pack with `[narrative]`, and adds `; scenes: k of n described, m drawn` for a pack with a character. A story book adds a `story` entry (pack id and sha256, every saved case, and `printed_pages`); its `book.page_count` stays the planned puzzle section, and `status` compares the entry with the database to tell a stale export. `provenance.json` adds `final_puzzle_seed` to `algorithm`. The cover record has the same keys for both renderers: `renderer` (`edge` or `reportlab`), `template`, `template_version`, `palette` (null when a design has its own colours), `design` (folder name, never a path), `design_hash`, `fingerprint`, `edge_version`, `writer`. Format 1 had only `template` and `palette` and is read as ReportLab. Keys are sorted, so the same database gives the same bytes, except `edge_version` and the Edge cover PDF, which are not byte-identical (ADR 0015). `provenance.json` holds `events` (the log) and `algorithm` (puzzle seeds, ornament seed, the same cover record). There is no re-import yet; the database stays the source of truth.

`preview` writes review copies, not exports, to the git-ignored `previews/<slug>/<UTC time>/` (ADR 0025): `preview.db` (a copy of the database), a scratch root for each export, `out-noart/` and, when the build would use art, `out-art/`. `--pack-art <folder>` replaces the installed pack art and `--case-art <folder>` (laid out like a book's `interior/`, with its `LICENCES.toml`) replaces that folder in the `out-art` scratch root; neither is merged with what is installed, and candidates pass the same gate. `status`, the quota and disclosure never read them, nothing deletes them, and they are not uploaded.

## 9. Decision records

| # | Decision | Alternative rejected | Trade-off accepted |
|---|---|---|---|
| ADR-1 | **Personal tool, not SaaS** | Multi-user SaaS that competes with Book Bolt | No product income; in exchange, no auth, billing or support, and the first book ships far sooner. The core library is kept UI-independent so a SaaS stays possible later. |
| ADR-2 | **In-repo plugin registry** (modules call `register()`) | Entry-point plugins via package metadata, namespace packages, naming conventions ([PyPA, *Creating and discovering plugins*](https://packaging.python.org/en/latest/guides/creating-and-discovering-plugins/)) | Third parties can't ship plugins as separate packages; not needed for a personal tool. Moving to entry points later doesn't change the `PuzzleType` contract. |
| ADR-3 | **Server-rendered UI (Jinja + HTMX)** | React/Vue SPA + JSON API | Less rich interactivity in the browser; in exchange, one language, one process, no frontend build. |
| ADR-4 | **Disclosure worked out from provenance** | Manual checklist ticked by the owner at upload | All chatbot content must enter through one module (more coupling); in exchange, a wrong disclosure, the most account-threatening mistake (`docs/sources/6 …`), can't come from forgetting. |
| ADR-5 | **CSV import and manual entry for research** (search-suggestion lookups dropped, see ADR-8) | Book Bolt subscription as the only source; scraping Amazon search results | Competition data is weaker without Book Bolt; in exchange, no fixed cost, Book Bolt stays optional through import, and there's no scraping that risks Amazon's terms. |
| ADR-6 | **Rule values in config** | Hard-coded constants | Slightly more indirection; KDP changed the quota twice in 3 years, so updates must take no code change. |
| ADR-7 | **Copy-paste to external chatbots as the main content source** (owner decision, budget) | Paid Claude API client; scripting a chatbot's web page | Manual steps per book and a parser that must cope with messy replies; in exchange, no running cost and no key to protect. The provenance model name is owner-reported, so the disclosure relies on the two input doors staying separate. A direct API client can be added later behind `content/llm.py` as its own Decision. No ADR file or sources yet. **Amended by ADR 0013:** Claude Code is now the main author through the CLI; copy-paste to an outside chatbot remains as the fallback. |
| ADR-8 | **No external calls in v1** ([0008](decisions/0008-no-external-calls-v1.md)) | See the ADR | Weaker research signals; no outbound traffic |
| ADR-9 | **Profanity screen: better-profanity plus an owner file** ([0009](decisions/0009-profanity-screen-library.md)) | See the ADR | Mild words get flagged; an owner whitelist covers it |
| ADR-10 | **Local web stack and a guard for the local server** ([0010](decisions/0010-local-web-stack.md)) | See the ADR | Browsers sending no `Origin` or `Referer` are refused |
| ADR-11 | **Niche records and the first migration** ([0011](decisions/0011-niche-store-and-migration.md)) | See the ADR | The app alters the owner's file on open (backup first, no downgrade) |
| ADR-12 | **Chatbot sub-theme names count toward the disclosure** ([0012](decisions/0012-chatbot-theme-names-and-disclosure.md)) | See the ADR | Stricter than KDP's own wording on brainstorming |
| ADR-13 | **Claude Code as content author, with web research first** ([0013](decisions/0013-claude-code-content-author.md)) | See the ADR | Hook and gate lower mistakes but are not a sandbox; the niche term goes to a search engine |
| ADR-14 | **Market research from owner-taken screenshots, narrow snapshot** ([0014](decisions/0014-screenshot-market-research.md)) | See the ADR | A residual terms risk on Amazon's personal, non-commercial license; the score is our own heuristic (amended 2026-11-24: an `opening` signal and a configurable result-count share; 2026-11-27: recency counts ranked books only, which may read high) |
| ADR-15 | **HTML/CSS cover templates printed to PDF by Edge's command line** ([0015](decisions/0015-html-css-cover-renderer.md)) | Playwright (new dependency); CMYK conversion now | Tied to Edge; RGB only; builds not byte-identical; Claude-made templates make images "yes" |
| ADR-16 | **Research brief table and prompt gate** ([0016](decisions/0016-research-brief-store.md)) | JSON column on `book`; a file beside the database | Schema v3; the web fallback cannot make a prompt without a brief; checks are text matching |
| ADR-17 | **Publish record and weekly quota** ([0017](decisions/0017-publish-record-and-quota.md)) | A status column on `book`; blocking export at the quota | Schema v4; a record is the owner's word; no hook limits who records; the creation limit is not tracked |
| ADR-18 | **Similarity check on theme and word overlap** ([0018](decisions/0018-similarity-check.md)) | Cover comparison now (schema v5); blocking `mark-published`; comparing drafts | Only submitted books are compared; the 0.5 threshold is our own guess; the cover is not compared |
| ADR-20 | **Per-book cover design folder and a commercial-use gate for fonts and art** ([0020](decisions/0020-per-book-cover-design-and-licence-gate.md)) | CLI flags only; database columns; any font with a licence note | The check proves a licence is recorded, not true; no source says in so many words that a sold printed book is fine under the OFL; accepted 2026-11-22. Built: `design_folder.py`, `story` template, `--design` |
| ADR-19 | **Story layer for word search books (case files)** ([0019](decisions/0019-story-layer.md)) | Extending `wordsearch`; a book-level step in the plugin protocol; free-text clues; exact fill of leftover cells | Schema v5; new plugin and page kinds; FR-22 does not hold for it; closed clue grammar; accepted 2026-11-21. Built: the `casefile` plugin, schema v5, `story/` (pack, solver, final-puzzle boxes), the `case` content kind (`set-story`, `case-prompt`, `check-cases`, `save-cases`) and its `status` stage. The build and case pages were added later; see the ROADMAP |
| ADR-21 | **Narrative layer for story books** ([0021](decisions/0021-narrative-layer.md)) | Chapters of prose between puzzles; free-text beats; a new table or schema v6; editing `cruise.v2` | Accepted 2026-11-24; built (`cruise.v3`, the v2 case prompts, the narrative pages). More AI text to screen; code cannot judge the prose; about 6 to 8 more pages; no source says readers want beats |
| ADR-22 | **Niche discovery loop from owner-saved Amazon pages** ([0022](decisions/0022-saved-page-discovery-loop.md)) [29], [54]-[56] | Playwright; Keepa; keeping the narrow snapshot; lxml; html.parser alone | Accepted 2026-11-27, **scaled back the same day (see the amendment)**. Built: `research charts` and `research search`, which store nothing; no schema change or dependency. It extracts titles from saved pages, a terms risk the owner accepted |
| ADR-23 | **Traced local-model objects in cover art, and a flat cover style** ([0023](decisions/0023-local-image-model-art-and-flat-style.md)) [58]-[67] | Hosted image API; raster art; klein 9B; a separate `flat` template; whole model scenes | Accepted 2026-11-28. The gate proves a record, not its truth; output may resemble existing work; the colour step of 20 is our own judgement; images stay "yes" |
| ADR-24 | **Model-traced art on story-book interior pages** ([0024](decisions/0024-model-traced-interior-art.md)) [1], [61], [68]-[71] | Raster images; an SVG library; the object phrase inside the case reply; tag art for every book on a pack | **Accepted 2026-11-28; tag objects and case pictures built.** The gate proves a record, not its truth; a picture may hint at an answer; similar colours may merge in grey |
| ADR-25 | **Review copies in a git-ignored `previews/` folder** ([0025](decisions/0025-in-repo-preview-folder.md)) [72]-[74] | Outside the repository only; inside `out/<slug>/`; dropping `preview.db`; automatic cleanup | Accepted 2026-11-28. A copy of the database sits in the project folder until the owner deletes it; a review PDF looks like an export |
| ADR-27 | **A video pack export for the video project** ([0027](decisions/0027-video-pack-export.md)) [80]-[82] | Grids and placements in `book.json`; the video project importing `puzzlebook`; rebuilding without reading the PDF | Accepted 2026-12-02. A seventh file beside the upload files; the PDF check depends on how ReportLab and pypdf order text; Python may change its random numbers; the pack goes stale after a re-export; three questions open |
| ADR-26 | **Parallel test runs with pytest-xdist** ([0026](decisions/0026-parallel-test-runs.md)) [75]-[79] | Only fewer gate runs; removing PDF tests | Accepted 2026-11-28. One more dev dependency; tests must not share state; a failure seen only in parallel is fixed, not hidden |
| ADR-28 | **Whole-cover compositions from model drafts, on a full-front template** ([0028](decisions/0028-whole-cover-compositions.md)) [1], [29], [64], [83]-[90] | A `pop` layout; raster art; an automatic likeness metric; trace only; a new licence value | Accepted 2026-12-04; **built 2026-12-04, no book uses it yet.** The gate proves a record, not its truth; the likeness check is by eye; a terms risk on reading other books' covers, which the owner accepted; thresholds are our own guesses |
| ADR-29 | **A series character and whole case scenes from the local model** ([0029](decisions/0029-series-character-and-case-scenes.md)) [1], [58], [61], [64], [86]-[88], [91]-[93] | A hand-built SVG figure; composed scenes as the main method; a character per book; a full scene page; LoRA or an adapter | Accepted 2026-12-04 under the owner's pre-approval; amended the same day (the character is now `auburn-curls`). **Built: the character folder, its gate and case scenes. Cover use is not built.** One character and three settings tried; judged by eye; faces and paper can merge into white; not seen in print |
| ADR-30 | **Claude signs case-scene likeness records after a fixed check** ([0030](decisions/0030-claude-signs-case-scene-likeness.md)) [1], [86]-[88], [94]-[96] | A signing command for the owner; no scene record; Claude writing `owner`; an automatic score | Accepted and built 2026-12-04. No person looks for look-alikes in a scene; the check is not independent and may miss a partial copy; the owner stays responsible to KDP |
| ADR-31 | **Story outline in the finale reply** ([0031](decisions/0031-story-outline.md)) [97]-[102] | A separate outline reply; a thread step only; a printed thread line; editing a used pack | Accepted and built 2026-12-04. Code checks only the outline's shape and each mystery's setting. The story itself rests on the owner's reading |
| ADR-32 | **A book companion (a ghost dog) in case scenes** ([0032](decisions/0032-companion-in-case-scenes.md)) [58], [103], [104] | The dog on the cover or in text only; a composed scene; a second series character | Accepted 2026-12-04. Two reference pictures per scene, a second licence gate and an owner-signed likeness record for the dog. Sources warn that several references can blend; 8 trial pictures showed none |
| ADR-33 | **One grey per region in case scenes** ([0033](decisions/0033-region-greys-for-case-scenes.md)) [105]-[107] | A median blur; merging small patches only; moving a grey midpoint; hand edits | Accepted 2026-12-05. The scene tracer needs scikit-image and numpy, outside the app. A faint shape in a flat area can disappear |
| ADR-34 | **Video pack format 2 carries the case fields** ([0034](decisions/0034-video-pack-format-2.md)) [108]-[110] | Format 1 with added keys; the video project deriving the fields; a new export of the published book; accepting any stale export; no new checks | Accepted 2026-12-05. A format 1 reader cannot read a new pack; checks repeat the reply door and the video project's loader; nothing proves which `cover.pdf` KDP received; no source covers the published-book rule |
| ADR-35 | **A book chooses its trim, and a large print book has a type floor** ([0035](decisions/0035-large-print-trim-per-book.md)) [120]-[123] | A trim switch with two outputs per book; copying a published book into an edition; one scale factor for all text | Accepted 2026-12-06, built 2026-12-06 |
| ADR-36 | **Character rig sets in the video pack** ([0036](decisions/0036-character-rigs-in-video-pack.md)) [115]-[119] | A part-by-part model drawing; a drawn-by-script figure; a rig in `designs/` or `characters/`; a raster check with a tolerance in the app | Proposed 2026-12-06, built. The video project must read a new optional block; check 7 proves shared paths, not the look in motion; the hand-drawn parts mix two licence kinds; nothing read settles `video_use` for outputs (owner set it true on the Apache-2.0 tag) |
| ADR-37 | **Case revisions** ([0037](decisions/0037-case-revisions.md)) [124]-[125] | Restore a backup and rewrite every case; a command that replaces text in saved cases; update a saved case in place | Accepted 2026-12-06, built. `--revise` saves a part again as a new item, newest counts, old event stays; a finale revision does not re-check the mysteries' outline or phrase; the sources do not say the earlier entity stays unchanged |
| ADR-38 | **Video pack format 3, one pack per video case** ([0038](decisions/0038-video-pack-format-3.md)) [126]-[128] | One pack with all cases; marks and notes in the database; notes in `out/`; the series line in `character.toml` or the story pack; a cropped 16:9 picture | Accepted 2026-12-07, built. A format 2 reader cannot read a new pack; no pack without an ASIN; PNG bytes can differ between Edge versions; the `amazon.com/dp/` link form is not confirmed by an opened page; case art has no `video_use` record |
| ADR-39 | **Research in claude.ai, pasted back, and a niche pair engine** ([0039](decisions/0039-research-in-claude-ai.md)) [129]-[133] | Driving claude.ai in a browser; dropping the research hook with no replacement; themes in the database; pairing by judgement; a paste page | Accepted 2026-12-07, built. Nothing proves claude.ai searched or that its URLs exist; the hook is text matching; themes from screenshots are kept over time; no source says a niche pair sells |
| ADR-40 | **Posed rigs, a suspect kit and posed case scenes** ([0040](decisions/0040-sprite-sheets-suspect-kit-posed-scenes.md)) [134]-[137] | A model picture for each pose; one rig per suspect; pose SVG files in the repository; posed scenes in place of model scenes | Accepted 2026-12-07. Front view only; posed figures may look stiff; kit suspects look related; a format 3 reader cannot read format 4 |
| ADR-41 | **Kit groups and rounded joints** ([0041](decisions/0041-kit-groups-and-rounded-joints.md)) | A sheet of all pairs with half usable; plain tapered arms | Accepted 2026-12-08. 16 looks for each group, so a large book repeats faces; inward curves of a sleeve are straightened |
| ADR-42 | **Companion rig, video approvals and case backgrounds** ([0042](decisions/0042-companion-rig-and-video-art.md)) [135] [137]-[139] | `video_use` in the interior licence file; a new picture of each setting; a trained rigging model; the sprite sheet as dog art | Accepted 2026-12-08. One view of the dog; an edited background can differ from the printed scene; a format 4 reader cannot read format 5 |
| ADR-43 | **Cold open fact sheet per video case** ([0043](decisions/0043-cold-open-fact-sheet.md)) | Fields in the case notes; the sheet inside the case JSON; a reply door through `content/llm.py`; a seeded fake-out pick | Accepted 2026-12-10. The checks are mechanical, so the owner reviews each added fact; the fake-out pattern repeats in every book |
| ADR-44 | **A `made` mark for cases whose video exists** ([0044](decisions/0044-made-case-mark.md)) | Mark a made case `book_only`; relax check 7 for fake-outs; a `--case` option for `video-pack` | Accepted 2026-12-10. A made pack can fall behind the book on purpose; the owner sets the mark by hand |

## 10. Testing strategy

Per-layer assertions only. The policy (what is tested thoroughly, lightly or not at all) is in the `slice` skill, §3.

| Layer | Tests |
|---|---|
| Plugins | Every word placed; only A–Z in the grid; same seed → same grid; solution placements match the grid; render stays inside the box. |
| Layout | Page plan totals equal the target; puzzle *i* and solution *i* are in matching order; the page count is even. |
| Cover | Spine and cover sizes for 24, 120 and 300 pages × white/cream match the KDP formula; spot-check once against KDP's cover calculator. |
| Compliance | Any `llm`-first text item → text "yes"; AI cover → images "yes"; all human/algorithm → all "no"; a human edit after `llm` stays "yes"; quota rolls over at Sunday 00:00 UTC; same theme → similarity warning; word overlap at the threshold by Jaccard or by containment → warning, just below → none; drafts and the book itself are not compared. |
| PDF | pypdf: page count = plan; page size = trim + bleed (6.125 × 9.25" for 6×9); all fonts embedded. |
| Content | Validator rejects duplicates, non-letters and too-long words. Reply parsing tested with recorded fixtures: valid, JSON inside prose or code fences, truncated, wrong shape, oversize. Prompt rendering is deterministic and holds no personal data. |
| End to end (manual) | Build the 80–100-page evergreen-theme word search; upload **as a draft** to KDP; pass the Print Previewer; don't publish. On the web page: create a book → add lists → build → export. |
