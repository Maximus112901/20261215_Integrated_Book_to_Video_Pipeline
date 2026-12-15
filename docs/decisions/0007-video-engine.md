# ADR 0007: Two engines by segment: Pillow for puzzles, HyperFrames for characters

- **Status:** Accepted by the owner (2026-12-02). Proposed on 2026-11-29 as "keep Pillow and ffmpeg only". The owner changed it after adding rigged characters.
- **Size:** Decision (see `CLAUDE.md`).

## Context

[ADR 0001](0001-rendering-stack.md) draws frames with Pillow and encodes with ffmpeg. The quiz mode ([ADR 0005](0005-quiz-challenge-mode.md)) needs countdown bars, highlight sweeps, act bumpers, camera drift and swappable styles. The owner is considering HyperFrames, which renders HTML in headless Chrome, as the main engine. No pipeline code exists, so the cost of a change is lowest now.

## Decision

We use two engines and split the video by **whole segment**. The engines never share a frame.

- **Pillow** draws the puzzle segments: grid, word bank, timer, highlights and camera. This keeps ADR 0001 and ADR 0004 for those segments.
- **HyperFrames** draws the character and story segments. Characters are rigged from separate parts (for example SVG), not pre-drawn frames. A TTS narrator speaks, so there is no lip-sync in the first phases.
- **ffmpeg** joins the clips and mixes sound, as in ADR 0001.

**Why:** the owner wants animated, rigged characters whose art is not pre-drawn frames. HTML, SVG and GSAP suit that work better than a rig written in Pillow. Pillow stays for the puzzle parts, where the trial showed faster single-process renders, identical frames and a passing camera test with no workaround.

**Owner choices on 2026-12-02:** accept the hybrid, and skip a character spike before accepting. No character was built or measured in either engine. The effort and look of the rigged characters are therefore an assumption.

**Reading to confirm:** story segments are whole segments, not characters drawn over a puzzle frame. A character over a puzzle would need transparent clips or a shared frame. Neither was tested.

### Rules before the first HyperFrames code

The trial found these risks. Each needs a rule or a check at the Slice that adds HyperFrames:

1. Pin the versions of HyperFrames, GSAP and Chrome.
2. Set the network opt-outs in every call, use local assets only, and run the offline render once. The offline render never ran.
3. Use the `will-change: transform` camera layer, and add a motion check. The default setting failed the 0.1 px limit.
4. Check that both engines output the same size, frame rate, codec settings and colours. The trial outputs decoded the background colour differently.
5. Investigate the one non-repeatable 1-worker render, or record the render as not byte-identical.
6. Add a licence entry for fonts, sound and GSAP. The GSAP gap on rendered video stays open until the owner asks Webflow.
7. Send timeline and camera data from Python as data where possible, to limit duplicate math.

**What would change this choice:** the first character segment costs too much in HyperFrames, or the render fails rules 2 to 5. Then reopen this ADR.

## Trial (2026-11-29)

One synthetic 30 s scene, 1920x1080 at 30 fps: a 15x15 grid, word list, points, countdown bar, three highlight sweeps, a bumper, camera drift and four plays of a generated sound. HyperFrames 0.9.106, GSAP 3.14.2, Chrome headless shell 158.0.8127.88, Pillow 13.0.0, ffmpeg 7.1. PC: Ryzen 9 4900HS (8 cores), 23.4 GB RAM, Windows 11. Scripts: `scripts/spikes/hyperframes/`.

"HF default" moves the camera with a CSS transform. "HF layer" adds `will-change: transform`. The Pillow version uses ADR 0004 method C, one process.

| Measure | Limit | HF default | HF layer | Pillow |
|---|---|---|---|---|
| Output format | 900 frames with audio | pass | pass | pass |
| Wall time, 1 worker, s | 90 or less | 85.7–106.9 (5 runs, 2 over) | 86.4 (1 run) | 48.9, 53.6 |
| Wall time, 4 workers, s | 90 or less | 39.8, 41.0 | 39.7, 41.8 | not built |
| 20 min of video, estimate | 60 min or less | 51 min (1), 20 min (4), typical runs | same range | 33–36 min |
| Identical frames, same setup | all 900 | 4 workers pass, 1 worker **fail** (one run of five differed) | pass | pass |
| Highlight cells wrong, 14 frames | 0 | 0 | 0 | 0 |
| Dot motion error, px | 0.1 or less | 0.103 **fail** | 0.054 | 0.059 |
| Letter motion error, px | no limit set | 0.742 | 0.126 | 0.129 |
| Peak working set, MB | 8,000 or less | 1,400–1,850 (1), 3,100–3,200 (4) | 1,400 (1), 3,100 (4) | 1,040 |
| Peak disk growth while rendering | 20 GB or less | 24–35 MB | 45–50 MB | 10 MB |
| Output file size, MB | no limit | 7.9 | 18.1 | 10.7 |
| Text sharpness, motion by eye | owner judges | open | open | open |

