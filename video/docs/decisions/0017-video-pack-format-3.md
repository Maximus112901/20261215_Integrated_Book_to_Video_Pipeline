# ADR 0017: Read video pack format 3, one pack per video case

- **Status:** Accepted (2026-12-07). The owner approved the plan: read formats 2 and 3, take the factory marks, accept the weaker spoiler check, and use the pack's Amazon link when `upload.toml` has none.
- **Size:** Decision (see `CLAUDE.md`). It changes a stored format that a second project writes, and the wording of three domain rules.

## Context

The factory writes `format_version` 3 since 2026-12-07 (its ADR 0038). This project reads format 2 only ([ADR 0002](0002-video-pack-contract.md)), so it refuses every new pack. A book with cases now gets one pack for each case that the owner marked `video`. A case pack holds nothing of another case. It adds the Amazon link, the book's puzzle and mystery counts, the owner's case notes and a 1920x1080 case picture. A book with no cases keeps one `video_pack.json`. The two imported books are format 2, and the factory has written no format 3 pack for them yet.

If we decide nothing, the next factory export cannot enter this project.

## Decision

1. **We read format 2 and format 3.** An imported format 2 book keeps working. No file is migrated. Any other `format_version` is an error.
2. **`import-book` takes the factory's `video_pack/` folder** for a case book. It checks every `case-<nnn>.json` in it, then stores all of them or none.
3. **The loader merges the case packs of one book into one `Book`.** The `book` block, the export hashes of `interior.pdf` and `book.json`, and the characters must be equal in all of them. A difference is an error, because the files then describe different exports.
4. **Mysteries are found by their number**, not by their place in a list. A merged book can hold cases 1, 2 and 5.
5. **For format 3, the packs say which cases are filmed** and how many are book-only. `video_mysteries` in `config/book-themes.json` must be empty or equal to them. `max_video_cases` stays a limit.
6. **The Amazon link comes from the pack** when `[amazon_links]` is empty. The loader accepts only `https://www.amazon.com/dp/` plus 10 capital letters or digits.
7. **Counts on screen come from `puzzle_count` and `mystery_count`.**
8. **The case notes and the case picture are checked and stored.** No video uses them yet.

## Domain rule changes (to apply to `CLAUDE.md` on approval)

| Rule | Change |
|---|---|
| No invented book facts | "`video_pack.json`" becomes "the book's video packs" |
| Untrusted input | "A different `format_version` is always an error" becomes "A `format_version` that this project does not read is always an error" |
| Book cap | For a format 3 book, the packs name the filmed cases. The book-only rule holds because their data is not imported |

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: read 2 and 3, merge case packs | Imported books keep working. Break games can still use words of other filmed cases | Two parser paths to test |
| Read 3 only | One path | Both imported books stop until the factory has an ASIN, notes, marks and a new export |
| One imported book for each case | No merge | Specs, logs, the grid cap and rotation all count by book slug |
| Ask the factory to keep format 2 | No work here | The factory built format 3 for the needs list that this project sent |

## What the sources do not establish

- **No source says to support two versions of a format.** [64] favours rejecting faulty input and active maintenance. It does not discuss version numbers or parallel versions. Reading 2 and 3 is our own choice.
- [65] has no general rule for URLs. We apply its allowlist rule and its rule to validate partner data at a trust boundary.
- [64] and [65] concern network protocols and applications, not files that one person moves between two local projects. They are analogues.
- [66] supports UTF-8 and unique object names, which the loader already enforces.
- **Nothing has read a real format 3 pack.** The factory's fixtures are the only samples.

## Consequences

- Easier: the factory is the one place where the owner marks cases and records the ASIN.
- **A check gets weaker.** Today `release` fails when the script says a culprit, weapon or room of a book-only case. A format 3 book does not hold those names, so the check cannot run. The owner still reads each script before approval.
- Data of book-only cases that an older format 2 import brought in is removed by the next format 3 import.
- A later Slice can use the case notes for the theme step, in place of the guesses in `missing-inputs.md`.
- The factory's fixtures are copied into `tests/fixtures/video_pack/`. The format 2 fixtures stay.
- Revisit when no imported book is format 2: then remove that path.

## References

[64], [65], [66] in `docs/REFERENCES.md`. See also ADR 0002, 0009, 0010, 0016 and the factory's ADR 0038.
