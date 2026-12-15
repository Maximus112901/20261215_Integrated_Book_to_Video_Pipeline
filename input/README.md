# input/

Source files for renders. Everything here is git-ignored except this README, `LICENCES.toml` and `fonts.toml` files.

- `books/<slug>/`: copied from the KDP project by `import-book` (`python -m kdp_longform import-book <path to video_pack.json>`). Do not edit by hand.
- `audio/beds/`, `audio/foley/`, `audio/music/`: each folder needs a `LICENCES.toml` entry per file. The render refuses a file with no entry.
- `fonts/`: with `fonts.toml`.
- `narration/<slug>/<episode>.json`: narration scripts (untrusted, validated before use).
