# Marigold logic puzzles in toon2d

A spike (ADR 0029), not part of `kdp_longform` and **not approved for upload**. It builds the whole
video of the story in [STORY.md](STORY.md): a cold open, the dinner, the lineup, six puzzle rounds
and the ending. STORY.md (approved 2026-12-22) is the source of the words and replaces the story of
[BRIEF.md](BRIEF.md). The owner's notes that led to it: [NOTES.md](NOTES.md).

## Decisions of the owner (2026-12-22)

- Voice: Kokoro, as set in `video/config/audio.toml`.
- Video-only stories with no book, this one included, are an exception to the rule that story text
  and answers come only from a book's video pack: "all mobile videos are an exception just like we
  did for the Snowdrift story". The owner's brief is the source of the words.
- Each round's clues are acted out before the pause.
- Bubble fixed on screen beside the detective, no camera movement in a pause, no caption in silence.
- The pause shows only the clues. "Pause, and compare with a friend." is spoken.
- No solving step is named. No card after a reveal and no recap.
- The story was replaced, and STORY.md was approved for building.
- Render one clip per scene.

## Parts

| Part | File |
|---|---|
| Words, acted clues, answer drawings and case board of a round | `data/round1.json` to `round6.json`, read by `round_file.py` (strict) |
| Suspects of the strip; Mr. Pike | `data/suspects.json`, `specs/` (**placeholders**, no likeness record) |
| Voice, timing and storyboard of the rounds | `make_clip.py`, which reuses the Snowdrift builder's voice and sound helpers |
| The dinner, the lineup and the ending | `finale.py` |
| Cold open (a separate render) and the join | `coldopen.py`, `join.py` |
| The ship cut open, and the large pictures of the clues | `../engine/toon2d/steamer.py` |
| Strip, bubble, answer paper, case board, spotlight | `../engine/toon2d/overlays.py` |
| Text that fits its box | `../engine/toon2d/fit.py` |
| Strokes that draw themselves, and the soles | `../engine/toon2d/strokes.py` |
| Ring timer along any closed path | `draw_ring` in `../engine/toon2d/gridcard.py` |

A drawing item is `line`, `cross`, `tick`, `text`, `badge` or `sole`, in pixels of a 1140x692 paper.
The backdrop is a code-drawn river gradient. A steamer picture would need a licence entry.

Engine changes that also reach Snowdrift if it is rendered again: a caption ends with its last word
when more than 0.6 s of silence follows, and the `think` pose shows the hand on the chin. A scene can
list `holds` (spans with no camera movement) and `overlay` (the panels).

## Changed from STORY.md while building (the agent's, for the owner to confirm)

- Cough drops: "until the patient dozed off" was added. Without it, one drop every quarter hour
  until midnight would leave 13, not 17. The puzzle also got its question, "When was the last one
  taken?".
- Soles: every sole carries a stamped "R", and Dr. Frost's is mirrored. A mirrored outline proves
  nothing, because a left shoe mirrors a right one. Barnaby's slippers are not called "big", so that
  round 4 cannot clear Barnaby by size.
- Round 2 asks "Where was she at 11:00?" in its last clue.
- The answer pictures, the on-screen notes and Pike's "I've sold her!" are new wording.

## Render (from `video/`)

A fresh Linux container first needs the venv (`work/t2d-venv`, see the setup lines in the
[Snowdrift README](../snowdrift/README.md)) and the Kokoro model files in `input/models/kokoro/`.

```bash
T=scripts/spikes/toon2d; PY=$PWD/work/t2d-venv/bin/python
export FIGGEN_SPEC_DIRS=$PWD/$T/marigold/specs TOON2D_FFMPEG=$(which ffmpeg)
uv run --with skia-python==144.1 python $T/marigold/coldopen.py /tmp/marigold-cold.mp4
uv run python $T/marigold/make_clip.py /tmp/marigold       # add 1..6 for one round as a test clip
cd $T/engine
$PY t2d.py words /tmp/marigold --from timings.json --force
$PY t2d.py plan /tmp/marigold
$PY -m toon2d.scenes /tmp/marigold                         # renders changed scenes, stitches final.mp4
$PY t2d.py check /tmp/marigold
cd ../../../..
uv run python $T/marigold/join.py /tmp/marigold /tmp/marigold-cold.mp4 /tmp/marigold-out
```

Each spoken line is kept in `video/cache/toon2d-voice/` (`../voice_cache.py`): Kokoro does not give the
same audio twice, and a line made again would change every later scene. In a fresh container the cache
is empty, so the first render makes every scene.

Each scene is its own clip in `/tmp/marigold/scenes/`, reused until its words or storyboard change.
`--list` shows what would render; `--only round3-premise` renders one again, which is needed after a
change to drawing code (the tool warns but does not detect it). Scene ids: `opening`,
`lineup`, `round1-premise`, `round1-reveal` to `round6-reveal`, `ending`. The cold open is its
own file.

`join.py` writes `marigold.mp4`, `marigold.en.srt` and `chapters.txt`. It uploads nothing.
