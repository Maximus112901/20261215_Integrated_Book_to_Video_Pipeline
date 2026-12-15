---
name: nonstop
description: >-
  Run a Slice or Decision task from research to completion with one stop at the start for the
  owner's decisions. Use when the owner requests a nonstop or end-to-end milestone build.
---

# Non-stop build

If no task is specified, take the "Next" item in [ROADMAP](../../../docs/ROADMAP.md#status-and-resume-point) and name it in your first reply.

This skill adds an order of work to the [slice skill](../slice/SKILL.md). The rules in [CLAUDE.md](../../../CLAUDE.md), [AGENTS.md](../../../AGENTS.md), and the slice skill still apply. Name the size in your first reply. If the task is a Tweak, say so and follow the slice skill alone.

## 1. Prepare (no code)

1. Read the roadmap, the plan, and the decisions that cover the task. Read the code that the task touches.
2. Research if needed. A Decision always needs it, as [research.md](../../../.claude/rules/research.md) says. A Slice needs it only for facts that you cannot get from the repository.
3. Write the acceptance criteria as a numbered list. Each criterion states how you will check it: a test, a command, or a thing to look at. Mark each criterion that only the owner can judge.
4. Collect every open question that could stop the build later. Include these:
   - choices that are the owner's: scope, wording, look, defaults
   - inputs or files that only the owner can supply
   - actions that need the owner's permission, such as a new dependency or an edit to a protected file
   - an earlier Slice that is built and not yet checked
5. For a Decision, write the plan and the ADR draft.

## 2. One stop

Post these together, then ask:

- the plan (the block in slice skill §2)
- the acceptance criteria
- for a Decision: links to the plan and the ADR draft
- the questions, each with your recommended answer. Use `ask_question`.

A Decision always stops here for approval, even with no questions. A Slice with no open questions does not stop: post the plan and criteria, then build.

## 3. Build to completion

After the answers, work until every criterion is met. Do not stop to report progress or to ask for permission to continue.

- If a new question has a safe, reversible default, use the default and record it for the report.
- Stop only for these:
  - a new Decision that the approval did not cover
  - a conflict with a domain rule
  - an action that is hard to reverse or visible outside this machine
  - a blocker that only the owner can remove
- Before you stop for a blocker, finish all work that does not depend on it.
- Do not reduce a criterion or a test to finish. If a criterion cannot be met, report it as not met.
- Do not commit or push unless the owner asked for it.

## 4. Finish

1. Do all of slice skill §4.
2. Check each acceptance criterion in this session.
3. Give the final report from `CLAUDE.md` (**Implemented**, **Verification**, **Documentation**, **Outstanding**). Add a table of the criteria: met, not met, or owner to judge, with the evidence. List the defaults that you chose during the build.
