---
name: book-flow
description: Run the book side from a niche or a comment to a built book and its video pack, stopping only for creative picks, the batch review and the KDP upload. Use when the owner gives a niche, a theme or a comment on a book such as "redo the cover, warmer".
argument-hint: <niche, theme or comment>
---

# Book flow

Input: $ARGUMENTS. The owner gives creative picks and comments. You do the rest.

Run commands from the repository root. Give the owner PowerShell commands only when they must run one.

## 1. Find the stage

1. Run `uv run factory status --book <slug> --flow book`. For a new book, there is no slug yet: start at stage `design`.
2. Run `uv run python -m puzzlebook.cli status --book <slug>`. Its `Stage:` and `Next:` lines name the book's own step. The [content skill](../../../book/.claude/skills/content/SKILL.md) holds the steps.
3. A comment names a stage: "cover" is `design`, "words" or "cases" is content, "pages" is `build`. Re-run that stage, then every stage after it that `factory status` shows stale. Leave done stages alone.

## 2. Run the stages in order

| Stage | Do | Skill |
|---|---|---|
| design | Cover, interior art, palettes | `cover-designer`, `colour-palette`, `interior-art`, `interior-palette` |
| content | Brief, names, lists, cases through the reply door | `content` |
| build | Export interior, cover, listing and disclosure | `content`, Step 4 |
| video-art | Case pictures and backgrounds for the video | `interior-art` |
| pack | `uv run factory sync --book <slug>` | none |

- Before the first save of cases for a book, the real-names list must exist. The owner makes it with the [real-names prompt](real-names-prompt.md) and an outside chatbot. Fill the placeholders from the brief, give the owner the prompt, and stop (see section 3). `check-cases` and `save-cases` read the list at `assets/books/<slug>/real-names.txt` and refuse a story that matches an entry. A book with no list gets a note only.
- Run `book/scripts/backup-db.ps1` once before any save of cases or picture phrases. The command guard blocks those saves without a backup from the last 30 minutes.
- Save Claude's own content only through the reply door, as `Claude Code (<model id>)`. Never use `type-list` for it.
- Choose defaults for small choices. List them in the report. Do not ask.

## 3. Stop only here

1. A creative pick that the owner has not made: theme, tone, look, a title choice. Ask once, with your recommended answer first, and gather all such questions in one call.
2. The real-names list of a book that has none, before its first cases are saved. Give the owner the filled prompt. The owner checks the sources and saves the list.
3. The batch review. Run `uv run factory approve propose-batch --id <batch-id> --item kind=file ...` for all new art and records. Open the sheet it names. Ask one question that starts `[approve:<batch-id>]`. Then run `uv run factory approve apply`. A likeness record that the owner must sign stays on the sheet as "owner to sign".
4. The KDP upload and the Print Previewer. Only the owner does these. Give the upload checklist.

## 4. Finish

Report in the usual four headings. Add the stage table from `factory status`, the defaults you chose and the items on the review sheet.
