# Marigold logic puzzles in toon2d (stage 1: round 6 test clip)

A spike (ADR 0029), not part of `kdp_longform` and not approved for upload. Stage 1 is one test clip:
round 6 with its 20 s thinking pause. Rounds 1 to 5, the case board, the accusation, the toolkit
recap and the cold open are **not built**. They wait until the owner has watched the clip.

The full brief, with rounds 1 to 5 and what was decided since: [BRIEF.md](BRIEF.md).

## Decisions of the owner (2026-12-22)

- Voice: Kokoro, as set in `video/config/audio.toml`.
- Video-only stories with no book, this one included, are an exception to the rule that story text
  and answers come only from a book's video pack: "all mobile videos are an exception just like we
  did for the Snowdrift story". The owner's brief is the source of the words.
- Bubble fixed on screen beside the detective, no camera movement in a pause, no caption in silence.
- Open: the title.

## Parts

| Part | File |
|---|---|
| Words, hint drawings and answer drawings of a round | `data/round6.json`, read by `round_file.py` (strict) |
| Suspects of the strip | `data/suspects.json`, `specs/` (**placeholders**, no likeness record) |
| Voice, timing and storyboard | `make_clip.py`, which reuses the Snowdrift builder's voice and sound helpers |
| The clues acted out in a paddle steamer cut open (`acted` in the round file) | `../engine/toon2d/steamer.py` |
| Card, A to D strip, bubble, answer paper | `../engine/toon2d/overlays.py` |
| Strokes that draw themselves | `../engine/toon2d/strokes.py` |
| Ring timer along any closed path | `draw_ring` in `../engine/toon2d/gridcard.py` |

A drawing item is `line`, `cross`, `tick`, `text` or `badge`, in pixels of a 1140x692 paper.
The backdrop is a code-drawn river gradient. The steamer picture needs a licence entry.

Engine changes that also reach Snowdrift if it is rendered again: a caption ends with its last word
when more than 0.6 s of silence follows, and the `think` pose shows the hand on the chin. A scene can
now list `holds` (spans with no camera movement) and `overlay` (the panels).

## Render (from `video/`)

A fresh Linux container first needs the venv (`work/t2d-venv`, see the setup lines in the
[Snowdrift README](../snowdrift/README.md)) and the Kokoro model files in `input/models/kokoro/`.

```bash
T=scripts/spikes/toon2d; PY=$PWD/work/t2d-venv/bin/python
export FIGGEN_SPEC_DIRS=$PWD/$T/marigold/specs TOON2D_FFMPEG=$(which ffmpeg)
uv run python $T/marigold/make_clip.py /tmp/marigold6
cd $T/engine
$PY t2d.py words /tmp/marigold6 --from timings.json --force
$PY t2d.py plan /tmp/marigold6
$PY t2d.py render /tmp/marigold6 --workers 4 --budget 500   # repeat until DONE
$PY t2d.py join /tmp/marigold6 && $PY t2d.py check /tmp/marigold6
```
