# ADR 0015: A case file video may show the book's printed grids

- **Status:** Accepted for the build (2026-12-07). The owner approved the change in chat, for all 10 puzzles of mystery 1 of the Ghost Dog book.
- **Size:** Decision. It changes a domain rule: the book cap on printed grids.

## Context

A case file spec used only the factory's video grids (12 to 17 cells). Their letters differ from the printed book. The owner wants the video puzzles to match the book.

## Decision

1. A case file spec may name a printed grid, such as `p1-print`, in `rounds[].grid_id`. The parser still checks that every spotlight word has a placement in that grid.
2. The book cap counts the printed grids that all specs of one book use, across modes. A grid that two videos use counts once. Video grids do not count. `generate` refuses a spec that takes the book over the cap. The cap is `[grids] max_printed_per_book` in `config/video.toml` (starting value 20).
3. Quiz specs keep video grids only. This change adds no work to Quiz Challenge.

## Consequences

- A video with 10 printed grids uses half the cap of a book with 60 puzzles.
- A printed grid is 15 cells. On a phone its letters are about 9 px and fail the 10 px minimum in `config/video.toml`. The owner accepts this for now. The camera zoom (ADR 0008) is the planned fix and is not built.
- The count reads the specs in `input/episodes/<slug>/`. A spec that someone deletes stops counting. The cap does not know what a viewer saw.
- Checked for the Ghost Dog pack on 2026-12-07: every video grid places the same words as its puzzle's printed grid (294 grids). Only the letter layout differs.
