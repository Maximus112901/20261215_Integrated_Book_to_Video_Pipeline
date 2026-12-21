# toon2d landscape spike (2026-12-19)

A spike, not wired into the render. It tests whether the owner's `toon2d-shorts` engine (a CPU-only
cartoon scene renderer on skia-python) can draw 16:9 scenes for the cloud / iPhone path. See
[ADR 0029](../../../docs/decisions/0029-toon2d-landscape-engine-spike.md).

- `engine/`: the engine as the owner supplied it (zip `toon2d-shorts` 1.1.1, MIT), with the
  edits in `landscape.patch`: frame 1920x1080 and a separate world centre `WX, WY` (`scene.py`),
  caption defaults (`text.py`), frame windows and the camera centre (`director.py`) and the size
  check (`qa.py`). The sets are unchanged.
  `LICENSE`, `THIRD_PARTY_NOTICES.md` and the font's OFL are kept. Excluded from Ruff (`pyproject.toml`).
- `scene60/`: a 59 s test scene. `script.txt` is spike text, not book content. `voice.py` makes
  `voice.wav` with the repo's Kokoro model. `storyboard.json` is the engine's own format.

## Run it (from `video/`, in a Linux container; Windows needs only the pip step)

```bash
T=scripts/spikes/toon2d
apt-get install -y libegl1 libgl1 libfontconfig1     # skia-python needs libEGL at import
python3 -m venv /tmp/t2d && /tmp/t2d/bin/pip install -r $T/engine/requirements.txt
mkdir -p /tmp/p && cp $T/scene60/script.txt $T/scene60/storyboard.json /tmp/p/
uv run python $T/scene60/voice.py /tmp/p/script.txt /tmp/p/voice.wav
cd $T/engine
/tmp/t2d/bin/python t2d.py words /tmp/p --offline    # built-in aligner, no download
/tmp/t2d/bin/python t2d.py plan /tmp/p
/tmp/t2d/bin/python t2d.py render /tmp/p --workers 4 --budget 200   # repeat until DONE
/tmp/t2d/bin/python t2d.py join /tmp/p && /tmp/t2d/bin/python t2d.py check /tmp/p
```

`voice.py` reads `input/models/kokoro/` relative to `video/`.
Set `TOON2D_FFMPEG` to use the container's ffmpeg instead of the one inside `imageio-ffmpeg`.

## Result

58.8 s, 1920x1080, 30 fps, -14 LUFS, `check` passed. Render 77 s with 4 workers (0.03 s per frame);
the Kokoro voice took 12 s. The dark right-edge band was a camera-centre mismatch, not painted width: the sets are composed
around the portrait centre (540, 960), so `WX, WY` keeps that as the world reference. With it,
`shop_counter`, `street`, `field`, `kitchen`, `prehistoric` and `desert_rails` filled 16:9 in a
stills sheet. `town_top` shows thin side bands at a full-height wide frame and was not fixed.
No licence gate, safe-zone check or pack input is connected.

## Tidewater test (`tidewater/`)

`story.json` is the owner's claude.ai story (a standalone test, not a book pack). `make_project.py`
makes the Kokoro voice, exact word timings and a 9-scene storyboard from it (10 s vote pause).
A first render (120.8 s, 9 scenes) failed the engine's `check` on cut-off faces and a true peak of
0.3 dBTP. The frame windows and the peak scaling were changed after that, and **the re-render has
not run**, so those fixes are unverified. The characters are toon2d's own archetypes, not the
Auburn Curls rig.

## Rig actors (`engine/toon2d/rigactor.py`)

The Tidewater cast draws the project's own art instead of toon2d's cartoon people: the purple
`assets/rigs/auburn-curls` detective and the modern `assets/rigs/kit` suspects (head and body from
one kit group, Delia recoloured blue from `kit.toml`). It reads `poses.toml` and `expressions.toml`,
adds a breath, blinks and a talking mouth, and refuses any file whose `LICENCES.toml` entry lacks
`commercial_use` and `video_use`, or any rig with no owner likeness record. A stills check showed
the rigs drawn in 4 of the sets. The full Tidewater render with them has not run, so there is no
`check` result yet. The sets are still toon2d's generic ones.

