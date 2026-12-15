---
name: slice
description: >-
  Procedure for building one change in this project at the right weight. Use at the start of any
  feature, fix, or refactor to name its size, plan it, test it by risk, and finish it.
---

# Slice

## 1. Name the size

Name it as [CLAUDE.md](../../../CLAUDE.md#workflow-three-sizes-of-change) defines the sizes. Then:

| Size | Plan | Documents |
|---|---|---|
| **Tweak** | None. Go to step 3 | Commit message only |
| **Slice** | Step 2, then build | ROADMAP status; README if usage changes; ARCHITECTURE only if a component or stored format changes |
| **Decision** | Stop: write a plan and an ADR draft from [docs/decisions/0000-template.md](../../../docs/decisions/0000-template.md), follow [research.md](../../../.claude/rules/research.md), and wait for approval via `ask_question` before any code | The ADR, plus the Slice documents |

If another Slice is built and not yet checked, check that one first.

## 2. Plan (Slice only)

Post this in chat, ten lines at most, then build without waiting unless something in it is the owner's call:

```text
Slice: <name>
Does: <what the owner will be able to do>
Touches: <packages or pages>
Not doing: <the nearest thing left out>
Tests: <thorough where / light where>
Accept: <one line the owner can check>
```

## 3. Build

- Stay inside the plan. The workflow and domain rules in `CLAUDE.md` and `AGENTS.md` apply.
- Test where a bug would be silent or costly; keep the rest light. The project's own thorough list and the fixture and never-weaken rules are in [CLAUDE.md](../../../CLAUDE.md#tests).
  - Thorough (expected, invalid, edge cases): code where a bug would be silent or costly, and parsers of untrusted input.
  - Light: each public behaviour gets one success and one failure. Each page or command gets one smoke test (it loads, its main action works); put rules in a pure module and unit-test them there.
  - None: text constants, layout, animations, private helpers, and behaviour the language or a library already guarantees.
- A Slice's new test lines should not exceed its new source lines. If they do, say why in the report.
- Fix or delete a flaky test in the session that sees it.

## 4. Finish

1. Run the gate as [CLAUDE.md](../../../CLAUDE.md#done) says: `.\check.ps1 -Quick` while working, `.\check.ps1` at the end.
2. If the change is user-visible: run the app and use the feature yourself, then write down what you saw. If you cannot run it, say so.
3. Perform quality and simplification review on the diff (check for duplicated logic, shallow nesting, adherence to `CLAUDE.md` naming and Clean Architecture rules; use a `self` subagent if a fresh review pass helps). Perform a security review if untrusted input, secrets, sign-in, asset/licence gates, or permissions changed.
4. Documents: update those the table in step 1 lists for the size.
5. Give the owner a checklist of five lines or fewer for their own pass: what they should look at that a scripted check cannot judge (wording, layout, feel), not a repeat of what you already ran.

## Report

Use the final report headings in [CLAUDE.md](../../../CLAUDE.md#done) (**Implemented**, **Verification**, **Documentation**, **Outstanding**); **Outstanding** includes what was not verified.
