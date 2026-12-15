# Project Guidelines

## Project

- **What it is:** Puzzle Book Factory, a local tool for one person on Windows. It turns a themed niche into a print-ready Amazon KDP puzzle book (interior, cover, listing, AI-disclosure answers, provenance log). It does **not** upload to KDP (no API exists), run ads, or serve other users. Puzzle books are print-first; no ebooks.
- **Stack:** Python 3.12+ via `uv`, FastAPI + Jinja2 + HTMX (no frontend build), SQLModel on SQLite, ReportLab, pypdf, Microsoft Edge's command line for the cover (ADR 0015), `config.toml`, pytest, Ruff. Content is written by **Claude Code**, which runs the CLI round trip (ADR 0013); copy-paste to an outside chatbot stays as the fallback (ADR-7). The app makes no model call, needs no paid API and no key. Details: [ARCHITECTURE §2](docs/ARCHITECTURE.md).
- **Flow:** niche → book → content → validation → puzzle plugins → PDF; cover and listing from the same book; compliance gate → export → manual KDP upload. Diagram: [ARCHITECTURE §1](docs/ARCHITECTURE.md). `web/` and `cli.py` call the pipeline; Claude Code drives the CLI, and the web page is for review and the fallback paste.
- **Phase:** work follows `docs/ROADMAP.md`. Do not describe unbuilt parts as present.

The Git root is the workspace folder and the package is `puzzlebook/` at that root. Run commands from the root in PowerShell. Where things are:

| Need | File |
|---|---|
| Status, resume point, what is next | `docs/ROADMAP.md` (read the status section at the start of a session) |
| Design, module layout, compliance design, export contract, ADR index | `docs/ARCHITECTURE.md` |
| Requirements (FR/NFR IDs), KDP constraints, acceptance | `docs/REQUIREMENTS.md` |
| Risks and mitigations | `docs/RISKS.md` |
| Unordered ideas, later phases, seasonal notes | `docs/BACKLOG.md` |
| Decision records and their sources | `docs/decisions/`, `docs/REFERENCES.md` |
| Source transcripts the workflow comes from | `docs/sources/` |

`session_log/` (if present) holds the owner's personal notes. Never modify, move, or stage it.

## Domain rules (non-negotiable)

Reasons and mechanics live in [ARCHITECTURE §7](docs/ARCHITECTURE.md); this list is only the rules.