## Plates (`engine/toon2d/plate.py`, `tidewater/apply_plates.py`)

A set named `plate` draws one picture instead of a painted set, at the picture's own resolution
(`Layer.sc`), with the same camera, parallax and actors. `apply_plates.py` swaps the pictures named
in `tidewater/gemini_prompts.md` into a storyboard and points number frames at the cast. Stand-in
pictures loaded and drew in stills.

## Landscape camera pass and the first full render (2026-12-19)

`inside_set` clamped the camera to a 1920x1080 world, but the sets and actors live in the 1080x1920
portrait world, so figures were framed waist-up and low. It now takes a scene's own `bounds` (a
plate's world rectangle, written by `apply_plates.py`) or the portrait bounds. The frame windows are
sized for the 440-unit rigs, `H_MIN` is 640 and `CAP_Y` is 0.88, so captions sit over the legs.
With the owner's five Gemini pictures (1344x756 each) the full Tidewater video rendered: 120.8 s,
1920x1080, 61 segments in about 2.5 min on 4 cores, `check` passed (no cut faces, -14.0 LUFS, true
peak -1.6 dBTP; only the Shorts-length warning). Some close shots still cut the legs, and the
pictures are upscaled about 2x in close frames. No licence record exists for the pictures yet.

## Calmer camera and the word-search card (2026-12-19)

The Shorts timing (a move every 0.9 s, 3.5 %/s push-in) felt jumpy in a 2-minute video. `BEAT` is
3.4 s, `MOVE` 1.33 s and `DRIFT` 0.6 %/s, which cut the framing beats from 111 to 32. A slow push-in
during the 10 s vote pause had cut two faces, and it no longer does.
`tidewater/puzzle.py` makes a seeded 12x12 word search from the story's 10 words and checks that every
placement spells its word. `engine/toon2d/gridcard.py` draws it in the three clue scenes with the clue
above it, and each answer lights exactly the cells of its stored placement. A scene's `shift` moves the
camera so the detective stands left of the card. The grid is generated for this standalone story. A real
book video takes its grids only from the book's video pack. The second render passed `check`
(0 cut faces, -14.0 LUFS, true peak -1.5 dBTP).


## figgen cast (`engine/toon2d/figgen_cast.py`, `cast_sheet.py`)

Characters made by `scripts/figgen` (ADR 0013, Phase 6) drawn in toon2d's own ink style, with no rig
file and no image model. `cast-hooks.patch` records the edit to `character.py`: four registries for
hair (back and front), costume parts and torso overlays, a `hands` colour for gloves and a moustache
colour. `figgen_cast.py` fills them (curly, long curly, long, bun and short hair, coat, crew neck
and dress parts, a shoulder bag) and registers one archetype per `scripts/figgen/specs/*.toml`, named
`fg-<spec id>`, so it can be a storyboard `type`. `scripts/figgen/toon.py` maps a spec to the
archetype dict. `cast_sheet.py` draws a stills sheet beside two stock archetypes (see its header).
Checked in this container (CPU, skia): the walk, run, sit and arms-crossed poses, and a short kitchen
scene (`cast_scene/`, the engine's `silent`, `plan` and `stills` commands) with the detective and a
suspect, lit, captioned and acted; the contact sheet was read by eye. `cast_atlas.py` draws a
sprite atlas of one cast member (10 poses and an 8 frame walk, transparent, one ground point) in the
figgen-atlas format that `scripts/figgen/atlas.py` reads; its 18 frames were checked against the
pixels (none touches its border, the feet are within 1 px of the ground point, except `sit`, which the
engine draws with no chair). Not done: a full render of the scene to video, a render with audio,
atlas hands as anchors (toon2d does not report them) and any licence record. toon2d's body is
fixed, so a spec's proportions do not apply (`width` is the only body setting a spec reaches).

Specs drafted from a story (`scripts/figgen_from_script.py`, ADR 0013 Phase 7) are written to
`build/figgen/specs/`. Set `FIGGEN_SPEC_DIRS` (os.pathsep-separated) so `figgen_cast.py` registers
them as `fg-<id>` too.
