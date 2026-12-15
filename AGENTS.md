# Project Guidelines

## Project

- **What it is:** 20261215_Integrated_Book_to_Video_Pipeline: TODO: describe the project
- **Stack:** Python via uv, Ruff, pytest
- **Flow and modes:** see [ARCHITECTURE §1](docs/ARCHITECTURE.md#1-overview).

Run commands from the repository root. Where things are:

| Need | File |
|---|---|
| Status, resume point, what is next | [docs/ROADMAP.md](docs/ROADMAP.md) (read the status section when a session starts; Claude Code prints it with a hook. Its header says how to update it) |
| Design as built | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Requirements | [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) |
| Decisions and their sources | [docs/decisions/](docs/decisions/), [docs/REFERENCES.md](docs/REFERENCES.md) |
| Risks | [docs/RISKS.md](docs/RISKS.md) |
| Ideas, later phases, not planned | [docs/BACKLOG.md](docs/BACKLOG.md) |

## Domain rules (non-negotiable)

Rules that must hold whatever the task says. Write each as something an agent can check. Examples of the kind of rule that belongs here: what may never be invented, which folders generated output must not overwrite, which sources are permitted, where personal data may go.

- TODO: replace this line with the project's first rule.

## Workflow: three sizes of change

Name the size in your first reply. Between two sizes, pick the smaller and say so.

- **Tweak:** bug fix, wording, styling, refactor with no behaviour change.
- **Slice:** a user-visible feature on the existing stack and data formats.
- **Decision:** a new dependency, service, data store or model; personal data leaving the machine; a security control; a change to a domain rule above; a stored format that needs a migration. Stop: a written plan, approved before any code. Follow [.claude/rules/research.md](.claude/rules/research.md), whichever files you touch.

The plan and documents each size needs, and the step-by-step procedure: the [slice skill](.claude/skills/slice/SKILL.md).

- Stay inside the task. Do not refactor, rename, or reformat nearby code, and do not add a dependency, without saying why first.
- Describe what is built. Do not document planned work as done, and do not write requirement wording ahead of a Slice.

## Tests

- Tests use temporary directories and fixtures only: no real data, logs, output, database, or live service call.
- Never weaken or remove a test to make the gate pass.
- **Thorough tests here:** TODO list the code where a bug would be silent or costly, and parsers of untrusted input.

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
- Ask before a `git push`, a dependency change, or an edit to a guardrail file, `pyproject.toml` or `uv.lock`.
- Extra protected paths go in `.claude/hooks/protected_paths.json`, and in the deny rules of `.claude/settings.json` and `.opencode/opencode.jsonc`.
- Hook tests: `uv run pytest .claude/hooks/tests -q`.
- Do not edit the guardrails unless asked.
