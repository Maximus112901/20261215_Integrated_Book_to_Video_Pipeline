# ADR 0003: The owner approves licence records by question and answer

- **Status:** Accepted (2026-12-15). The owner approved the plan. Tested and built in Run D (2026-12-15).
- **Size:** Decision (see `AGENTS.md`).

## Context

The two projects stop an agent from writing owner approvals. The owner must edit TOML files by hand for licences, likeness records and video approvals. The owner wants Claude to run the first checks and prepare each record. The owner then approves in a question and answer. This changes domain rules and a security control.

## Decision

1. Claude opens the licence and the source page, runs the existing gates and the fixed visual check.
2. Claude writes a **proposal**: file, SHA-256, fields and check results. A proposal approves nothing.
3. Claude asks one question for each item, with a link to the file. The choices are approve, reject and needs change.
4. A hook records the answer as a receipt for that file and SHA-256.
5. `factory approve apply` writes the real record only when a matching receipt exists. The record names the owner as approver and says that Claude ran the first checks.

It covers licence entries (`commercial_use`, `video_use`), likeness records, video and background approvals, `art-approvals.toml`, and the re-approval of an episode spec.

Guards:

- The hook refuses a question call that already holds answers.
- The command guard denies an agent write to a receipt, and a direct edit of an owner record.
- A changed file voids its receipt.

The rule that lets Claude sign a case scene likeness after a fixed check (book ADR 0030) stays.

**Test result (2026-12-15, Claude Code).** A `PostToolUse` hook on `AskUserQuestion` receives the answers in `tool_input.answers` and `tool_response.answers`, keyed by question text. The test input showed `duration_ms: 2`, so the hook cannot tell who chose. The `PreToolUse` guard (denies a call that holds `answers`) and the fixed question prefix `[approve:<id>]` carry the control. A live round trip wrote a receipt, and a changed file voided it.

**Built.** `factory approve propose|answer|apply|list` in `src/factory/`. Hooks `record_receipt.py` and `guard_questions.py`. Kinds built: `art-approval` (`video/config/art-approvals.toml`) and `video-approval` (a design's `video/LICENCES.toml`). Not built yet: licence flags and spec re-approval. They still follow the old hand-edited route. Likeness records are built (amendment 2). Receipts and proposals are in the git-ignored `approvals/`. An agent shell could still write a receipt with a script, because the guard matches text and is not a sandbox. Staging `video/config/art-approvals.toml` is blocked for an agent by the path guard, so the owner stages it.

**Test before build (done).** The hooks page lists an `answers` input that Claude does not set, but it does not show what a hook receives after an answer [4]. Confirm this in a real session. If it does not work, the owner runs `factory approve` in a terminal. That command refuses a non-interactive shell.

**Amendment 1 (2026-12-15, [ADR 0007](0007-lean-workflow.md)).** `factory approve propose-batch` groups many proposals under one batch id, and one question `[approve:<batch-id>]` writes a receipt for each member. Each member keeps its own SHA-256. A changed file voids only its own item.

**Amendment 2 (2026-12-16): likeness records.** Kind `likeness`. The proposal names the picture and carries `compared_with`, the text of Claude's check. The receipt is bound to the picture's SHA-256. `apply` inserts `[asset.likeness]` into the picture's entry in the `LICENCES.toml` of its folder, or `[sheet.likeness]` for the kit sheet, with `checked_by = "owner"`. The book's `Likeness` model forbids extra keys, so "Prepared by Claude Code, approved by the owner by question and answer" goes at the end of `compared_with`. `propose` runs the writer's check first, so the owner is not asked about a record that cannot be written. The writer refuses an entry that already has a record and re-parses the file to prove that nothing else changed. The hook `guard_owner_records.py` denies an Edit, Write or MultiEdit that adds an owner line to a `LICENCES.toml`. Claude cannot run a reverse image search. The check text says so. The owner decided on 2026-12-15: Claude checks and the owner approves, for every kind of owner-signed likeness record. Case scenes stay with `claude` signing (book ADR 0030).

**Amendment 3 (2026-12-21): book concepts.** Kind `concept`. The owner works only in cloud sessions, and `research concept --status approved` refuses a shell with no terminal, so a concept could not be approved. The proposal names `book/research/concepts/<id>.json`. `apply` sets its `status` from `proposed` to `approved` only when a receipt matches the file's SHA-256, and writes the same text the book writes. It refuses any other status or path. The terminal command and its refusal stay. A concept starts a book, so the owner reads the concept file before answering. The concept text is Claude's draft and counts as AI-written.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: question, hook receipt, apply | The owner answers in the chat. The model does not write the receipt | Depends on hook behaviour that is not yet tested |
| Claude writes the record after a chat reply | Simple | Nothing shows that the owner answered |
| Owner command in a terminal only | Harder for an agent to drive | More work for the owner. Kept as the fallback |

## What the sources do not establish

- [5] recommends human approval for high-impact actions, and authorization outside the model. It does not describe licence records.
- The guard matches text. It is not a sandbox, and an agent with a shell could get around it.
- Only two sources fit this decision. No paper was found for this control.
- A recorded answer does not prove that the owner looked at the picture.

## Consequences

- The owner edits fewer files by hand.
- Other agent tools have no receipt hook. They use the terminal command.
- The domain rules of both projects about owner records must change in the root `AGENTS.md` when this is built.
- The owner stays responsible to KDP for each approved asset.

## References

[4], [5] in [REFERENCES.md](../REFERENCES.md).