- **Model-written content (Claude Code or an outside chatbot) enters through one door: `content/llm.py`.** It renders prompts and ingests replies (pasted, or from a reply file), and writes the provenance event in the same transaction as the content it saves. Puzzle plugins never touch prompts or replies. `core/` never imports a plugin, only the registry.
- **A reply is untrusted input, whoever wrote it.** Parse it as strict JSON, validate it against the plugin's content spec, and reject or show the error; never repair it silently. Model output is still AI-generated for disclosure, whether Claude Code or another chatbot, and whichever tier made it.
- **Prompts hold no personal data:** the niche, the content spec and the rules only. No owner name, email, account or KDP details.
- **Disclosure comes from provenance, never from memory.** Apply the draft-one rule per category (text, images, translations): if the first draft of any item is `llm`, the answer is "yes". A later human edit never turns "yes" into "no". When unsure, answer "yes". The reply door (paste or reply file) always records `llm`; the hand-typed door records `human`. Do not add a way to relabel a replied item as human. An agent never saves content it wrote through the hand-typed door (`type-list`, the typed form); it saves through the reply door as `Claude Code (<model id>)` (ADR 0013).
- **Human-only mode makes no prompt and takes no reply, pasted or from a file** (FR-33).
- **No invented claims.** Counts and page numbers in a listing come from the built book. No other brands' trademarks in titles, keywords or word lists.
- **KDP rules live in `config.toml`**, never as constants in code (NFR-3). Changing a value follows [research.md](.claude/rules/research.md) (KDP's own help page opened, access date in REQUIREMENTS §6).
- **The quota and similarity checks are never bypassed.** The weekly limit is per format; a published book uses a slot.
- **No external calls in v1** (ADR 0008). No network request or model call by the app, no automated access to Amazon and no scripted fetching of its pages (pages the owner saved by hand may be read locally, ADR 0022), no scripted driving of a chatbot's web page. Nothing automates KDP. Any outbound call, including a direct API client, is a Decision.
- **Fonts and art are cleared for commercial print before use.** A cover font must be bundled with its OFL (or other allowed) licence and listed in `puzzlebook/assets/fonts/fonts.toml`; cover art needs a `LICENCES.toml` entry in the book's `designs/<slug>/` folder, and interior art one beside it, in `designs/<slug>/interior/` (one book) or `puzzlebook/assets/interior_art/<pack id>/` (a story pack) (ADR 0024). The build refuses an asset with no recorded licence (ADR 0020). Add a font only after opening its own licence file and source page. Art holding objects from a local image model is `model-traced`, never `claude-drawn`, with a record per object and its reference image; the model stays an outside tool the app never calls (ADR 0023). A cover composition traced or redrawn over a model draft is `model-traced` too, with a composition record and a likeness record the owner signs; no other book's cover is traced or given to the model (ADR 0028). A series character's folder in `puzzlebook/assets/characters/<id>/` needs a `LICENCES.toml` entry for each art file and a likeness record on its master that the owner signs. A whole case scene (`scene` scope) goes in interior art only, shows the pack's character and needs its own signed likeness record. A book's companion in `designs/<slug>/companion/` needs a `LICENCES.toml` entry for each art file and a likeness record on its master that the owner signs; a scene of a companion pack also shows the companion (ADR 0032). The owner may sign a scene record. Claude may sign it as `claude`, only after the fixed check and only through `sign_scene.py` (ADR 0030). An agent never writes or edits an owner's record, and never signs a character master, a companion master or a cover composition (ADR 0028, 0029, 0032). A character rig in `puzzlebook/assets/rigs/<id>/` is art for the video pack and the case scenes of a book that is not yet published or submitted: its full figure needs the owner's likeness record, every file needs `commercial_use` and `video_use` true, and an agent never signs that record (ADR 0036, 0040). The suspect kit in `puzzlebook/assets/rigs/kit/` needs the owner's likeness record on its sheet of every allowed head and body, and an agent never signs it. A suspect takes head and body from one kit group, `male` or `female` (ADR 0041). A posed scene is a case scene, and all its suspects take one pose and one expression (ADR 0040). A companion's dog rig in `puzzlebook/assets/rigs/<companion id>/` is art for the video pack only: it is cut from the book's signed companion master, its full figure needs the owner's likeness record, and every file needs `commercial_use` and `video_use` true. A book's `designs/<slug>/video/` holds the video approvals of its case pictures and its case backgrounds. An agent writes an approval only to record one that the owner stated. A background needs the owner's likeness record, and an agent never signs it (ADR 0042).
- **Print-correct and reproducible.** Page size = trim + bleed, fonts embedded, margins within KDP limits. Every puzzle comes from a stored seed.
- **Secrets stay in `.env`** if any exist (none are needed for v1). Never log or export a key or the `.env` file.
- **Per-book artifacts** go to `out/<slug>/` and nowhere else; the six files are listed in [ARCHITECTURE §8](docs/ARCHITECTURE.md), plus the optional video pack files (`video_pack.json`, or `video_pack/` for a case book) that only `video-pack` writes (ADR 0027, ADR 0038). The only exception is `preview`'s review copies, which go to the git-ignored `previews/<slug>/` (ADR 0025) and are never uploaded.

## Workflow: three sizes of change

Name the size in your first reply. Between two sizes, pick the smaller and say so. The `slice` skill holds the procedure (plan format, tests, finishing, documents).

- **Tweak:** bug fix, wording, styling, refactor with no behaviour change.
- **Slice:** a user-visible feature on the existing stack and stored formats (a puzzle plugin, a page, a cover template, an importer).
- **Decision:** a new dependency, service or data store; a new external call or data leaving the PC; a change to the provenance or disclosure rule; a change to a domain rule above; a stored format that needs a migration. **Stop:** write a plan, get it approved before any code, follow [research.md](.claude/rules/research.md), and record an ADR (see [docs/decisions/README.md](docs/decisions/README.md)).

- Stay inside the task. Do not refactor, rename, or reformat nearby code, and do not add a dependency, without saying why first.
- Describe what is built. Do not document planned work as done, and do not write requirement wording ahead of a Slice.
- Update `docs/ROADMAP.md` status once, at the end of a session, in 15 lines or fewer.

## Tests and done

- Test policy (what is tested thoroughly, lightly, or not at all) is in the `slice` skill, §3. Per-layer assertions are in [ARCHITECTURE §10](docs/ARCHITECTURE.md).
- Tests use `tmp_path` and fixtures only: no real `out/`, database or `.env`; no network; model replies are recorded fixtures. Fix or delete a flaky test in the session that sees it. Never weaken or remove a test to make the gate pass.
- The gate passes: `uv run python scripts/check.py`. A change to documents or agent configuration needs no gate. The hook tests run with `uv run --with pytest pytest .claude/hooks/tests -q -p no:cacheprovider`.
- Browser and PDF checks for a Slice: see the `slice` skill §4 and the `run-app` skill. Only one Slice may be built and unchecked at a time.
- Milestone 1 ends with the owner uploading the interior and cover to KDP as a **draft** and passing the Print Previewer. An agent never uploads or publishes.
- Never say a test or check passed unless it ran in this session. List what was not verified.

Final report, short: **Implemented**, **Verification**, **Documentation**, **Outstanding**.

## Code conventions

- Descriptive names, never single letters (`record`, `puzzle`, not `r`, `p`), including in comprehensions and lambdas. Exceptions: loop indices `i`, `j`, and `_`.
- One concept per file, grouped in a package named for the concern, with `__init__.py` re-exporting public names. Do not split a small, cohesive module to follow the pattern.
- A new puzzle type follows the checklist in [ARCHITECTURE §4](docs/ARCHITECTURE.md) and changes nothing in `core/`.
- Comments give reasons and trade-offs, not what the code does.
- Treat CSV imports, model replies and anything pasted by the owner as untrusted: validate at the boundary. No secrets in logs or commits.

## Working style

- Give commands for Windows PowerShell.
- Work on `master`, one session at a time, and commit straight to it; do not make a branch or worktree unless the owner asks.
- Never change the book database with SQL or a script that opens it. Use a CLI command; if none fits, report the gap (`set-book` covers title and author).
- Do not overstate what the system does or claim a KDP outcome (acceptance, sales, income) it has not shown.
- Before staging or committing, confirm the root with `git rev-parse --show-toplevel`. Commit messages follow `.claude/skills/commit-message/SKILL.md`.
