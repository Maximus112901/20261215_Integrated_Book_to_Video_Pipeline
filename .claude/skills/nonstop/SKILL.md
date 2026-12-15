---
name: nonstop
description: Run a Slice or Decision task from research to completion with one stop at the start for the owner's decisions. Only the owner starts it, with /nonstop <task>.
argument-hint: <task, for example Run A>
disable-model-invocation: true
model: sonnet
---

# Non-stop build

Task: $ARGUMENTS

If the task line is empty, take the "Next" item in [ROADMAP](../../../docs/ROADMAP.md#status-and-resume-point) and name it in your first reply. If that step is the owner's to do, say so and ask for a task.

This skill adds an order of work to the [slice skill](../slice/SKILL.md). The rules in [AGENTS.md](../../../AGENTS.md) and the slice skill still apply. Name the size in your first reply. If the task is a Tweak, say so and follow the slice skill alone.

## 1. Prepare (no code)

1. Read the roadmap, then the decisions that cover the task. Read the code that the task touches.
2. Load the project skill for each kind of work in the task. These skills live under `book/.claude/skills/`:

| Work | Skill |
|---|---|
| Book content from a niche | `content` |
| Cover art or layout, cover colours | `cover-designer`, `colour-palette` |
| Interior art and scenes, interior greys | `interior-art`, `interior-palette` |
| Niche ideas or checks | `research` |
| Running or screenshotting the book app | `run-app` |

3. Run `git status`. Name the uncommitted changes that are not yours. Keep them out of your work.
4. Research if needed. A Decision always needs it, as [research.md](../../rules/research.md) says. A Slice needs it only for facts that you cannot get from the repository.
5. Write the acceptance criteria as a numbered list. Each criterion states how you will check it: a test, a command or a thing to look at. Mark each criterion that only the owner can judge.
6. For image work, also write the limits before the first picture: the number of seeds, the number of prompt rounds and what fails a picture.
7. Collect every open question that could stop the build later. Include these:
   - choices that are the owner's: scope, wording, look, defaults
   - inputs that only the owner can supply, for example saved Amazon pages, screenshots or voice recordings
   - actions that need permission: a new dependency, an edit to `pyproject.toml`, `uv.lock`, a config or a guardrail file, a push or a commit
   - records that only the owner may approve: likeness records, licence permissions and video approvals
   - an earlier Slice that is built and not yet checked
8. List the owner gates that will remain after the build (see §3). Tell the owner about them at the stop.
9. For a Decision, write the plan and the ADR draft.

## 2. One stop

Post these together, then ask:

- the plan (the block in slice skill §2)
- the acceptance criteria, and the image limits if any
- the owner gates that will remain
- for a Decision: links to the plan and the ADR draft
- the questions, each with your recommended answer. Use AskUserQuestion.

A Decision stops here for approval of its plan. A Slice, or a Decision whose plan the owner already approved, stops only if a question is open. With none, post the plan and criteria, then build.

## 3. Build to completion

After the answers, work until every criterion is met. Do not stop to report progress or to ask for permission to continue.

- If a new question has a safe, reversible default, use the default and record it for the report.
- Run long jobs in the background: renders, image generation, tracing and full previews. A foreground command stops at 10 minutes. Do independent work while you wait.
- Stop only for these:
  - a new Decision that the approval did not cover
  - a conflict with a domain rule
  - an action that is hard to reverse or visible outside this machine
  - a blocker that only the owner can remove
  - an owner gate in the list below
- Before you stop, finish all work that does not depend on the answer.

**Owner gates.** The approval at the start does not pass these:

- approval of new art pages before you install them in `designs/`
- an owner's likeness record, licence permission or video approval
- anything on KDP or YouTube: upload, publish and the Print Previewer. `mark-published` records what the owner did.

Prepare each gate fully: candidates, previews, sheets and the exact command that comes next.

- Do not reduce a criterion, a test or an image limit to finish. If a criterion cannot be met, report it as not met.
- Do not make a branch or worktree. Do not commit or push unless the owner asked for it.

## 4. Finish

1. Do slice skill §4. Run review commands only as it says. If one cannot run here, say so under Outstanding.
2. Check each acceptance criterion in this session.
3. Update the roadmap status once, in 15 lines or fewer.
4. Give the final report from AGENTS.md. Add a table of the criteria: met, not met or owner to judge, with the evidence. List the defaults that you chose during the build, and the owner gates that are still open.
