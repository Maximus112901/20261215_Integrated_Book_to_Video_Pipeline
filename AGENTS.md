# Project Guidelines

## Project

- **What it is:** 20261215_Integrated_Book_to_Video_Pipeline: one local repository that turns a puzzle book idea into an Amazon KDP book (`book/`) and a YouTube video (`video/`). `src/factory/` is the orchestrator (`factory sync --book <slug>`), and `contract/` holds the one pack parser both members use. Each member keeps its own guide: [book](book/CLAUDE.md), [video](video/CLAUDE.md).
- **Stack:** Python via uv, Ruff, pytest
- **Flow and modes:** see [ARCHITECTURE §1](docs/ARCHITECTURE.md#1-overview).

Run commands from the repository root. Where things are:

| Need | File |
|---|---|
| Status, resume point, what is next | [docs/ROADMAP.md](docs/ROADMAP.md) (read the status section when a session starts; Claude Code prints it with a hook. Its header says how to update it) |
| Design as built | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Requirements | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Decisions and their sources | [docs/decisions/](docs/decisions/), [docs/REFERENCES.md](docs/REFERENCES.md) |
| Shared assets (rigs, fonts, audio, art) | [assets/README.md](assets/README.md), [ADR 0008](docs/decisions/0008-one-shared-assets-folder.md). Run `uv run python scripts/assets_index.py` to write a review page, `assets/_index.html` |
| Risks | [docs/RISKS.md](docs/RISKS.md) |
| Ideas, later phases, not planned | [docs/BACKLOG.md](docs/BACKLOG.md) |

## Domain rules (non-negotiable)

These are the only copy. A member file points here. Paths are from the repository root.

### The book (`book/`)

Reasons and mechanics are in [book ARCHITECTURE §7](book/docs/ARCHITECTURE.md). ADR numbers in this part are the book's, in `book/docs/decisions/`.

- **Model-written content (Claude Code or an outside chatbot) enters through one door: `book/puzzlebook/content/llm.py`.** It renders prompts and ingests replies (pasted, or from a reply file), and writes the provenance event in the same transaction as the content it saves. Puzzle plugins never touch prompts or replies. `book/puzzlebook/core/` never imports a plugin, only the registry.
- **A reply is untrusted input, whoever wrote it.** Parse it as strict JSON, validate it against the plugin's content spec, and reject or show the error; never repair it silently. Model output is still AI-generated for disclosure, whether Claude Code or another chatbot, and whichever tier made it.
- **Prompts hold no personal data:** the niche, the content spec and the rules only. No owner name, email, account or KDP details.
- **Disclosure comes from provenance, never from memory.** Apply the draft-one rule per category (text, images, translations): if the first draft of any item is `llm`, the answer is "yes". A later human edit never turns "yes" into "no". When unsure, answer "yes". The reply door (paste or reply file) always records `llm`; the hand-typed door records `human`. Do not add a way to relabel a replied item as human. An agent never saves content it wrote through the hand-typed door (`type-list`, the typed form); it saves through the reply door as `Claude Code (<model id>)` (ADR 0013).
- **Human-only mode makes no prompt and takes no reply, pasted or from a file** (FR-33).
- **No real names, events or identifiable case combinations in story text.** The owner writes a per-book list, `assets/books/<slug>/real-names.txt`. `check-cases` and `save-cases` refuse a reply that matches an entry. An agent never writes or edits the list. A match is a refusal, never a silent change ([ADR 0009](docs/decisions/0009-mystery-model.md)).
- **No invented claims.** Counts and page numbers in a listing come from the built book. No other brands' trademarks in titles, keywords or word lists.
- **KDP rules live in `book/config.toml`**, never as constants in code (NFR-3). Changing a value follows [research.md](.claude/rules/research.md) (KDP's own help page opened, access date in `book/docs/REQUIREMENTS.md` §6).
- **The quota and similarity checks are never bypassed.** The weekly limit is per format; a published book uses a slot.
- **No external calls in v1** (ADR 0008). No network request or model call by the app, no automated access to Amazon and no scripted fetching of its pages (pages the owner saved by hand may be read locally, ADR 0022), no scripted driving of a chatbot's web page. Nothing automates KDP. Any outbound call, including a direct API client, is a Decision.
- **Fonts and art are cleared for commercial print before use.** A cover font must be bundled with its OFL (or other allowed) licence and listed in `assets/fonts/fonts.toml`; cover art needs a `LICENCES.toml` entry in the book's `assets/books/<slug>/` folder, and interior art one beside it, in `assets/books/<slug>/interior/` (one book) or `assets/interior_art/<pack id>/` (a story pack) (ADR 0024). The build refuses an asset with no recorded licence (ADR 0020). Add a font only after opening its own licence file and source page. Art holding objects from a local image model is `model-traced`, never `claude-drawn`, with a record per object and its reference image; the model stays an outside tool the app never calls (ADR 0023). A cover composition traced or redrawn over a model draft is `model-traced` too, with a composition record and a likeness record the owner signs; no other book's cover is traced or given to the model (ADR 0028). A series character's folder in `assets/characters/<id>/` needs a `LICENCES.toml` entry for each art file and a likeness record on its master that the owner signs. A whole case scene (`scene` scope) goes in interior art only, shows the pack's character and needs its own signed likeness record. A book's companion in `assets/books/<slug>/companion/` needs a `LICENCES.toml` entry for each art file and a likeness record on its master that the owner signs; a scene of a companion pack also shows the companion (ADR 0032). The owner may sign a scene record. Claude may sign it as `claude`, only after the fixed check and only through `sign_scene.py` (ADR 0030). An agent never writes or edits an owner's record by hand. It proposes a likeness record with `factory approve` (kind `likeness`), and `factory approve apply` writes it as the owner's only after the owner's answer, as in the video rule below. An agent never signs a character master, a companion master or a cover composition any other way (ADR 0028, 0029, 0032, [ADR 0003](docs/decisions/0003-approval-by-question-and-answer.md)). A character rig in `assets/rigs/<id>/` is art for the video pack and the case scenes of a book that is not yet published or submitted: its full figure needs the owner's likeness record, every file needs `commercial_use` and `video_use` true, and an agent never signs that record by hand (ADR 0036, 0040). A suspect kit (`assets/rigs/kit/`, and `assets/rigs/kit-1893/` in period dress) needs the owner's likeness record on its sheet of every allowed head and body, and an agent never signs it by hand. A suspect takes head and body from one kit group, `male` or `female` (ADR 0041). A posed scene is a case scene, and all its suspects take one pose and one expression (ADR 0040). A companion's dog rig in `assets/rigs/<companion id>/` is art for the video pack only: it is cut from the book's signed companion master, its full figure needs the owner's likeness record, and every file needs `commercial_use` and `video_use` true. A book's `assets/books/<slug>/video/` holds the video approvals of its case pictures and its case backgrounds. An agent writes an approval only to record one that the owner stated. A background needs the owner's likeness record, and an agent never signs it by hand (ADR 0042).
- **A cover or a thumbnail picture may be polished in an outside image tool (Gemini), by the owner only.** The app makes no call. The record names the tool, the polished image, the prompt and the terms page with its access date (`[asset.part.polish]`). A cover is traced to vectors after the polish. A thumbnail picture is traced first and polished after (ADR 0006, amendment 1). The polish never sees the series character: the composer places her on top of the polished layer. Never polish a rig part, a case scene, a series character master or a companion master. Disclosure stays "yes" for images.
- **Print-correct and reproducible.** Page size = trim + bleed, fonts embedded, margins within KDP limits. Every puzzle comes from a stored seed.
- **Secrets stay in `.env`** if any exist (none are needed for v1). Never log or export a key or the `.env` file.
- **Per-book artifacts** go to `book/out/<slug>/` and nowhere else; the six files are listed in [ARCHITECTURE §8](book/docs/ARCHITECTURE.md), plus the optional video pack files (`video_pack.json`, or `video_pack/` for a case book) that only `video-pack` writes (ADR 0027, ADR 0038). The only exception is `preview`'s review copies, which go to the git-ignored `book/previews/<slug>/` (ADR 0025) and are never uploaded.
- `book/session_log/` (if present) holds the owner's personal notes. Never modify, move, or stage it.
- Never change the book database with SQL or a script that opens it. Use a CLI command. If none fits, report the gap.

### The video (`video/`)

ADR numbers in this part are the video's, in `video/docs/decisions/`.

- **No invented book facts.** Book title, words, grids, answers and story text come only from the book's video packs (`video_pack.json`, or one `video_pack/case-<nnn>.json` per video case). The attribution badge text is `From: {Book Title} on Amazon`, with the title from that file. Clues, hooks, video titles and narration may be new text, only in a validated and approved episode spec or narration script. Every answer is a word from the pack. Narration may retell pack story text in the first person only through the spec's `retold` keys, with the pack text kept on screen ([ADR 0014](video/docs/decisions/0014-first-person-retelling.md)). A killer's POV cold open ([ADR 0023](video/docs/decisions/0023-killer-pov-cold-open.md)) takes its facts only from the factory's `case-<nnn>-cold-open.md` for that case. It shows the pack's rooms and rigs and the channel's own code-drawn art. A masked frame shows only traits listed in `SHARED_TRAITS`. Its words live in the spec's `pov_cold_open` block. It never shows a person harmed: the victim appears only standing, and afterwards only objects and shadows show what happened. (The silhouette cold open of ADR 0022 is superseded and its spec block is refused.)
- **Book cap.** All videos of one book together show at most the configured number of its printed grids (starting value 30). At most `max_video_cases` mysteries of a book are filmed (`video/config/book-themes.json`). A video of a capped book never shows a word, solution or culprit of a book-only mystery ([ADR 0016](video/docs/decisions/0016-per-case-visual-variety.md)). From format 3 the packs name the filmed cases, and no data of a book-only case is imported ([ADR 0017](video/docs/decisions/0017-video-pack-format-3.md)).
- **Held cases and approval.** The writer judges each case alone. A held case gets no new pack, and `video_pack/index.json` lists it ([ADR 0005](docs/decisions/0005-run-b-shared-contract-held-cases-and-sync.md)). A spec approval records a digest of the words and grids that the spec uses. If they change, the owner approves again.
- **Rotation.** Two videos in a row come from different books. `release` warns when they do not.
- **Audience.** Every quiz episode spec states `audience`. A `made_for_kids` episode has no comment prompt.
- **Case folders.** `video/cases/<case_slug>/` holds a case's theme, notes, missing inputs and generated art.
- **Video code never writes into `book/` or `assets/`.** `import-book` checks the pack's assets in place under `assets/` ([ADR 0008](docs/decisions/0008-one-shared-assets-folder.md)) and copies only the pack files into `video/input/books/<slug>/`. Finished files go only to `video/output/<slug>/<episode>/`. Caches go to `video/cache/`, temp files to `video/work/`.
- **Licence gate.** The render refuses any font, art or audio file that has no entry in its folder's `LICENCES.toml` or in `fonts.toml`. Add an entry only after opening the asset's own licence and source page, and record the access date. A case scene of a format 4 pack also needs `video_use = true`, or the owner's entry for those bytes in `video/config/art-approvals.toml` ([ADR 0018](video/docs/decisions/0018-video-pack-format-4.md)). In a format 5 pack, `video_use = true` in the pack clears a case picture for video. A `video_use = false` in its record still refuses ([ADR 0019](video/docs/decisions/0019-video-pack-format-5.md)). Only the owner approves.
- **Untrusted input:** the video packs, episode specs and narration scripts. Parse as strict JSON, validate, and reject on error. Never repair silently. Unknown keys are rejected in episode specs and narration scripts. In a video pack they are a warning, because the factory may add fields before this tool reads them (ADR 0002). A `format_version` that this project does not read is always an error (video packs: 2 to 7).
- **No network calls by the app.** TTS runs locally. Any outbound call is a Decision.
- **No dead frames.** The picture always has motion. The motion comes from animated elements: characters, timers, reveals and transitions. The camera may stay still ([ADR 0008](video/docs/decisions/0008-no-dead-frames.md)). All text and the badge stay inside the safe zone from `video/config/video.toml`.
- **Reveals are exact.** A highlight covers exactly the cells of its placement, and those cells spell the word. A clue reveal lights exactly the cells that spell the pack's clue. The "spot the difference" game may show a copy of a grid crop with changed letters. Read in order, 4 or 5 new letters spell a placed word of that puzzle, never part of the answer ([ADR 0020](video/docs/decisions/0020-living-scenes-and-outlier-packaging.md)). A spec with no word for the game changes 3 letters. The unchanged crop comes from the pack.
- **One mystery per case file video.** A `case_file` video shows one mystery and never the finale ([ADR 0009](video/docs/decisions/0009-case-file-mode.md), [ADR 0012](video/docs/decisions/0012-spotlight-cases-main-format.md)).
- **Tunable values live in config** (`video/config/video.toml`, `video/config/themes/`), never as constants in code: stage size, safe zone, pacing, audio levels.
- **Owner approvals come by question and answer** ([ADR 0003](docs/decisions/0003-approval-by-question-and-answer.md)). For an `art-approval` or a `video-approval`, run `factory approve propose` (or `propose-batch --id <batch> --item kind=file ...` for many items at once), ask one question that starts `[approve:<id>]` with the choices Approve, Reject and Needs change, then run `factory approve apply`. Never set `answers` in a question call, and never write `approvals/receipts/` or `video/config/art-approvals.toml` by hand. A changed file voids its receipt. A likeness record also goes through this flow: Claude opens the picture, runs the fixed check, writes the check into `--compared-with`, and runs `factory approve propose --kind likeness --compared-with "..."` (or `propose-batch --compared-with "..." --item likeness=<file>` for one figure's pictures). The record it writes says the owner approved it and that Claude prepared it. Claude cannot run a reverse image search, and the check text must say so. A changed picture voids the receipt. A book concept goes through the same flow with `factory approve propose --kind concept --file book/research/concepts/<id>.json`; `apply` sets it to approved. Licence flags and spec re-approval still follow their own rules above, until a Slice moves them here.
- **The tool never uploads.** The owner uploads, reviews the episode spec or narration script before render, and answers YouTube's AI-use question.

## Workflow: three sizes of change

Name the size in your first reply. Between two sizes, pick the smaller and say so.

- **Tweak:** bug fix, wording, styling, refactor with no behaviour change.
- **Slice:** a user-visible feature on the existing stack and data formats.
- **Decision:** a new dependency, service, data store or model; personal data leaving the machine; an outside call; a stored format that needs a migration. Stop: a written plan, approved before any code. Follow [.claude/rules/research.md](.claude/rules/research.md).
- **A change to a domain rule, a guardrail or a security control is a Slice.** Say so in the plan and in the commit message in three lines: what changes, why, what stays. The rules that guard KDP, YouTube and licence duties still bind until changed.

The plan and documents each size needs, and the step-by-step procedure: the [slice skill](.claude/skills/slice/SKILL.md).

- Stay inside the task. Do not refactor, rename, or reformat nearby code, and do not add a dependency, without saying why first.
- Describe what is built. Do not document planned work as done, and do not write requirement wording ahead of a Slice.

## Tests

- Tests use temporary directories and fixtures only: no real data, logs, output, database, or live service call.
- Never weaken or remove a test to make the gate pass.
- **Thorough tests here:** each member lists its own, under Tests in [book/CLAUDE.md](book/CLAUDE.md#tests-and-done) and [video/CLAUDE.md](video/CLAUDE.md#tests). At the root: the guard hooks.

Test tiers and the rest of the policy: [slice skill §3](.claude/skills/slice/SKILL.md#3-build).

## Done

- The gate passes: `.\check.ps1`. It runs the root checks, then each member's gate from its own folder. Use `.\check.ps1 -Quick` while working. A Tweak to documents alone needs no gate.
- A change that users can see has been run by the agent, and the report says what was seen.
- Never say a test or check passed unless it ran in this session. List what was not verified.

Final report, short: **Implemented**, **Verification**, **Documentation**, **Outstanding**.

## Architecture rules

- Clean Architecture: source dependencies point only inward (domain, application, adapters, infrastructure). Never import from an outer layer; if an inner layer needs something outside, declare a port in `application/` and implement it in an outer layer. Details: [ARCHITECTURE §2](docs/ARCHITECTURE.md#2-components).
- Business rules go in `domain/` or `application/`, never in adapters or infrastructure. Concrete classes are wired only in the composition root (`main.py`).
- A change to the layers or to who may import whom is a Decision.

## Code conventions

- Descriptive names, never single letters (`record`, `client`, not `r`, `c`), including in comprehensions and lambdas. Exceptions: loop indices `i`, `j`, and `_`.
- One concept per file, grouped in a package named for the concern. Do not split a small, cohesive module to follow the pattern.
- Comments give reasons and trade-offs, not what the code does.
- Treat inputs from outside the program (uploads, pasted text, web pages, model output) as untrusted: validate at the boundary. No secrets or personal data in logs or commits.

## Working style

- Give commands for Windows PowerShell.
- Do not overstate what the system does or claim experience it lacks.
- Before staging or committing, confirm the root with `git rev-parse --show-toplevel`. Commit messages follow `.claude/skills/commit/SKILL.md`.

## Guardrails

Guardrails differ by tool. Follow the rules above even where your tool does not enforce them.

| Tool | Enforced by |
|---|---|
| Every tool | `.githooks/pre-commit` (secret files and credentials), `.githooks/commit-msg` (message limits) |
| Claude Code | `.claude/settings.json` and the hooks in `.claude/hooks/` |
| OpenCode | `.opencode/opencode.jsonc` |
| Kilo Code | `.kilo/kilo.jsonc`, `.kilo/plugin/guard.js` |
| Kiro | `.kiro/hooks/guard.json` |
| Antigravity | `.agents/hooks.json` |

- Never read `.env` files, keys or `secrets/`.
- Never force-push, discard work, delete recursively, use `git add -A` or `git add .`, or skip hooks with `--no-verify`.
- Ask before a `git push` or a dependency change. Never publish to a remote registry. An edit to a guardrail file, `pyproject.toml` or `uv.lock` needs no ask, but say it in the report.
- Extra protected paths go in `.claude/hooks/protected_paths.json`, and in the deny rules of `.claude/settings.json` and `.opencode/opencode.jsonc`.
- Hook tests: `uv run pytest .claude/hooks/tests -q`.
- Edit the guardrails only for the task at hand, and keep the deny list and the push rule.
