# ADR 0005: How the shared contract, held cases and sync are built

- **Status:** Accepted (2026-12-15). The owner approved the plan.
- **Size:** Decision (see `AGENTS.md`).

## Context

[ADR 0002](0002-one-pack-contract-and-format-6.md) approved one pack parser, format 6, held cases, frozen packs and packs with no ASIN. It did not fix how the two projects share the code, where the held cases are listed, or what a spec approval records. The code shows three problems that the design must solve:

1. A frozen pack has an older format version, export hash and cover hash than a new pack. The reader requires all packs of a book to agree.
2. A frozen pack cannot be changed. The reader must learn from another file that it is frozen.
3. A spec approval records only the bytes of the spec. A changed grid does not void it.

## Decision

1. `contract/` is a third uv workspace member with the import name `pack_contract` [1]. It uses the standard library only. `book/` and `video/` depend on it. It imports neither.
2. A format 6 case book has one more file, `video_pack/book.json`. It holds `format_version` and `held_cases`. A case in that list is marked for video and got no new pack. A case marked `made` is in the list.
3. The reader takes the shared values, the figures and the cover from the new packs only. It reads an older pack of a held case as it is. It warns when a file of that older pack has changed, and does not stop.
4. The writer keeps the earlier files of a held case. It removes them when the cause is a withdrawn art approval, as ADR 0002 says.
5. `video-pack` exits with status 3 when it writes some packs and holds others.
6. A new spec approval also records a SHA-256 of the words, grids and placements that the spec uses, in a fixed JSON form [11]. A changed value needs a new approval. An approval made before this change has no such value and is not valid. The owner approves that spec again (owner, 2026-12-15).
7. `src/factory/` replaces the template package. `factory sync --book <slug>` runs `puzzlebook video-pack` and then `kdp_longform import-book` as two child processes. It changes a file only when its bytes differ.

8. Format 6 carries no room geometry. The owner wants scenes with several viewpoints, angles and scales in place of templated rooms (2026-12-15). That work needs its own Decision.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: list the held cases in one file for each book | The reader knows which packs are old. Frozen files stay unchanged | One more file in the format |
| A held list inside each case pack | No new file | An old frozen pack holds an old list. The reader cannot tell which list is newest |
| The new file also lists a hash of each new pack [10] | Catches a pack copied in from another run | The shared-value check already catches a different export. More fields to keep |
| `book/` and `video/` import each other | No new member | Each project would pull the other's dependencies |
| The factory imports both projects as libraries | One process | Ties the orchestrator to the inner modules of both |

## What the sources do not establish

- [10] describes signed metadata for software updates. Its snapshot file lists versions to stop a mix of files from different times. Our file is not signed and lists no versions of the new packs. It is a loose analogy.
- [11] is an informational RFC, not a standard. We do not implement all of it. Our values are strings and small integers, so sorted keys give one form.
- No source covers frozen packs or held cases. They are our own rules.

## Consequences

- A new pack field is written once in the writer and read once in the contract.
- A frozen pack can name a file that changed later. A new render of that finished video can then fail.
- The book project now depends on the contract. A faulty parser stops the export.
- A second `factory sync` changes nothing only if Edge draws the same picture bytes. This must be tested.

## References

[1], [10], [11] in [REFERENCES.md](../REFERENCES.md).
