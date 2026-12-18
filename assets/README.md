# assets/

The one home of every asset that the book and the video share ([ADR 0008](../docs/decisions/0008-one-shared-assets-folder.md)). The book writes it. The video reads it in place and never writes it.

| Folder | Holds |
|---|---|
| `fonts/` | Fonts of both pipelines, with `fonts.toml` and the licence texts |
| `characters/<id>/` | Series character masters |
| `rigs/<id>/`, `rigs/kit/`, `rigs/kit-1893/` | Rigs, the suspect kit and the dog rigs |
| `interior_art/<pack id>/` | Story pack art |
| `styles/<name>/` | Style references for the outside image model |
| `thumbnail_references/` | Style references that the owner uploads to Gemini. No licence record, because nothing ships from it |
| `thumbnail_scenes/` | Gemini scene backgrounds for thumbnails, with a provenance table. Nothing ships yet |
| `audio/<kind>/` | Beds, foley, breaths, cold open, room. The files are git-ignored. The `LICENCES.toml` files are kept |
| `books/<slug>/` | One book: `design.toml`, cover art, `interior/`, `companion/`, `video/`, `reference/` |

Every folder with art has a `LICENCES.toml`. The build and the render refuse a file with no entry. An agent never signs a likeness record.

## Review

Run `uv run python scripts/assets_index.py` from the repository root. It writes `assets/_index.html`, which is git-ignored. Open it in a browser. Each file shows a picture, its licence record and who signed its likeness record.

## Not here

`book/designs/<slug>/case_notes/` and `cold_open/` (the owner's text), `book/puzzlebook/assets/blocklists/`, `video/input/models/`, and the art that the video makes for one case in `video/cases/<slug>/art/`.

## Paths in packs

A video pack names a file by its path from the repository root, for example `assets/rigs/ghost-dog/body.svg`. The pack parser reads the older paths `puzzlebook/assets/...`, `designs/...` and `out/...` as the new ones, so packs written before the move still work.
