# ADR 0007: A lean workflow with batch review and stage status

- **Status:** Accepted and built (2026-12-15). The owner approved the plan.
- **Size:** Decision (it touched security controls).

## Context

The owner found three things slow. There were many guardrails, many process steps and one approval question for each item. The owner wants a continuous flow from a few creative inputs and comments, with stages that can be checked and edited later.

## Decision

1. **Removed:** the web-search gate before saving a brief, the lint hook after each edit, the ask on edits to guardrail files, `pyproject.toml`, `uv.lock` and `book/config.toml`, and the rule that a domain-rule or guardrail change is a Decision.
2. **Kept:** the deny list, the protected paths, the ask before `git push` and before a dependency change, the commit secret guard, the `type-list` guard, the backup gate, and the owner-only rule for likeness records, licences and video approvals.
3. **A Decision is now:** a new dependency, service, data store or model, an outside call or personal data leaving the PC, or a stored-format migration. A domain-rule change is a Slice with a three-line note.
4. **Batch review:** `factory approve propose-batch` makes one proposal for each file and one review sheet. One question `[approve:<batch-id>]` writes a receipt for each member whose file still matches. A changed file voids only its own item. Exceptions: the owner answers Needs change and names the items, and the agent proposes them again in a new batch.
5. **Stage status:** `factory status --book <slug>` reports design, video-art, build, pack, import, render and release as done, stale or missing. It judges only by file times, because the factory never opens the book database. A copy of files, such as the move into this repository, makes stages look stale.
6. **Flow skills:** `book-flow` and `video-flow` run the stages in order and stop only for creative picks, the batch review and an upload.

## Consequences

- Fewer stops for the owner. The same owner-only records exist.
- The web-search gate is gone, so a brief that Claude Code writes without a search is allowed. It is still logged as `llm`.
- The status misses stages that leave no file (content saved in the database, the episode spec).

## References

[ADR 0003](0003-approval-by-question-and-answer.md), [ADR 0004](0004-guards-at-the-root-only.md).
