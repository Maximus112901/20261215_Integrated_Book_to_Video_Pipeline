---
name: run-app
description: Build a puzzle book or start the web UI to see a change working, on a scratch folder so the owner's real data is untouched. Use when asked to run, build, start, drive or screenshot the app, or to check a Slice in the real app.
---

# Run the app

What exists depends on the phase in the root `docs/ROADMAP.md` (read its status first). Do the parts that exist; say which parts do not yet. Every check runs from a throwaway folder, so it cannot touch the owner's database, `.env` or `out/`.

## Scratch folder (all phases)

```powershell
$repo = (Get-Location).Path          # run from the repository root
$scratch = "$env:TEMP\puzzlebook-check"
New-Item -ItemType Directory -Force $scratch | Out-Null
```

- Do not copy `.env` into it. The app makes no model call; content comes from Claude Code through the CLI (ADR 0013) or a pasted reply (ADR-7 fallback). For the reply step in a scratch check, the agent writes a plausible JSON reply by hand in the scratch folder and saves that with `--db` pointing at the scratch database; it never sends the prompt to a real chatbot. Also try one malformed reply and note the error shown. Hand-typed lists (FR-33) work too.
- The CLI always reads the repository's `config.toml` and `designs/`, whatever the current folder. Do not edit them for a check.
- Hand-write the word list in a file in the scratch folder, with the file-writing tool.

## Build a book (from Phase 1: `cli.py build`)

For a plain book with test words, one command makes the scratch database, the lists and the interior (use a new scratch folder each time):

```powershell
.\.claude\skills\run-app\scripts\scratch_book.ps1 -Scratch $env:TEMP\puzzlebook-check-1   # -Puzzles 4 -Seed 1
```

The steps below are for a check that needs its own words, pages or story data.

```powershell
Set-Location $scratch
uv run --project $repo python -m puzzlebook.cli build --help
```

`build --book <slug>` reads the saved lists, so first create a book and lists in a scratch database: `--db $scratch\s.db new-book ...`, then `type-list ...` (include one multi-word entry such as "CANDY CANE"). Use a small `--pages` and write into `$scratch\out` with `--out`. Then check the result:

1. `pypdf`: page count equals the plan, page size is trim + bleed (6.125 x 9.25 in for a 6x9 book), all fonts embedded, page count is even.
2. Build twice with the same seed and compare: the PDFs' puzzle content must match (NFR-2).
3. Render one puzzle page and one solution page to PNG with `.\scripts\render-pages.ps1 -Pdf <file> -Pages 1,6` (it fetches PyMuPDF for the run only, writes under `%TEMP%`, and also prints the page count, size and font-embedding result) and look at them: the grid is complete, words fit inside the margins, the solution marks match.
4. From Phase 3, do the same for `cover.pdf`: width = 2 x bleed + 2 x trim width + pages x spine factor, and one rendered look.

Report what was seen. The KDP Print Previewer is the owner's step; never upload or publish.

## Web page (review and fallback paste; from Phase 4: `web/app.py`)

```powershell
Set-Location $scratch
uv run --project $repo python -m puzzlebook.cli --db "$scratch\s.db" serve --out "$scratch\out" --port 18082
```

- Run it in the background. It is ready when `http://127.0.0.1:18082/` answers 200. `--db` and `--out` keep the check off the owner's database and `out/`; the server listens on 127.0.0.1 only.
- Guard check with `curl`: a POST with `-H "Origin: http://evil.example"` or with no Origin must answer 403, and a GET with `-H "Host: evil.example"` must answer 400.
- Run `playwright-cli` from the scratch folder: it writes `.playwright-cli/` snapshots into the current folder.
- **First run `playwright-cli --version`.** "This session has no browser tool" is true only after that fails. Then `open http://127.0.0.1:18082/`, `snapshot` for element refs, `click <ref>`, `fill <ref> <text>`, `screenshot`. Refs change after every re-render, so take a new `snapshot` before each click. HTMX swaps parts of the page: wait for the swap, then snapshot again. A file download is not visible in the page: fetch the link with `curl -i` and check headers and body.
- For each page in the Slice: load it, do its main action, and note what was seen (including where the page scrolls after an add or remove). Walk niche, builder, list edit, preview, export when the Slice touches that path.
- If the session has no browser tool, check the routes answer 200 and give the owner a checklist instead of claiming a browser check.

## Stop

Run `playwright-cli close`, then stop the server: find the process on the port with `netstat -ano | findstr :18082` and end it with `taskkill /PID <pid> /F`. The background task then reports "failed"; that is expected. Leave the scratch folder for the owner to inspect, or delete it for a clean start. Never start the app against the repository's own `out/` or database for a check.

## The owner's own run

The owner runs `uv run python -m puzzlebook.cli ...` or the web UI from the repository root, usually through `.\scripts\start.ps1` (also `check.ps1`, `backup-db.ps1`, `open-export.ps1`, `render-pages.ps1`, `setup.ps1`). Those use real data; an agent does not run them unless asked. To test a script, pass scratch paths (`start.ps1 -Database ... -Out ... -Port 18082 -NoBrowser`, `backup-db.ps1 -Database ... -To ...`); `open-export.ps1 -NoOpen` only lists files.
