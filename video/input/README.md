# input/

Source files for renders. Everything here is git-ignored except this README, `LICENCES.toml` and `fonts.toml` files.

- `books/<slug>/`: the pack files, copied from the book by `import-book`. The assets that a pack names stay in `../../assets/` and are read there ([ADR 0008](../../docs/decisions/0008-one-shared-assets-folder.md)). Do not edit by hand.
- Fonts and audio moved to `../../assets/fonts/` and `../../assets/audio/`.
- `narration/<slug>/<episode>.json`: narration scripts (untrusted, validated before use).
