# ADR 0008: One shared `assets/` folder for book and video

- **Status:** Accepted (2026-12-15). Built except the shared themes (phase 2), which wait for a later Slice.
- **Size:** Decision (the paths that a video pack shows change, and `import-book` stops copying assets).

## Context

Assets lived in seven places. The book kept rigs, characters, fonts and story art inside the Python package (`book/puzzlebook/assets/`). Each book kept cover art, scenes, companion and video backgrounds in `book/designs/<slug>/`, mixed with owner text. The video copied all of these into `video/input/books/<slug>/`, so one rig existed two or three times. Fonts existed in two folders with two `fonts.toml` files. Colours and fonts lived in two theme systems. The owner reviews assets often, and both pipelines use mostly the same assets, design and themes.

## Decision

1. **One root folder `assets/` holds every shared asset.** The book writes it and the video reads it in place. The video never writes it.
2. **Layout.**

   | Folder | Holds |
   |---|---|
   | `assets/fonts/` | Fonts of both pipelines, one `fonts.toml` |
   | `assets/characters/<id>/` | Series character masters |
   | `assets/rigs/<id>/`, `assets/rigs/kit/` | Rigs, suspect kit, dog rigs |
   | `assets/interior_art/<pack id>/` | Story pack art |
   | `assets/styles/<name>/` | Style references for the outside image model |
   | `assets/audio/<kind>/` | Beds, foley, breaths, cold open, room |
   | `assets/themes/<family>.toml` | Palette and fonts that book and video share |
   | `assets/books/<slug>/` | `design.toml`, cover art, `interior/`, `companion/`, `video/`, `reference/`, `LICENCES.toml` |

3. **What stays.** `book/designs/<slug>/case_notes/` and `cold_open/` (owner text). `book/puzzlebook/assets/blocklists/` (book-only data). `video/input/models/` (tools, git-ignored). `video/cases/<slug>/art/` (generated for one case). `video/config/art-approvals.toml` and `approvals/`.
4. **Pack paths.** A path in a video pack is relative to the repository root (the factory root, as the contract already says). A moved asset shows as `assets/...`. The book's own root (database, `config.toml`, `out/`) does not change.
5. **Old approvals stay valid.** `video/config/art-approvals.toml` keys an approval by path and hash, and an agent cannot edit it. The loader treats `assets/books/<slug>/x` and the old `designs/<slug>/x` as the same file, and still checks the hash. The files move byte for byte, so licence records and likeness signatures stay valid.
6. **Old pack paths still work.** The pack parser (`contract/pack_contract/pack_fields.py`) reads `puzzlebook/assets/`, `designs/` and `out/` as `assets/`, `assets/books/` and `book/out/`. Held cases keep their old packs.
7. **No asset copies.** `import-book` still checks every path, hash and licence file. It stores only the pack files and the cold open sheets. The earlier "keep the copy imported before" fallback for a changed file of a held case no longer finds a copy, so it gives a warning.
8. **Old packs are regenerated.** After a move, `factory sync --book <slug>` writes the new paths. `video/input/books/<slug>/` keeps only the pack files.

### Path map

| Old | New |
|---|---|
| `book/puzzlebook/assets/fonts/`, `video/input/fonts/` | `assets/fonts/` |
| `book/puzzlebook/assets/characters/` | `assets/characters/` |
| `book/puzzlebook/assets/rigs/` | `assets/rigs/` |
| `book/puzzlebook/assets/interior_art/` | `assets/interior_art/` |
| `book/tools/image_art/styles/` | `assets/styles/` |
| `video/input/audio/` | `assets/audio/` |
| `book/designs/<slug>/` (art, `design.toml`, `LICENCES.toml`) | `assets/books/<slug>/` |
| `video/config/themes/`, `video/config/palettes.json`, theme part of `design.toml` | `assets/themes/` (phase 2) |

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: root `assets/`, video reads in place | One copy. Easy to browse and review. Both pipelines see the same bytes. | Touches book, video, factory and docs. Pack paths change. |
| Root `assets/`, `import-book` keeps copying | Smaller change in the video. | The duplicates stay, and the copies can drift. |
| No move, add an index only | No risk. | Does not fix the scatter or the duplicates. |

## Consequences

- One place to review art, rigs, fonts, audio and themes. A generated `assets/_index.html` contact sheet lists them with licence and signature state.
- The book needs two roots: its own folder, and `assets/`.
- Old ADRs keep their old paths. This ADR holds the map.
- A moved file must keep its bytes. A byte change voids a receipt or a likeness record.
- Revisit if a second owner or machine needs a different asset folder.
