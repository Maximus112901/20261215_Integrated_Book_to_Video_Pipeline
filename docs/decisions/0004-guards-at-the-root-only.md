# ADR 0004: The guard hooks live at the repository root only

- **Status:** Accepted (2026-12-15). The owner approved the plan.
- **Size:** Decision (see `AGENTS.md`).

## Context

The move into one repository left three copies of the guard hooks and their tests: `.claude/`, `book/.claude/` and `video/.claude/`. The root copy already holds the rules of both members. The gate tests all three copies. A change to one rule must be made three times.

The member copies act only when a session starts inside `book/` or `video/`. Claude Code reads the shared settings file from the folder where the session starts [8]. The owner starts sessions at the root.

## Decision

- The hooks and their tests are in `.claude/hooks/` only.
- We delete `book/.claude/hooks/` and `video/.claude/hooks/`.
- The two member `settings.json` files lose their `hooks` blocks. Their deny and ask lists stay.
- We delete `video/.githooks/`. Git runs the root `.githooks/` only.
- Member skills and rules stay.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: root only | One rule set. A shorter gate | A session inside a member runs no hook |
| Keep the three copies | A member session stays guarded | Each change is made three times |
| Member settings call the root scripts | One rule set, and member sessions stay guarded | Couples each member to the parent path. Not needed for root sessions |

## What the sources do not establish

- [8] says which folder the settings come from. It does not say in plain words that a member session runs no root hook. We treat it so.
- The last part of the hooks page was not read.
- [9] asks for a design that is as small and simple as possible. That supports one copy. It also lists redundant checks as a security technique, which argues for keeping more than one. It says nothing about copies of one check.
- No paper or standard found covers duplicate guard copies.

## Consequences

- Start every session at the repository root.
- A session started inside `book/` or `video/` has the deny and ask lists, but no command guard, commit guard or research record.
- A new rule is written once.

## References

[8], [9] in [REFERENCES.md](../REFERENCES.md).