Notes on the measurements:

- **20 min estimates** scale the 30 s times in a straight line. No long render was made.
- **Highlight limit changed after the first run.** A cell first counted as covered at 90% yellow pixels. Both engines then showed 32 to 54 "missed" cells, all between 73% and 90%. Blur around black letters causes this. The limit is now 50%. Expected cells measured 73% or more, and other cells 0%. Mid-sweep cells at the moving tip were not scored.
- **Motion limit adjusted after the first run.** The numbers remove a fixed offset per target. The Pillow script draws its dot 0.4 px off centre, which is not motion. Without that step, all three exceed 0.1 px (0.129, 0.112, 0.426). Motion was measured on the encoded video, so these numbers are not comparable with ADR 0004.
- **HF default text moves in steps** of up to 1 px, mostly vertically. An SVG `viewBox` camera gave the same result (0.762 px).
- **HF layer** looks slightly softer than HF default in 4x crops, and close to Pillow. HF default text is the sharpest.
- **Frame differences:** one 1-worker run differed from the others in 243 frames, and 4 workers differed from 1 in 268 frames. Largest pixel difference in the sampled frames: 61 of 255. All differences were in frames 482 to 749, inside one 250-frame encoder group. One pair of PNG-sequence renders (1 and 4 workers) matched in all 900 frames. The cause is not established.
- **Audio:** both engines measured −20.7 LUFS integrated and −10.1 dBFS peak.

### Network

| Check | Result |
|---|---|
| HyperFrames renders, `check` and `snapshot` with opt-outs set | No connection beyond this PC (socket polling and a Node connection log) |
| Pillow renders | No sockets |
| Render with the network disconnected | **Not run yet** (`scripts/spikes/hyperframes/offline.ps1`) |

- Polling can miss very short connections. The Node log does not cover Chrome.
- The sampler first counted an unrelated app, because Windows reused a process ID. The fixed sampler checks process start times. One run was repeated.

### Testing without a full render

- `lint` took 1.2 s. `check` took 55 to 58 s for the 30 s scene. It found 18 text overlaps (the bumper over the grid, which is intended) and low contrast at the same moment.
- `snapshot` wrote 8 stills in 17 s.
- Camera and timeline math lives in Python for Pillow. The HyperFrames page repeats it in JavaScript, so Python tests would not cover what Chrome draws. A real design would have to send keyframes as data, or test in the browser.

## Findings from the sources

1. **Windows:** the command line renders on Windows [25]. Windows 11 is not named. Multi-worker capture on Windows uses screenshots, and writes raw frames to disk unless `HF_CAPTURE_PARALLEL_STREAM=true` [24].
2. **Network:** a render can send telemetry, check npm for updates, download Chrome, fetch Google Fonts and download remote scripts [22], [24], [28]. Telemetry and update checks have opt-outs [24]. One switch for all network use is not stated.
3. **Chrome:** each release pins one build, and `HYPERFRAMES_BROWSER_PATH` overrides it [22].
4. **Repeatability:** the same composition is said to give the same video [23]. Pixels can vary with Chrome, fonts, codecs, GPU and host [26]. Operating system, browser version, graphics card, fonts and antialiasing all affect rendered pixels across devices [30].
5. **Audio:** volume, fades, automation, groups and effects exist, and export holds true peak under −1 dBTP [27]. An integrated loudness target for a render is not stated.
6. **Licences:** HyperFrames is Apache-2.0 [22], and its FAQ allows commercial use [25]. The GSAP licence is Webflow's own, not open source [29]. Its page says commercial use is covered. Rendered or monetized video is not named: "Permitted Uses" lists websites, web applications and digital interfaces. The `sharp` binaries that the install adds are marked Apache-2.0 and LGPL-3.0-or-later in the npm registry.
7. **Cache and parallel:** 1 to 24 workers [24]. Segment reuse is for resuming a render. Its key includes a hash of the whole composition [22], so an edit recaptures everything. Our segment cache would need one composition per segment.

Observed in the trial, in addition:

- HyperFrames chose software rendering over the GPU by timing both on this PC (1,183 ms against 85 ms per frame, p95). A choice made by timing can differ between machines or runs.
- A separate `HYPERFRAMES_CONFIG_DIR` starts as a copy of `~\.hyperframes`, including its anonymous ID [22].

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Keep ADR 0001 only (Pillow + ffmpeg) | Python only, no sockets seen, repeatable in the trial, passes motion with no workaround, geometry tests cover the drawing code | We write the character rig, layout and easing ourselves |
| HyperFrames as the only engine | HTML and CSS layout, GSAP motion, sharpest static text, `check` and preview tools, fastest with 4 workers | Node, Chrome and about 400 MB of installs for the whole video. Needs the layer and streaming settings. Duplicate math, network opt-outs, a GSAP licence gap and frequent releases (0.9.100 to 0.9.106 in 3 days) |
| **Chosen:** Pillow for puzzle segments, HyperFrames for character and story segments | Each engine does what it does best. Puzzle code stays simple and repeatable. | Two engines, both toolchains, and joined clips whose colours must match (the two outputs decoded the background differently) |

## Hybrid design

Nothing here is built or tested. The split is by **whole segment**: one engine draws each clip, and ffmpeg joins the clips.

- Story text, character lines and the characters' poses change per episode. Pre-made clips would not fit, so the app calls HyperFrames during each render for story segments. This is the "live hybrid", with both toolchains, network opt-outs, pinned versions and tests for both.
- Every clip must match in size, frame rate, codec settings and colour handling. The trial outputs decoded the background colour differently, so this needs a fix and a check.
- Each clip still needs motion, text inside the safe zone and a licence record for characters, fonts, sound and GSAP.
- The segment list (ADR 0005, PLAN §2) must accept a video clip from either engine. That change comes at the Slice.
- Story text comes only from the book's `video_pack.json`. A character line is a new text only in a validated and approved script.

## Reference videos (pending)

The owner will show reference videos later. Nobody has opened them yet, so no source here says which engine fits their style. Sort their effects by effort in each engine. If the puzzle segments need effects that are costly in Pillow, reopen this choice.

## What the sources and the trial do not establish

- The offline render has not run.
- No render longer than 30 s. Long-render memory, disk, speed and stability are unknown.
- Parallel Pillow segments were built on 2026-12-02 (see ROADMAP, Measured). A 219.9 s episode took 319.0 s at 1 slot and 91.6 s at 12 slots (one run each, rounds cut into 15 s parts). That is a Pillow figure for a 6,597-frame episode, not a like-for-like match with the 30 s HyperFrames trial.
- The cost of building several style packs in either engine was not measured.
- **No character was built.** Rig effort, look, motion quality and render time for rigged characters are unknown. No source was read on 2D rig formats. The owner chose to skip the spike.
- Transparent overlay of a clip on a puzzle frame was not tested.
- The scene has no paper texture, book art, SVG illustration, emoji or portrait layout.
- Windows default multi-worker rendering (frames on disk) was not measured. The CLI reference states about 25 GB per minute at 1080p30 [24].
- `will-change` changes motion in this Chrome build only. No document read here promises it.
- Colour handling was not compared. File sizes differ, and picture quality at equal size was not tested.
- The licences of the Chrome headless shell and of the ffmpeg build were not read.
- The paper [30] concerns differences across devices in browsers, not repeated renders on one machine. It is a survey, read as a preprint.
- Nobody has judged motion or text by eye.

## Consequences

- **Update 2026-12-06:** the first character segment was built and passed its spike. See [ADR 0011](0011-character-scenes.md). Rule 6 (GSAP) does not apply to scenes, which use the `hf-seek` event.

- **ADR 0001:** still holds for puzzle segments and for joining and mixing. It no longer covers character and story segments. Add a note to it at the Slice.
- **ADR 0004:** applies to Pillow puzzle segments only. It no longer waits on this trial. The owner can accept it after viewing the clips.
- **PLAN.md §2 and §11:** the segment list must accept a clip from either engine. The renderer calls HyperFrames once per story segment. Update these at the Slice, not now.
- **`CLAUDE.md` Stack line:** add Node, Chrome and HyperFrames when the first HyperFrames code lands, not before.
- **Milestones:** Q1 to Q3 (puzzle only) are unchanged and need no HyperFrames. A story-segment Slice comes after the puzzle video works.
- **Domain rule "No network calls by the app":** the HyperFrames call must run with all opt-outs and local assets. Prove it with the offline render before the story Slice is done.
- **Speed:** one Pillow process took 49 to 54 s for 30 s of video, 1.6 to 1.8 times the video length. Parallel segments stay necessary for the M2 target.
- Remove the trial installs by deleting `work\spike_hyperframes\` once the story Slice no longer needs them.

Revisit if the reference videos need effects that are costly in Pillow, if the first character segment fails the rules above, or if M2 misses its render target with parallel segments.

## References

[22]–[30] in `docs/REFERENCES.md`.
