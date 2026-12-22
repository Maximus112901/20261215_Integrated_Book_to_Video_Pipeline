# Project Guidelines

## Project

- **What it is:** `kdp_longform`, a local tool for one person on Windows. It turns the owner's Amazon KDP puzzle books into 16:9 long-form YouTube videos (1920x1080, 9–30 min): **Quiz Challenge** (built first, [ADR 0005](docs/decisions/0005-quiz-challenge-mode.md)), **Ambient Puzzle Sessions** and **Cozy Mystery Storytime**, with AI-voiced narration. It does not upload to YouTube. **Main format: spotlight cases**, one mystery of a book per video with single-word rounds, break games and the detective Auburn Curls ([ADR 0012](docs/decisions/0012-spotlight-cases-main-format.md), [plan](docs/plans/spotlight-case-format.md)). It builds on Case File ([ADR 0009](docs/decisions/0009-case-file-mode.md)) and replaces its free-solve round and Cozy Mystery Storytime. Quiz Challenge stays built with no new work.
- **Stack:** Python 3.13 via uv, Ruff, pytest, Pillow, ffmpeg as a subprocess (ADR 0001, 0004, 0007), numpy and local TTS with Kokoro-82M through kokoro-onnx (ADR 0003). PyMuPDF for SVG and PDF book art (ADR 0001, [ADR 0010](docs/decisions/0010-book-art-in-videos.md)). Node 22, HyperFrames 0.10.30 with GSAP and Chrome headless shell for the character scenes, the clue scenes and the cold open, installed in `work/hf_cold` (ADR 0007, [ADR 0011](docs/decisions/0011-character-scenes.md), [ADR 0023](docs/decisions/0023-killer-pov-cold-open.md), [ADR 0024](docs/decisions/0024-gsap-engine-for-detective-and-story-screens.md)). pydantic is not used: parsers are standard library (`application/strict_json.py`).
- **toon2d renders are modular** (`scripts/spikes/toon2d/`): render a video with `python -m toon2d.scenes PROJECT`, one clip per scene, never as one whole-video render. A new storyboard key that holds a time goes into `engine/toon2d/rebase.py`.
- **Detective voice:** read [config/detective-bible.md](config/detective-bible.md) before you write or edit a case video script. Each script has its four signature lines, one hunch and one opinion.
- **Packaging:** follow [docs/packaging-procedure.md](docs/packaging-procedure.md) for titles and thumbnails, before you write a script.
- **Source books:** the `book/` member (Puzzle Book Factory). Video code reads it and never writes it. Books enter through its `video_pack.json` export (ADR 0002).
- **Target design:** [docs/PLAN.md](docs/PLAN.md) (approved 2026-11-29, not yet built). **Flow and modes as built:** [ARCHITECTURE §1](docs/ARCHITECTURE.md#1-overview).

This is the `video/` member of the repository. Run commands from `video/`. Where things are:

| Need | File |
|---|---|
| Status, resume point, what is next | [root ROADMAP](../docs/ROADMAP.md) (read the status section when a session starts; its header says how to update it) |
| Target design (approved, not built) | [docs/PLAN.md](docs/PLAN.md) |
| Niche research worksheet (owner fills in) | [docs/research/youtube-niche-worksheet.md](docs/research/youtube-niche-worksheet.md) |
| Design as built | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Requirements | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Decisions and their sources | [docs/decisions/](docs/decisions/), [docs/REFERENCES.md](docs/REFERENCES.md) |
| Risks | [docs/RISKS.md](docs/RISKS.md) |
| Ideas, later phases, not planned | [docs/BACKLOG.md](docs/BACKLOG.md) |

## Domain rules (non-negotiable)

The only copy is in the root [AGENTS.md](../AGENTS.md#domain-rules-non-negotiable). Read it before you change `video/`.

## Workflow: three sizes of change

Name the size in your first reply. Between two sizes, pick the smaller and say so.

- **Tweak:** bug fix, wording, styling, refactor with no behaviour change.
- **Slice:** a user-visible feature on the existing stack and data formats.
- **Decision:** a new dependency, service, data store or model; personal data leaving the machine; an outside call; a stored format that needs a migration. Stop: a written plan, approved before any code. Follow [.claude/rules/research.md](../.claude/rules/research.md).
- **A change to a domain rule, a guardrail or a security control is a Slice.** Say so in the plan and in the commit message in three lines: what changes, why, what stays. The rules that guard KDP, YouTube and licence duties still bind until changed.

The plan and documents each size needs, and the step-by-step procedure: the [slice skill](../.claude/skills/slice/SKILL.md).

- Stay inside the task. Do not refactor, rename, or reformat nearby code, and do not add a dependency, without saying why first.
- Describe what is built. Do not document planned work as done, and do not write requirement wording ahead of a Slice.

## Tests

- Tests use temporary directories and fixtures only: no real data, logs, output, database, or live service call.
- Never weaken or remove a test to make the gate pass.
- **Thorough tests here:** the `video_pack.json` loader, the episode spec parser and the narration script parser (untrusted input); quiz round rules, points totals, round rhythm, length bands and the book cap; grid-cell to stage-pixel mapping; camera ROI clamping, keyframe interpolation and easing; timer and chapter timestamp math (YouTube's chapter rules); the audio duck schedule; ffmpeg command assembly (golden argument lists, Windows path escaping); the safe-zone check; segment cache keys. No full MP4 render in the default test run.

Test tiers and the rest of the policy: [slice skill §3](../.claude/skills/slice/SKILL.md#3-build).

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
- Before staging or committing, confirm the root with `git rev-parse --show-toplevel`. Commit messages follow [the root commit skill](../.claude/skills/commit/SKILL.md).

## Guardrails

The guard hooks are at the repository root ([ADR 0004](../docs/decisions/0004-guards-at-the-root-only.md)); see Guardrails in the root [AGENTS.md](../AGENTS.md#guardrails). Start a session at the root: a session started in `video/` has only the deny and ask lists of `.claude/settings.json`. Do not edit the guardrails unless asked.
