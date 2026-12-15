# Project Guidelines

## Project

- **What it is:** `kdp_longform`, a local tool for one person on Windows. It turns the owner's Amazon KDP puzzle books into 16:9 long-form YouTube videos (1920x1080, 9–30 min): **Quiz Challenge** (built first, [ADR 0005](docs/decisions/0005-quiz-challenge-mode.md)), **Ambient Puzzle Sessions** and **Cozy Mystery Storytime**, with AI-voiced narration. It does not upload to YouTube. **Main format: spotlight cases**, one mystery of a book per video with single-word rounds, break games and the detective Auburn Curls ([ADR 0012](docs/decisions/0012-spotlight-cases-main-format.md), [plan](docs/plans/spotlight-case-format.md)). It builds on Case File ([ADR 0009](docs/decisions/0009-case-file-mode.md)) and replaces its free-solve round and Cozy Mystery Storytime. Quiz Challenge stays built with no new work.
- **Stack:** Python 3.13 via uv, Ruff, pytest, Pillow, ffmpeg as a subprocess (ADR 0001, 0004, 0007), numpy and local TTS with Kokoro-82M through kokoro-onnx (ADR 0003). PyMuPDF for SVG and PDF book art (ADR 0001, [ADR 0010](docs/decisions/0010-book-art-in-videos.md)). Node 22, HyperFrames 0.10.30 with GSAP and Chrome headless shell for the character scenes, the clue scenes and the cold open, installed in `work/hf_cold` (ADR 0007, [ADR 0011](docs/decisions/0011-character-scenes.md), [ADR 0023](docs/decisions/0023-killer-pov-cold-open.md), [ADR 0024](docs/decisions/0024-gsap-engine-for-detective-and-story-screens.md)). pydantic is not used: parsers are standard library (`application/strict_json.py`).
- **Detective voice:** read [config/detective-bible.md](config/detective-bible.md) before you write or edit a case video script. Each script has its four signature lines, one hunch and one opinion.
- **Packaging:** follow [docs/packaging-procedure.md](docs/packaging-procedure.md) for titles and thumbnails, before you write a script.
- **Source books:** the sibling project `..\20261117_Amazon_KDP` (Puzzle Book Factory). It is read-only from here. Books enter through its `video_pack.json` export (ADR 0002).
- **Target design:** [docs/PLAN.md](docs/PLAN.md) (approved 2026-11-29, not yet built). **Flow and modes as built:** [ARCHITECTURE §1](docs/ARCHITECTURE.md#1-overview).

Run commands from the repository root. Where things are:

| Need | File |
|---|---|
| Status, resume point, what is next | [docs/ROADMAP.md](docs/ROADMAP.md) (a SessionStart hook prints the status section; its header says how to update it) |
| Target design (approved, not built) | [docs/PLAN.md](docs/PLAN.md) |
| Niche research worksheet (owner fills in) | [docs/research/youtube-niche-worksheet.md](docs/research/youtube-niche-worksheet.md) |
| Design as built | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Requirements | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Decisions and their sources | [docs/decisions/](docs/decisions/), [docs/REFERENCES.md](docs/REFERENCES.md) |
| Risks | [docs/RISKS.md](docs/RISKS.md) |
| Ideas, later phases, not planned | [docs/BACKLOG.md](docs/BACKLOG.md) |

## Domain rules (non-negotiable)

Rules that must hold whatever the task says. Write each as something an agent can check. Examples of the kind of rule that belongs here: what may never be invented, which folders generated output must not overwrite, which sources are permitted, where personal data may go.

- **No invented book facts.** Book title, words, grids, answers and story text come only from the book's video packs (`video_pack.json`, or one `video_pack/case-<nnn>.json` per video case). The attribution badge text is `From: {Book Title} on Amazon`, with the title from that file. Clues, hooks, video titles and narration may be new text, only in a validated and approved episode spec or narration script. Every answer is a word from the pack. Narration may retell pack story text in the first person only through the spec's `retold` keys, with the pack text kept on screen ([ADR 0014](docs/decisions/0014-first-person-retelling.md)). A killer's POV cold open ([ADR 0023](docs/decisions/0023-killer-pov-cold-open.md)) takes its facts only from the factory's `case-<nnn>-cold-open.md` for that case. It shows the pack's rooms and rigs and the channel's own code-drawn art. A masked frame shows only traits listed in `SHARED_TRAITS`. Its words live in the spec's `pov_cold_open` block. It never shows a person harmed: the victim appears only standing, and afterwards only objects and shadows show what happened. (The silhouette cold open of ADR 0022 is superseded and its spec block is refused.)
- **Book cap.** All videos of one book together show at most the configured number of its printed grids (starting value 30). At most `max_video_cases` mysteries of a book are filmed (`config/book-themes.json`). A video of a capped book never shows a word, solution or culprit of a book-only mystery ([ADR 0016](docs/decisions/0016-per-case-visual-variety.md)). From format 3 the packs name the filmed cases, and no data of a book-only case is imported ([ADR 0017](docs/decisions/0017-video-pack-format-3.md)).
- **Rotation.** Two videos in a row come from different books. `release` warns when they do not.
- **Audience.** Every quiz episode spec states `audience`. A `made_for_kids` episode has no comment prompt.
- **Case folders.** `cases/<case_slug>/` holds a case's theme, notes, missing inputs and generated art.
- **Never write into the KDP project.** `import-book` copies from it into `input/books/<slug>/`. Finished files go only to `output/<slug>/<episode>/`. Caches go to `cache/`, temp files to `work/`.
- **Licence gate.** The render refuses any font, art or audio file that has no entry in its folder's `LICENCES.toml` or in `fonts.toml`. Add an entry only after opening the asset's own licence and source page, and record the access date. A case scene of a format 4 pack also needs `video_use = true`, or the owner's entry for those bytes in `config/art-approvals.toml` ([ADR 0018](docs/decisions/0018-video-pack-format-4.md)). In a format 5 pack, `video_use = true` in the pack clears a case picture for video. A `video_use = false` in its record still refuses ([ADR 0019](docs/decisions/0019-video-pack-format-5.md)). Only the owner approves.
- **Untrusted input:** the video packs, episode specs and narration scripts. Parse as strict JSON, validate, and reject on error. Never repair silently. Unknown keys are rejected in episode specs and narration scripts. In a video pack they are a warning, because the factory may add fields before this tool reads them (ADR 0002). A `format_version` that this project does not read is always an error (video packs: 2, 3, 4 and 5).
- **No network calls by the app.** TTS runs locally. Any outbound call is a Decision.
- **No dead frames.** The picture always has motion. The motion comes from animated elements: characters, timers, reveals and transitions. The camera may stay still ([ADR 0008](docs/decisions/0008-no-dead-frames.md)). All text and the badge stay inside the safe zone from `config/video.toml`.
- **Reveals are exact.** A highlight covers exactly the cells of its placement, and those cells spell the word. A clue reveal lights exactly the cells that spell the pack's clue. The "spot the difference" game may show a copy of a grid crop with changed letters. Read in order, 4 or 5 new letters spell a placed word of that puzzle, never part of the answer ([ADR 0020](docs/decisions/0020-living-scenes-and-outlier-packaging.md)). A spec with no word for the game changes 3 letters. The unchanged crop comes from the pack.
- **One mystery per case file video.** A `case_file` video shows one mystery and never the finale ([ADR 0009](docs/decisions/0009-case-file-mode.md), [ADR 0012](docs/decisions/0012-spotlight-cases-main-format.md)).
- **Tunable values live in config** (`config/video.toml`, `config/themes/`), never as constants in code: stage size, safe zone, pacing, audio levels.
- **The tool never uploads.** The owner uploads, reviews the episode spec or narration script before render, and answers YouTube's AI-use question.

## Workflow: three sizes of change

Name the size in your first reply. Between two sizes, pick the smaller and say so.

- **Tweak:** bug fix, wording, styling, refactor with no behaviour change.
- **Slice:** a user-visible feature on the existing stack and data formats.
- **Decision:** a new dependency, service, data store or model; personal data leaving the machine; a security control; a change to a domain rule above; a stored format that needs a migration. Stop: a written plan, approved before any code. Follow [.claude/rules/research.md](.claude/rules/research.md) even when no file it is scoped to has been touched.

The plan and documents each size needs, and the step-by-step procedure: the [slice skill](.claude/skills/slice/SKILL.md).

- Stay inside the task. Do not refactor, rename, or reformat nearby code, and do not add a dependency, without saying why first.
- Describe what is built. Do not document planned work as done, and do not write requirement wording ahead of a Slice.

## Tests

- Tests use temporary directories and fixtures only: no real data, logs, output, database, or live service call.
- Never weaken or remove a test to make the gate pass.
- **Thorough tests here:** the `video_pack.json` loader, the episode spec parser and the narration script parser (untrusted input); quiz round rules, points totals, round rhythm, length bands and the book cap; grid-cell to stage-pixel mapping; camera ROI clamping, keyframe interpolation and easing; timer and chapter timestamp math (YouTube's chapter rules); the audio duck schedule; ffmpeg command assembly (golden argument lists, Windows path escaping); the safe-zone check; segment cache keys. No full MP4 render in the default test run.

Test tiers and the rest of the policy: [slice skill §3](.claude/skills/slice/SKILL.md#3-build).

## Done

- The gate passes: `.\check.ps1`. Use `.\check.ps1 -Quick` while working. A Tweak to documents alone needs no gate.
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

`.claude/settings.json` denies destructive commands and secret reads and asks before a push. `.claude/hooks/guard_commands.py` is a second layer that reads shell commands before they run; it also blocks `git add -A`, `git add .` and `--no-verify`. `guard_commit.py` denies a commit that stages a secret file or credential. `.githooks/commit-msg` enforces the commit message limits. Edits to `.claude/`, `pyproject.toml` and `uv.lock`, and `uv add`/`uv remove`/`pip install`, ask first. Extra protected paths go in `.claude/hooks/protected_paths.json` and in `Edit(...)` deny rules in settings. Hook tests: `uv run pytest .claude/hooks/tests -q`. Do not edit the guardrails unless asked.
