# Plan: read video pack format 3 (Decision)

Status: approved 2026-12-07. Decision record: [ADR 0017](../decisions/0017-video-pack-format-3.md).

## What the owner will be able to do

Import the factory's new case packs with `import-book`, and render a case video from them as today.

## Build order (each step ends at `.\check.ps1 -Quick`)

1. **Fixtures.** Copy the factory's two format 3 fixtures beside the format 2 ones and pin their hashes.
2. **Parser.** Parse format 3: new `book` fields, `export`, `case`. A case pack holds exactly one mystery, at any number.
3. **Merge.** Join the case packs of one book. Reject packs that differ in `book`, export hashes or characters.
4. **Import.** `import-book <factory>\out\<slug>\video_pack`. All files or none. `check-pack` takes the same folder.
5. **Lookups.** Find mysteries and case pictures by number. Take screen counts from the pack.
6. **Rules.** Filmed cases, book-only count and Amazon link from the packs.
7. **Documents.** `CLAUDE.md` rules, ADR 0002 note, ARCHITECTURE §3, ROADMAP.

## Not doing

- Using the case notes or the case picture in a video. A later Slice.
- Any change to the factory project.
- Re-importing a real book. That waits for the owner's ASIN, notes, marks and export.
- Removing the format 2 path.

## Acceptance criteria

| # | Criterion | Check | Judge |
|---|---|---|---|
| 1 | Both format 3 fixtures parse. Their copies match the factory's bytes | Contract tests | Agent |
| 2 | Format 2 packs and fixtures behave as before. No existing test changes its expectation | `.\check.ps1` | Agent |
| 3 | `format_version` 1 or 4 is rejected | Tests | Agent |
| 4 | A bad case pack is rejected: two mysteries, a `case.number` or solution that differs from the story, a bad `amazon_url`, an unsafe path | A test for each | Agent |
| 5 | Case packs with different `book` blocks or export hashes are rejected | Tests | Agent |
| 6 | A failed import leaves `input/books/<slug>/` unchanged | Test | Agent |
| 7 | Cases 1, 2 and 5 import together, and each video gets its own mystery and picture | Test with non-adjacent cases | Agent |
| 8 | The filmed cases, the teaser count, the screen counts and the Amazon link come from the packs | Tests | Agent |
| 9 | A `video_mysteries` entry that differs from the packs is refused | Test | Agent |
| 10 | `check-pack` and `import-book` run on a case folder built from the fixture, in a temporary directory | Command run | Agent |
| 11 | The imported Ghost Dog book still plans `case-004` with the same rounds and length | `plan` or `still` before and after | Agent |
| 12 | A real factory format 3 export imports and renders | Needs the owner's export | **Owner** |

## Defaults

- Case packs are stored as `input/books/<slug>/video_pack/case-<nnn>.json`.
- A format 3 book with no cases is one `video_pack.json`, as today.
- A format 3 import over a format 2 book needs `--force`, as any re-import does.
- Unknown keys in a pack stay warnings (ADR 0002).

## Risks

- The factory fixtures are invented stories. A real pack may differ. Criterion 12 stays open until then.
- A mystery lookup left by position would show the wrong case. Criterion 7 tests it.
