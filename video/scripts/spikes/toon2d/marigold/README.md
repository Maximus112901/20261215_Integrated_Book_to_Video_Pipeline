# Marigold logic puzzles in toon2d

A spike (ADR 0029), not part of `kdp_longform` and **not approved for upload**. It builds the whole
video of the owner's brief: a cold open, the lineup, six puzzle rounds, the accusation and the
toolkit recap. The brief, and what was decided since: [BRIEF.md](BRIEF.md).

## Decisions of the owner (2026-12-22)

- Voice: Kokoro, as set in `video/config/audio.toml`.
- Video-only stories with no book, this one included, are an exception to the rule that story text
  and answers come only from a book's video pack: "all mobile videos are an exception just like we
  did for the Snowdrift story". The owner's brief is the source of the words.
- Each round's clues are acted out before its full list.
- Bubble fixed on screen beside the detective, no camera movement in a pause, no caption in silence.
- Go for stages 2 and 3, after the acted round 6 clip.

## Parts

| Part | File |
|---|---|
| Words, acted clues, hint drawings, answer drawings and case board row of a round | `data/round1.json` to `round6.json`, read by `round_file.py` (strict) |
| Suspects of the strip | `data/suspects.json`, `specs/` (**placeholders**, no likeness record) |
| Voice, timing and storyboard of the rounds | `make_clip.py`, which reuses the Snowdrift builder's voice and sound helpers |
| Lineup, accusation and toolkit recap | `finale.py` |
| Cold open (a separate render) and the join | `coldopen.py`, `join.py` |
| The clues acted out in a paddle steamer cut open | `../engine/toon2d/steamer.py` |
| Card, A to D strip, bubble, answer paper, case board, spotlight | `../engine/toon2d/overlays.py` |
| Text that fits its box | `../engine/toon2d/fit.py` |
| Strokes that draw themselves | `../engine/toon2d/strokes.py` |
| Ring timer along any closed path | `draw_ring` in `../engine/toon2d/gridcard.py` |

A drawing item is `line`, `cross`, `tick`, `text` or `badge`, in pixels of a 1140x692 paper.
The backdrop is a code-drawn river gradient. A steamer picture would need a licence entry.

Engine changes that also reach Snowdrift if it is rendered again: a caption ends with its last word
when more than 0.6 s of silence follows, and the `think` pose shows the hand on the chin. A scene can
list `holds` (spans with no camera movement) and `overlay` (the panels).

## Lines the brief does not give (the agent's, not approved)

- The lead-ins "Clue one." to "Clue five."; the send-off reuses round 6's.
- The premise narration of rounds 1 to 5 is the card text, with "Doctor" and numbers spelled out.
- The speech bubbles, tags and hint and answer notes on screen.
- "Six clues, and six ticks.", "So who killed Lord Crane? A, B, C or D? You have ten seconds.", the
  explanation after "It was C. Doctor Frost.", the six technique names read aloud, and "Tell me your
  letter in the comments."

The brief asks for two jokes and gives the words of one (round 4). The other is not in the video.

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
change to drawing code (the tool warns but does not detect it). Scene ids: `lineup`,
`round1-premise`, `round1-reveal` to `round6-reveal`, `accusation`, `toolkit`. The cold open is its
own file.

`join.py` writes `marigold.mp4`, `marigold.en.srt` and `chapters.txt`. It uploads nothing.
