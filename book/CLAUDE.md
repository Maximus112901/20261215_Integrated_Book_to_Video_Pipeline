# Project Guidelines

## Project

- **What it is:** Puzzle Book Factory, a local tool for one person on Windows. It turns a themed niche into a print-ready Amazon KDP puzzle book (interior, cover, listing, AI-disclosure answers, provenance log). It does **not** upload to KDP (no API exists), run ads, or serve other users. Puzzle books are print-first; no ebooks.
- **Stack:** Python 3.12+ via `uv`, FastAPI + Jinja2 + HTMX (no frontend build), SQLModel on SQLite, ReportLab, pypdf, Microsoft Edge's command line for the cover (ADR 0015), `config.toml`, pytest, Ruff. Content is written by **Claude Code**, which runs the CLI round trip (ADR 0013); copy-paste to an outside chatbot stays as the fallback (ADR-7). The app makes no model call, needs no paid API and no key. Details: [ARCHITECTURE §2](docs/ARCHITECTURE.md).
- **Flow:** niche → book → content → validation → puzzle plugins → PDF; cover and listing from the same book; compliance gate → export → manual KDP upload. Diagram: [ARCHITECTURE §1](docs/ARCHITECTURE.md). `web/` and `cli.py` call the pipeline; Claude Code drives the CLI, and the web page is for review and the fallback paste.
- **Phase:** work follows the root [ROADMAP](../docs/ROADMAP.md). Do not describe unbuilt parts as present.

This is the `book/` member of the repository. The package is `puzzlebook/` in this folder. Run commands from `book/` in PowerShell. Where things are:

| Need | File |
|---|---|
| Status, resume point, what is next | [Root ROADMAP](../docs/ROADMAP.md) (read the status section at the start of a session) |
| Design, module layout, compliance design, export contract, ADR index | `docs/ARCHITECTURE.md` |
| Requirements (FR/NFR IDs), KDP constraints, acceptance | `docs/REQUIREMENTS.md` |
| Risks and mitigations | `docs/RISKS.md` |
| Unordered ideas, later phases, seasonal notes | `docs/BACKLOG.md` |
| Decision records and their sources | `docs/decisions/`, `docs/REFERENCES.md` |
| Source transcripts the workflow comes from | `docs/sources/` |

`session_log/` (if present) holds the owner's personal notes. Never modify, move, or stage it.

## Domain rules (non-negotiable)

The only copy is in the root [AGENTS.md](../AGENTS.md#domain-rules-non-negotiable). Read it before you change `book/`.

## Workflow: three sizes of change

Name the size in your first reply. Between two sizes, pick the smaller and say so. The [slice skill](../.claude/skills/slice/SKILL.md) holds the procedure (plan format, finishing, documents).

- **Tweak:** bug fix, wording, styling, refactor with no behaviour change.
- **Slice:** a user-visible feature on the existing stack and stored formats (a puzzle plugin, a page, a cover template, an importer).
- **Decision:** a new dependency, service or data store; a new external call or data leaving the PC; a stored format that needs a migration. **Stop:** write a plan, get it approved before any code, follow [research.md](../.claude/rules/research.md), and record an ADR (see [docs/decisions/README.md](docs/decisions/README.md)).
- **A change to the provenance or disclosure rule, or to a domain rule above, is a Slice** with a three-line note (what changes, why, what stays). The disclosure answer still comes from provenance.

- Stay inside the task. Do not refactor, rename, or reformat nearby code, and do not add a dependency, without saying why first.
- Describe what is built. Do not document planned work as done, and do not write requirement wording ahead of a Slice.
- Update the status section of the root [ROADMAP](../docs/ROADMAP.md) once, at the end of a session, in 15 lines or fewer.

## Tests and done

- Test policy by risk. Per-layer assertions are in [ARCHITECTURE §10](docs/ARCHITECTURE.md).
  - Thorough (expected, invalid, edge): pasted-reply parsing and prompt rendering, disclosure derivation and provenance, quota rollover, spine and cover math, the word-list validator, puzzle generation and determinism, the similarity check, CSV importers.
  - Light: one success and one failure per public behaviour. One smoke test per web route.
  - PDF: pypdf checks on a built book for page count, page size and fonts.
  - None: text constants, layout styling, private helpers, library behaviour.
- While building, run only the test files you touch (`uv run pytest tests/test_<name>.py -q`).
- Tests use `tmp_path` and fixtures only: no real `out/`, database or `.env`; no network; model replies are recorded fixtures. Fix or delete a flaky test in the session that sees it. Never weaken or remove a test to make the gate pass.
- The gate passes: `uv run python scripts/check.py`. A change to documents or agent configuration needs no gate. The guard hooks and their tests are at the repository root ([ADR 0004](../docs/decisions/0004-guards-at-the-root-only.md)). Start a session there: a session started in `book/` runs no hook.
- Browser and PDF checks for a Slice: if a page changed, drive it in a real browser with the `run-app` skill and write down what you saw. If PDF output changed, build a book, check it with pypdf, render one page and look at it. Only one Slice may be built and unchecked at a time.
- Run `/security-review` if `content/llm.py`, an importer, `.env` handling or any external call changed.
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
- Before staging or committing, confirm the root with `git rev-parse --show-toplevel`. Commit messages follow [the root commit skill](../.claude/skills/commit/SKILL.md).
