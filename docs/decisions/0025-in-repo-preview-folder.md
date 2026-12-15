# ADR 0025: Review copies in a git-ignored previews/ folder

Status: accepted. Date: 2026-11-28.

## Context
`preview` (built for the art workflow around ADR 0024) exports a scratch copy of a book with and without interior art, so the owner can judge pages before the real export. It wrote only outside the repository, because the rule "per-book artifacts go to `out/<slug>/` and nowhere else" kept book files in one known place. In practice scratch folders in the system temp folder are hard to find and easy to lose. The owner wants one fixed place in the project, emptied by hand after publishing.

## Decision
- `preview` writes to `previews/<slug>/<UTC yyyymmdd-hhmmss>/` by default; `--to` may name a folder outside the repository or under `previews/`, and nowhere else in it.
- `previews/` is git-ignored [72], so nothing under it is meant to be committed. An ignore pattern does not affect files already tracked [72].
- Each preview keeps `preview.db`, a copy made with SQLite's online backup [73] from a connection opened `mode=ro` [74], so the project's database is only read. The exports' provenance events go to the copy.
- A preview is not an export: `status`, the quota and disclosure read only the project's database and `out/<slug>/`. The files to upload still come from `export`.
- No automatic deletion. The owner empties `previews/<slug>/` after publishing.
- CLAUDE.md's per-book rule names this single exception.

## Alternatives rejected
- Keep previews outside the repository only: safe, but the owner loses track of them.
- Previews inside `out/<slug>/`: mixes review copies with the six upload files and the files `status` reads; a stray preview could be uploaded or read as an export.
- Delete `preview.db` after the exports: a smaller folder, but the record of what the preview wrote is lost.
- A cleanup command or automatic expiry: deletes files without the owner; the owner chose manual cleanup.

## Trade-off accepted
- Each preview holds a full copy of the book database inside the project folder. It is git-ignored, the app sends it nowhere, and the owner deletes it.
- A preview's `out-art` PDFs look like an export; the command and the folder name say they are review copies, but nothing stops the owner uploading one by hand.
- Disk use grows until the owner empties the folder.
- A second guarded write location in the repository: the guards in `preview.py` and the art scripts must allow `previews/` and nothing else.

## Sources and gaps
[72] Git, gitignore documentation; [73] SQLite Backup API; [74] SQLite URI filenames. No paper or standard covers where a local tool should keep review copies; this is our own layout choice. [73] notes that a backup restarts if the source is written during the copy; one person runs one tool at a time, so this is not expected to matter.
