# Snowdrift case in the Tidewater toon2d style (saved setup, 2026-12-22)

A spike (ADR 0029): not part of `kdp_longform`, no licence or safe-zone check beyond the sprite
sheets, not approved.
**Uploaded** by the owner (marked at their request, 2026-12-22); the link and title used are not
recorded here. The owner chose this style on 2026-12-21. A full
test render of 2026-12-22 (10 min 46 s) covers all ten puzzles. The agent read sampled stills and
measured loudness; it did not watch or listen.

## Saved configuration (2026-12-22)

| Setting | Value | Where it is set |
|---|---|---|
| Puzzle timer | 10 s, one clock tick each second | `SEARCH_S` in `staging.py` and `engine/toon2d/packcard.py` (keep them equal); `timer_s` in the spec |
| Music bed | the two calm beds, ducked under speech | `bed_files`, `bed_db`, `duck_db` in `config/audio.toml` |
| Opening cue | Mysterious Strange Things, until puzzle 1 | `stinger_files` in `config/audio.toml` |
| Library effects | chime on a found word, pen click on grid marks, page on layout changes, clock | `foley_files`, `foley_db` in `config/audio.toml`; `FOLEY_BOOST_DB` in `make_project.py` |
| Code-made effects | the rest | `GAIN_DB` in `sounds.py` |
| Object pictures | 24 from `sheet2.jpg`; cane, violin case, tea tray, luggage cart from `sheet1.jpg` | `sprites/sheets.toml`, `sprites/LICENCES.toml` |

## Decisions of the owner

- 2026-12-21: Tidewater style with the figgen cast; 10 s timer.
- 2026-12-21: add a killer POV cold open of 20 to 25 s, the hidden-clue reveal after each puzzle and
  a step-by-step solving scene.
- 2026-12-22: render scene by scene and stitch, so one scene can change alone.
- 2026-12-22: the one-image Gemini sheet is licensed for video (terms pages read that day; the use
  policy changes on 2027-01-05).
- 2026-12-22: the pack's 12x12 video grids (they are "easy" and are not the printed pages); the cold
  open joined to the front; no casebook mention, because this is a standalone case.

Changed by the agent on 2026-12-22, for the owner to confirm: the opening no longer promises games
and hints, which are not built.

Still open for the owner: whether to build the mini-games and hints; whether to drop the spoken clue that the evidence line repeats; the new spec lines and the
cold-open sheet; effect levels; whether the gags distract from the word search.

## The setup

- Cast: detective `fg-auburn-curls-gen` (`scripts/figgen/specs/`), suspects `specs/snowdrift-*.toml`.
- Sets: the code-drawn carriage `engine/toon2d/traincar.py`; grid card `engine/toon2d/packcard.py`.
- Acted scenes (opening, suspect intro, puzzle 1 and its evidence line): `staging.py`, with moving
  things in `engine/toon2d/fx.py`, objects in `trainprops.py`, costume pieces in `railcast.py`.
  All five cars are furnished.
- Object pictures: `cut_sprites.py` cuts the Gemini sheets in `sprites/` (licence entry required,
  else the code drawing is used). Plan of objects per scene: [render_plan.md](render_plan.md).
- Sound: `sounds.py`. The music bed, opening cue, ducking and the chime, tick, page and clock effects
  come from `assets/audio/` and `config/audio.toml`; the other effects are synthesized by code.
- Puzzle timer: 10 s (owner, 2026-12-21).
- Words and grids: the pack's own, unchanged (`data/video-pack.json`, a copy of the factory export).
- Narration: `data/episode-spec.json` (all ten puzzles written, lint clean, **not approved**). The
  builder speaks each round's intro, timed words and evidence line, the hidden clue, the solving
  lines, the closing lines, and the opening and suspect lines it holds itself. Mini-games and hints
  are not built.
- Voice: Kokoro, as set in `video/config/audio.toml`.

## Render (cloud session, from `video/`)

```bash
T=scripts/spikes/toon2d
# The cloud environment's setup script runs these two lines already.
uv sync
[ -x work/t2d-venv/bin/python ] || python3 -m venv work/t2d-venv && work/t2d-venv/bin/pip install skia-python==144.1 numpy==2.5.5 imageio-ffmpeg==0.8.2 Pillow==13.0.0
PY=$PWD/work/t2d-venv/bin/python
# apt-get install -y libegl1 libgl1 libfontconfig1   # only if `import skia` fails
export FIGGEN_SPEC_DIRS=$PWD/$T/snowdrift/specs TOON2D_FFMPEG=$(which ffmpeg)
uv run python $T/snowdrift/make_project.py /tmp/snowdrift 1     # last number: puzzles to build
cd $T/engine
$PY t2d.py words /tmp/snowdrift --from timings.json
$PY t2d.py plan /tmp/snowdrift
$PY -m toon2d.scenes /tmp/snowdrift                         # renders changed scenes, stitches final.mp4
$PY t2d.py check /tmp/snowdrift
```

The Kokoro model files must be in `input/models/kokoro/` (git-ignored; release `model-files-v1.1`).

## The book behind it

Book `snowdrift-two` (`eras.v2`, mystery 1 filmed, mystery 2 book-only). Its database is git-ignored
and lives only in the session that made it. `book-replies/` keeps the accepted replies (drafted by
Claude Code, brief from the owner's research workflow) so it can be made again with the book's CLI.
The case notes and cold open are in `book/designs/snowdrift-two/`. The cold-open sheet and case notes
are drafts the owner has not reviewed.

## Editing one scene

All puzzles are acted (`staging.py` for puzzle 1, `stage_rounds.py` for 2 to 10 and the closing
scenes). The builder also writes `captions.en.srt`.

Render scene by scene, from `engine/`, after `words`:

```bash
$PY -m toon2d.scenes /tmp/snowdrift            # renders only changed scenes, then stitches final.mp4
$PY -m toon2d.scenes /tmp/snowdrift --list     # what would render
$PY -m toon2d.scenes /tmp/snowdrift --only puzzle4,evidence4
```

- A clip is reused while its storyboard, words and grid are unchanged, even if it moves in time.
- A change to drawing code is not detected: use `--only` or `--all`. The tool warns.
- Scenes join with a hard cut. The sound is mixed again each time.
- A whole-video `t2d.py render` of several scenes is refused; `--start`/`--end` still preview a span.
- Cold open (24 s, a separate file, about -26 LUFS against -16 for the main video):
  `work/t2d-venv/bin/python scripts/spikes/toon2d/snowdrift/coldopen.py OUT.mp4`.
- New unapproved text in the spec: `acts.reveal` and `pov_cold_open`.

## Release kit

From `video/`, after `toon2d.scenes` and `coldopen.py`:

```bash
$PY $T/snowdrift/release.py /tmp/snowdrift COLD.mp4 OUT
```

It writes the joined video, its captions, `upload.md` (titles, description, chapters, music credits,
the owner's gates) and a thumbnail draft into `OUT`. It uploads nothing and clears nothing.

## Cloud environment

`20261215-book-to-video`: limited network with package registries, GitHub hosts and
`policies.google.com` (added 2026-12-22 to read the Gemini terms). Its setup script installs the
venv, the libraries and the Kokoro model files.

## Not recorded at the upload

Owner likeness approval for the new cast; a real-names list; the book is not on Amazon, so no "on
Amazon" badge or release kit; two music files named in `config/audio.toml` are not in git (neither is used by this render).
