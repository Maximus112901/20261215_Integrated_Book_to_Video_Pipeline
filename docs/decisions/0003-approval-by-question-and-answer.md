# ADR 0003: The owner approves licence records by question and answer

- **Status:** Accepted (2026-12-15). The owner approved the plan. The answer format is not yet tested.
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

**Test before build.** The hooks page lists an `answers` input that Claude does not set, but it does not show what a hook receives after an answer [4]. Confirm this in a real session. If it does not work, the owner runs `factory approve` in a terminal. That command refuses a non-interactive shell.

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
