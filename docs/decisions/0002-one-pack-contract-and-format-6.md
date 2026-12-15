# ADR 0002: One contract package for the video pack, and pack format 6

- **Status:** Accepted (2026-12-15). The owner approved the plan.
- **Size:** Decision (see `AGENTS.md`).

## Context

The writer and the reader of the video pack each hold their own rules (`video_pack_checks.py` and `pack_parser.py`). Test fixtures are copied by hand. The format reached version 5. Four export problems remain:

1. One bad case stops the packs for every case.
2. A refresh takes two commands in two projects.
3. A new field needs a change on both sides.
4. No pack exists before the book has an ASIN.

The reader also refuses a book when a marked case has no pack. It compares the export hashes of all case packs. A frozen pack of a finished video can therefore block a later import.

## Decision

- `contract/` holds the pack parser, its data classes and the fixtures. It uses the standard library only.
- The writer runs that parser on each finished pack before it writes. An unknown key fails the write. Checks that need the writer's own files stay in the writer.
- Format 6 adds two things. `amazon_url` may be null. A book lists its held cases, which are cases marked for video that have no new pack.
- The reader reads formats 2 to 6. The writer writes 6 only.
- A bad case is held and reported. Good cases are written. Faults that affect the whole book still stop everything.
- A finished video's pack stays frozen. The reader does not require its export hashes to match newer packs.
- `release` still refuses a video with no book link.
- A withdrawn art approval still removes the pack of that case.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: shared parser | One definition. The writer tests what the reader accepts | Moves code that the video project owns today |
| Keep two rule sets and copy fixtures | No move | The problem stays |
| Generate both sides from a schema file | One definition | A new dependency, and the cross-field rules stay hand-written |

## What the sources do not establish

- [6] is about network protocols, not a file that two local programs share. It supports refusing faulty input, and active maintenance when both ends can be updated.
- [7] is a convention for public APIs. Our version is one integer. A null link can break an old reader, so it takes a new version.
- No paper or standard covers held cases or frozen packs. They are our own rules.

## Consequences

- A pack field is defined once.
- The writer can refuse saved content that it accepted before. Run both rule sets on all real books before you remove a rule.
- A held case can go unnoticed, so `status` must repeat it.
- A video built before publishing can need rework if the book changes.

## References

[6], [7] in [REFERENCES.md](../REFERENCES.md).
