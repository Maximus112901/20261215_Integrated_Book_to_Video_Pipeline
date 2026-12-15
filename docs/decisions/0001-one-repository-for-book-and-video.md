# ADR 0001: One repository with a book member and a video member

- **Status:** Accepted (2026-12-15). The owner approved the plan.
- **Size:** Decision (see `AGENTS.md`).

## Context

Two local projects form one production chain. The book project (`puzzlebook`) writes a video pack. The video project (`kdp_longform`) imports it. Each has about 25,000 lines of source and its own tests. Every change to the pack needs work in two repositories.

## Decision

We move both projects into this repository.

```
book/         the puzzlebook tree, unchanged inside
video/        the kdp_longform tree, unchanged inside
contract/     the video pack definition (ADR 0002)
src/factory/  the orchestrator, in the layers of ARCHITECTURE §2
```

- A uv workspace joins the members. It has one lockfile and one Python floor, so the floor becomes 3.13 [1].
- `git subtree add --squash` imports each project as one squashed commit [2]. The owner chose this on 2026-12-15, in place of an import with full history. The history stays in the old repositories.
- Each tree keeps its relative paths, so licence paths and pack paths stay valid.
- The old repositories stay unchanged as the backup.
- Git does not track databases, exports, renders and models. We copy them and compare SHA-256.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: move both in | One change for one feature | A careful move of untracked data and guards |
| Two repositories and an orchestrator | Less to move | A pack change still touches two repositories |
| Rewrite in one package | One clean set of layers | No books or videos for a long time |

## What the sources do not establish

- [3] describes a company-scale repository with its own version control system. It is a loose analogy, and only its abstract was read. It does not prove that this move will help.
- [1] says workspaces do not fit members with conflicting requirements. The two dependency lists look compatible, but the first `uv lock` must confirm it.

## Consequences

- Nested guard settings under `book/` and `video/` may not load from the root. Move each guard to the root and test that it still denies.
- Virtual environments and `node_modules` hold absolute paths. Rebuild them.
- A commit made in an old repository after the move needs `git subtree pull --squash`.
- `git log` and `git blame` here start at the move. Keep the old repositories to read the earlier history.
- The member code does not follow one layer rule. `book/` keeps its own module rule.

## References

[1], [2], [3] in [REFERENCES.md](../REFERENCES.md).
