# ADR 0011: Niche records and the first database migration

Status: accepted (owner chose the options on 2026-11-18 and approved the build plan the same day; amended that day to give `nameevent` its link and name columns). Date: 2026-11-18.

## Context
Phase 4 needs niche records (FR-5, FR-4; ROADMAP Phase 4 steps 4 and 6): a keyword, a puzzle type, up to two related terms for the subtitle (FR-50), a status, and the demand and competition signals the owner collects by hand (ADR 0008 forbids lookups by the app). A book should link to the niche it came from.

`core/db.py` refuses any database whose `user_version` is not the build's `SCHEMA_VERSION` (1). The owner's real `puzzlebook.db` is a v1 file, so adding a table stops it opening unless an upgrade path exists. A stored format that needs a migration is a Decision (`CLAUDE.md`).

## Decision
- **`SCHEMA_VERSION` becomes 2.** A new `core/migrations.py` holds ordered upgrade steps keyed by the version they start from (`{1: upgrade_1_to_2}`). `open_db` runs the steps from the file's version up to the build's. No new dependency.
- **Backup first.** Before any step, copy the file with SQLite's online backup into `backups/` (the way `scripts/backup-db.ps1` does), named with the old version, never overwriting. If the copy fails, nothing is upgraded. A failed step leaves the file at its old version. A file newer than the build, or an unknown version, is still refused.
- **Step 1 to 2 adds only; it changes no existing column.** Its DDL and `PRAGMA user_version = 2` run in one explicit transaction on a raw `sqlite3` connection, so Python's driver cannot commit halfway.
  - `niche`: id, `keyword` and `keyword_key` (folded, unique), `puzzle_type`, `related_term_a`, `related_term_b`, `status` (idea, building, ready, published), `first_event_id`, `created_at`.
  - Typed signal columns, nullable: `book_searches` (int), `book_grade` (text), `amazon_result_count` (int). These are the values a screening badge reads.
  - One JSON `signals` column for imported free signals (Trends, Wikipedia; see Sources). It is validated by a Pydantic model at the boundary and carries its own `schema` number, so a new signal needs no migration.
  - `nameevent`: an append-only record of one chatbot reply of names (niches or sub-themes), with the same fields as `provenanceevent` plus `kind` (`subthemes` now, `niches` later), a nullable `book_id` (set for sub-theme events), `names` (JSON: the names after the owner's review) and `diff` (JSON: suggested against accepted). It gets the same UPDATE and DELETE triggers. Its use is ADR 0012.
  - Two nullable columns by `ALTER TABLE ADD COLUMN`: `book.niche_id` and `contentitem.subtheme_event_id`, each a foreign key defaulting to NULL, which SQLite allows [13]. `niche.first_event_id` is part of the new `niche` table, created after `nameevent`. `provenanceevent` and its triggers are not touched, so no table rebuild is needed.
- **A NULL `subtheme_event_id` on a v1 row means "no separate name event"**: the list's own provenance event decides, as today.
- **The owner runs the first upgrade on a copy** of the real file before opening it with the new build.

## Alternatives rejected
- **Alembic.** The usual SQLAlchemy tool, but a new dependency and set-up for one SQLite file and one step. Not weighed in depth; no source was opened for it.
- **A manual upgrade script.** Simplest code, but the app fails on an old file until the owner remembers it.
- **A separate niche file (CSV or TOML).** No migration, but books cannot link to it and there are two stores to keep consistent.
- **Rebuilding `provenanceevent` to add a niche link.** SQLite cannot relax NOT NULL in place; it needs the 12-step rebuild [13] of the evidence log and its triggers. Too much risk for the table the disclosure rests on.
- **All signals as typed columns, or all in JSON.** Typed-only needs a migration per new source; JSON-only leaves the badge reading untyped data.

## Trade-off accepted
- The app now alters the owner's file on open. The backup and the refuse-on-failure rule limit the harm; they do not remove it.
- No downgrade: a v1 build refuses a v2 file.
- JSON signals cannot be queried or constrained in SQL, only validated in Python.
- The migration code is ours to keep correct for every later version.

## Sources and gaps
[12], [13] for `user_version`, `foreign_keys` and ADD COLUMN. The free signals the JSON column is meant for: Google Trends values are relative, 0 to 100 per request, not counts [14]; its API is an application-only alpha [15]; Wikipedia gives per-article daily views [16]; Pinterest Trends is relative and needs a business account [17]; Amazon's search reports exist only for the author's own campaigns [18]; Keyword Planner needs a Google Ads account [19]. Trends and Wikipedia activity have predicted present or near-term outcomes elsewhere [20], [21]. All opened 2026-11-18; details in REFERENCES.md.

Gaps:
- Opened again on 2026-11-18 [22]-[24]: the SQLite pages promise atomic commit and rollback in general and put the header on a journalled page, but none says that DDL or `user_version` rolls back. The test below is therefore the evidence: it runs a step that fails halfway on a fixture v1 file and shows the file unchanged. It passed on 2026-11-18 (Windows, the Python 3.13 `sqlite3` module), so no restore-on-failure code was needed; that holds for this driver and these statements only.
- No source supports a threshold for any free signal, and none links these signals to puzzle-book sales. [21] is a loose analogue (films); [20] is a blog post, and its journal paper was not opened.
- Which signals the owner will actually use is unknown, which is why they sit in a JSON column.
