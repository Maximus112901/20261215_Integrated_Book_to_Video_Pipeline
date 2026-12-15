# AGENTS.md — Antigravity Project Instructions

This repository supports both Claude Code (`CLAUDE.md`, `.claude/`) and Antigravity (`AGENTS.md`, `.agents/`).
Read [CLAUDE.md](CLAUDE.md) for the complete project specification; this file captures the mandatory rules and maps Claude Code workflows to Antigravity tools.

## Session Start & Current State

- Read the `## Status and resume point` section of the root [ROADMAP](../docs/ROADMAP.md) before starting implementation work.
- Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the **as-built** system (keep section numbers stable).
- Read [config/detective-bible.md](config/detective-bible.md) before writing or editing any case video script, and [docs/packaging-procedure.md](docs/packaging-procedure.md) before titles, thumbnails, or scripts.

## Non-Negotiable Domain Rules

The only copy is in the root [AGENTS.md](../AGENTS.md#domain-rules-non-negotiable). Read it before you change `video/`.

## Architecture & Code Conventions

- **Clean Architecture (`tests/test_architecture.py`):** Dependencies point only inward (`domain` -> `application` -> `adapters` -> `infrastructure`). Only `src/kdp_longform/main.py` wires concrete classes. Put business rules in `domain/` or `application/`.
- **Naming & style:** Descriptive names everywhere (never single-letter variables, including in comprehensions/lambdas; only `i`, `j`, and `_` are exempt). One concept per cohesive module. Comments explain *why*, not *what*. Ruff: `line-length = 100`.
- **Commands:** Give and run commands for **Windows PowerShell** from `video/` using `uv`.

## Workflow: Three Sizes of Change

Name the size (`Tweak`, `Slice`, or `Decision`) in your first reply (choose the smaller if between two) and use the root `.agents/skills/` procedures (`../.agents/skills/`):

- **Tweak:** Bug fix, wording, styling, or behavior-preserving refactor. No plan needed; commit message only.
- **Slice:** User-visible feature on the existing stack and data formats. Use `../.agents/skills/slice/SKILL.md`.
- **Decision:** New dependency, service, data store, or model; data leaving the machine; security control; domain rule or layer-rule change; stored format migration. **Stop before writing any code:** follow [.claude/rules/research.md](.claude/rules/research.md) (primary sources + `docs/REFERENCES.md`), draft a plan and ADR (`docs/decisions/0000-template.md`), and ask the owner for approval via `ask_question`.
- For autonomous multi-step runs, follow `../.agents/skills/nonstop/SKILL.md` (single stop for owner decisions via `ask_question`).

## Verification & Done Gate

- Fast feedback while working: `.\check.ps1 -Quick` (`uv run pytest tests -q -n auto --dist loadfile`).
- Required full gate: `.\check.ps1` (`ruff check`, `ruff format --check`, and `pytest` on `tests/`). Docs-only Tweaks need no gate.
- Never weaken or remove a test to pass the gate. No full MP4 renders or live network calls in default tests.
- Never report a check or behavior as verified unless run in this session; if user-visible, run it and report what was observed.
- End with a short report: **Implemented**, **Verification**, **Documentation**, **Outstanding**.

## Guardrails & Protected Files

- Do **not** read or commit secrets (`.env*`, `secrets/**`, `*.pem`, `*.key`) and do **not** edit `.git/**`.
- Do **not** edit `.claude/**`, `pyproject.toml`, or `uv.lock`, or run `uv add`/`uv remove`/`pip install`, without asking the user first.
- Never run destructive commands (`rm -rf`, `git reset --hard`, `git clean -f`, `git push --force`, `git branch -D`), `git add -A`, `git add .`, or `--no-verify`.
- Never push to a remote unless explicitly asked. Commits must follow `../.agents/skills/commit/SKILL.md` and pass the root `.githooks/commit-msg`.
