# ADR 0017: Publish record and weekly quota

Status: accepted (owner approved the plan on 2026-11-21: quota and mark-published only, export stays allowed). Date: 2026-11-21. First part of E2E-3 in the roadmap; the similarity check is not in it.

## Context
A book was submitted to KDP on 2026-11-19 and used a weekly slot, but the app has no record of it and cannot say how many slots are left (FR-63, FR-71). Storing a submission needs a new table, so schema version 4 and a migration. The quota values go into `config.toml`, so KDP's own page had to be opened first (`research.md`).

## Decision
- **Table `publishevent`**, append-only like `researchbrief` (triggers refuse UPDATE and DELETE). Columns: `book_id`, `format`, `published_on` (the UTC date the owner submitted), `asin` (optional, because KDP assigns it later), `created_at`. Adding the ASIN or fixing the date is a new row; the latest row per (book, format) is the one in force. Migration 3 to 4 only adds the table, its index and the triggers, through the same backup-first path as ADR 0011. The table is named for what the app can know (a submission the owner reports), not "published", since the app cannot see KDP.
- **Config `[kdp.quota]`:** `per_format_per_week = 2`, `reset_weekday = 6` (Sunday, Monday is 0), `reset_hour_utc = 0`, `formats = ["paperback"]`. Source and access date are in the file and in REQUIREMENTS §6.
- **A slot is used when the owner submits the book for publication**, which is KDP's submission limit ("counted the first time you submit a title for publication", and that "includes titles previously saved as drafts"). A saved draft uses no slot here. KDP also states a separate creation limit; the page does not say what counts toward it, so it is **not tracked**.
- **Pure module `compliance/quota.py`:** `window_start`, `next_reset`, `slots_used`, `slots_left`. A date is placed in a window by its UTC midnight; a moment without a time zone is refused. Counting is distinct books per format in the window.
- **`compliance/publishing.py`:** `record_published` refuses an unknown format, a future UTC date, a malformed ASIN (10 capital letters or digits) and a week with no slot left (`QuotaFull`). The book itself is left out of the count, so adding an ASIN, or moving the date within its own or another week with room, never takes a second slot. A re-record without an ASIN keeps the stored one. **There is no override**: a past date is held to the limit of its own week, so a back-fill cannot exceed it.
- **CLI.** `mark-published --book <slug> [--format] [--on YYYY-MM-DD] [--asin]`. `status` prints a `Publish:` line (submitted, or slots used this week and the reset time) and, for a finished book with no slot, says it is blocked from submitting and that export is still allowed. `export` prints the same slot line. The book page shows one sentence from the same `publish_state`; the page stays frozen otherwise.
- **Export is not blocked.** Export only writes local files, and the limit bites on KDP. This keeps ARCHITECTURE §7 as written and lets the owner prepare next week's book early. The roadmap's E2E-3 line, which said export refuses a blocked book, is corrected.

## Alternatives rejected
- **A status column on `book`:** overwritable, no history, and it cannot hold a date and an ASIN per format without more columns.
- **Blocking export at the quota:** stops preparing a book before its week starts, and protects nothing, since no file leaves the PC.
- **Counting a saved draft as a slot:** KDP's page ties the submission limit to the first submission.
- **A quota override flag for back-filling:** CLAUDE.md says the quota check is never bypassed. Back-filling a past date works because that week had room.

## Trade-off accepted
- A record is the owner's word. A wrong date or a missed record makes the count wrong; the append-only history shows what was entered.
- Only the owner should run `mark-published`, since only the owner submits. No hook enforces it; an agent that records a submission it did not see would corrupt the count, and the content skill (E2E-5) will say not to.
- A reset hour above 0 is not handled (see `quota.py`); KDP states 0.
- The weekly numbers are KDP's and have changed twice since 2023, so they are in config.

## Sources and gaps
[38] Amazon KDP, "Create a Book," help topic G202172740, section "New title creation and submission limits," read 2026-11-21 through a fetch agent's quotes. Creation: "Up to 2 titles per book format each week." Submission: "Up to 2 new titles per book format each week, counted the first time you submit a title for publication," including "titles previously saved as drafts." The limits are separate and apply per format (eBook, paperback, hardcover); both "reset every Sunday at 12:00 AM Coordinated Universal Time (UTC)"; updates to submitted titles do not count against the submission limit. Gaps: the page has no revision date; it does not say what counts toward the creation limit (so whether saving a draft uses a creation slot is still open); the quotes came through a fetch agent, not the owner's own view of the page; it does not say whether a rejected submission frees a slot. This replaces the secondary sources for the limit and the reset time in REQUIREMENTS §6.
