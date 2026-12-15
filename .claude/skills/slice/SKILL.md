---
name: slice
description: Procedure for building one change in this project at the right weight. Use at the start of any feature, fix or refactor to name its size, plan it, test it by risk, and finish it.
---

# Slice

## 1. Name the size

Say it in the first reply. Between two sizes, pick the smaller and say so. The definitions are in [CLAUDE.md](../../../CLAUDE.md) "Workflow"; what each size needs:

| Size | Plan | Documents |
|---|---|---|
| **Tweak** | None; go to step 3 | Commit message only |
| **Slice** | Step 2 | ROADMAP status; ARCHITECTURE only if a component or stored format changes |
| **Decision** | Written plan and ADR draft for `docs/decisions/`, following `.claude/rules/research.md`; approved before any code | An ADR with a row in ARCHITECTURE §9, plus the Slice documents |

If another Slice is built and not yet checked (browser or PDF), check that one first.

## 2. Plan (Slice only)

Post this in chat, ten lines at most, then build without waiting unless something in it is the owner's call:

```text
Slice: <name>
Does: <what the owner will be able to do>
Requirements: <FR/NFR IDs>
Touches: <packages or pages>
Not doing: <the nearest thing left out>
Tests: <thorough where / light where>
Accept: <one line the owner can check in the browser or in the PDF>
```

## 3. Build

- Stay inside the plan. Say why before a refactor, rename or new dependency.
- Follow the domain rules and code conventions in [CLAUDE.md](../../../CLAUDE.md). Put any rule a page needs in a pure module.
- While building, run only the test files you touch (`uv run pytest tests/test_<name>.py -q`). The full gate runs once, in step 4.
- Tests by risk (the single home of the test policy; per-layer assertions are in `docs/ARCHITECTURE.md` §10):
  - Thorough (expected, invalid, edge): pasted-reply parsing and prompt rendering, disclosure derivation and provenance, quota rollover, spine and cover math, the word-list validator, puzzle generation and determinism, the similarity check, CSV importers.
  - Light: one success and one failure per public behaviour; one smoke test per web route.
  - PDF: pypdf checks on a built book for page count, page size and fonts.
  - None: text constants, layout styling, private helpers, library behaviour.
- New test lines should not exceed new source lines. If they do, say why in the report.
- Fixtures-only rules and flaky tests: see CLAUDE.md "Tests and done".

## 4. Finish

1. If a page changed: drive it in a real browser with the `run-app` skill and write down what was seen. If PDF output changed: build a book, check it with pypdf, render one page and look at it.
2. Run `/simplify` on the change. Run `/code-review` before a commit, and `/security-review` if `content/llm.py` (prompts or reply parsing), an importer, `.env` handling, or any external call changed.
3. Run the gate once, after the fixes from steps 1 and 2: `uv run python scripts/check.py`. Run it again only if code changes after that.
4. Documents: per the table in step 1. Add an FR line only if the behaviour is a lasting contract.
5. Give the owner a checklist of five lines or fewer for their own pass: what they should look at that a scripted check cannot judge (wording, layout, cover look, print feel), not a repeat of what the agent already checked.

## Report

**Implemented**, **Verification** (only what ran in this session), **Documentation**, **Outstanding** (including what was not verified).
