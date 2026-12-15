# Word Search Faceless YouTube Channel: Backlog

Not ordered and not committed. A step moves to [ROADMAP.md](../../docs/ROADMAP.md) when it is planned.

## Ideas

- Clue-by-clue reveal for crossword-style books, if the KDP project adds that puzzle type.
- A thumbnail generator from the same skins.
- Quiz mini-games that are not word puzzles: spot the difference, memory positions, small mazes ([ADR 0005](decisions/0005-quiz-challenge-mode.md) leaves them out).
- Emoji clues, after a colour emoji font passes the licence gate.

## Silhouette cold open, later parts (owner brief, 2026-12-09)

Left out of [ADR 0022](decisions/0022-silhouette-cold-open.md) by the owner on 2026-12-10.

- **Fake-outs** in about 1 video in 3: wrong silhouette, misleading shadow, costume shape, wrong clock, staged scene, two figures. Each needs a later clue that explains it, with its time in `fair-play.md`. No type repeats within 5 videos. WARN when the fake-out rate of the last 6 videos is above 1 in 2.
- **Silhouette thumbnail test:** the outline with a magnifier ring as one of the 3 thumbnail specs, tested against the puzzle-plus-detective style. Never the default.
- **Day-7 review:** compare `retention_30s` with `case-003` (no cold open). After 5 cold open videos, write in `next-brief.md` whether to keep it.
- **Other details:** height against a door, build, the hand used, the walk. They need pack data that the factory does not export yet.

## Custom narrator voice (idea, owner, 2026-12-06)

Scheduled (owner, 2026-12-06): the clone of the owner's and a friend's voices comes before the first final video. See [ROADMAP](../../docs/HISTORY.md#video-runs-10-to-14) runs 10 and 11. Human delivery items (gap jitter, breaths, room tone, own lines) are run 11 slice (c). The steps below are the research notes.

**Put off to a later phase (owner, 2026-12-07):** the blends, the recorded breaths and the spoken breaths all sounded off, so videos use plain `af_heart`. Breaths and room tone are switched off in `config/audio.toml` (restore `breath_files` and `room_file` to try again). The code stays: `shaped_breath`, `breath_source = "voice"`, punctuation pauses and the `af_heart_human*.wav` audition files. Likely next try: one shared EQ and room reverb for voice, breath and room tone, or a cloned voice with breaths from the same speaker.

Goal: a narrator voice that no other channel has. The owner wants a female voice, ideally based on the owner's own voice. Kokoro stays the default until the owner approves a custom voice. Source: an owner-supplied research note on custom Kokoro voices. Its claims are not verified, and no output was listened to.

Test result (2026-12-06): a numpy blend of four stock male voices rendered through kokoro-onnx 0.6.1 on Python 3.13 without error. `create()` accepts a voice array. `voices-v1.0.bin` has 13 male voices and the female `af_*` and `bf_*` voices.

Steps, in order. Each step needs the owner's ear before the next.

1. **Blend stock voices (Slice, no new dependency).**
   - Add a blend recipe to `config/audio.toml`, such as weights per voice.
   - Build the blended voice from the pinned `voices-v1.0.bin`. Do not download anything.
   - Add the recipe to the speech cache key.
   - Write an audition script that renders one line per blend. Include female blends and one male detective blend.
   - Open question: the note says dims 0 to 127 set timbre and dims 128 to 255 set prosody. Test this by ear before relying on it.
2. **Post-process with ffmpeg (Slice).**
   - Use high-pass, EQ, compressor and a small echo or reverb. All are ffmpeg filters, so there is no new dependency.
   - Check first whether our ffmpeg build has `rubberband` for pitch shift.
   - Keep pitch shifts within 2 semitones. The note says larger shifts sound robotic.
   - Optional "police radio" variant for clue reveals.
3. **Delivery controls (Slice, small).**
   - Per-line speed, and exact pauses added as silence.
   - Pronunciation of suspect names through `is_phonemes=True`.
   - The `[word](+2)` stress marks belong to the `misaki` front end. Test whether kokoro-onnx supports them before using them.
4. **Clone the owner's voice (Decision).**
   - Candidates from the note: inno-kokoro (seconds on CPU, 3 to 30 s clip) and KVoiceWalk (hours on a GPU).
   - Open: new packages, their licences (the inno-kokoro speaker encoder is CC BY-SA 3.0), and whether English-only is acceptable.
   - Open: how to get a female result from a male recording. Pitching a cloned voice up is not the same as a female voice. Try blending the cloned pack with female stock voices.
   - The recordings stay on this PC. Cloud services stay out of scope.

Not usable as written: the note's `detective_voice.py`. It needs the PyTorch `kokoro` package (rejected in [ADR 0003](decisions/0003-local-tts-kokoro.md)), Python 3.10 to 3.12, a network download and `pedalboard`.

Also open: the owner answers YouTube's AI-use question for a synthetic voice.

## Release pipeline, later (owner prompts, 2026-12-07)

Leftovers from the owner's "titles and thumbnails" and "pipeline end" prompts. [Run 14](../../docs/HISTORY.md#video-runs-10-to-14) takes only the minimum for the first upload. None of these is designed. Each needs its own Slice. The release folder is under `output/` (domain rule), not the top-level `release/` and `metadata/` paths of the prompts.

**Checks that need a second video:**
- Voice lock: `config/voice-lock.json` with voice or blend, speed and post-processing, and a hash in the release log. Any difference is a FAIL. It depends on the voice choice at stop B.
- Variety check against the last 10 released videos: case blank, setting, suspects, victim, motive, mini-game order, music track and word list. FAIL if more than 30% of the word list repeats, or the same setting and motive repeat. A "what's new" summary of 3 real differences, or FAIL.
- Packaging variety check against the last 5 to 6 rows of `packaging-log.csv`: layout, background colour, pose, overlay wording. Option B never repeats the previous video's hook type. After 10 filled `test_winner` rows, summarize which hook types and poses win.
- End screen plan that picks the best earlier video of a different setting from the release log.

**Checks that run 14 leaves to the owner's eye or to tests that exist:**
- TV legibility as code: no text under about 4% of frame height, a contrast check, nothing in the bottom-right timestamp area or the last 20 s end-screen zone.
- Silence gaps and music ducking in the QA report, beyond the loudness report.
- Story check of culprit, clues and finale against the case script, as code.
- Master at 3840x2160 for a 4K source. AAC 320 kbps at 48 kHz as a checked setting.

**Proof of human work and channel upkeep:**
- A `proof/` folder: case script drafts, puzzle sources, a timeline screenshot and a short log of what the owner changed by hand. It is evidence if YouTube reviews the channel as repetitive.
- Every 4th video: a reminder to record a short behind-the-scenes clip and to check that the channel trailer and About page say who makes the videos.

**Thumbnails:**
- Built: the polished composer (2026-12-07) with expressions made from the rig. Still open: a face check at 168 x 94 as code, and the CTR report by opener, hue, difficulty word and elite tag after 10 filled `test_winner` rows. The log has `difficulty_word` and `elite_tag`. It has no CTR column yet.
- New detective art (owner, from the character factory or an illustrator): clean vector or a transparent PNG of 2000 px or more, in 6 poses (gasp, suspicious side-eye, smug grin, hand on chin, pointing, magnifying glass at the eye). Keep the face, hair, glasses and coat. The composer then needs a way to load such a file instead of the rig.
- The ghost dog as its own transparent PNG, for books where it appears.

**After upload:**
- Day 3 to 4 diagnosis from the CTR and average view duration the owner pastes in. It writes `next-brief.md`: a packaging problem, a weak cold open (big drop in the first 40 s) or a pacing problem in one round type. The next edit reads it first.
- Day 7 review: fill `views_7d`, `avg_view_duration` and `tv_watch_share` from pasted numbers or a YouTube Studio CSV. Judge against the median of the last 10 videos. Report which blanks, settings and runtimes hold viewers longest on TV. Suggest the next 3 case blanks.
- The fixed format sentence "Can you solve the case of the ___?" as an episode spec field, and a check that each title and description is written fresh.
- Code that enforces the after-upload rules (a 48 h lock on title and thumbnail changes with a log) is not planned. The rules stay in the `upload.md` checklist.

## Later phases

- The five other quiz round types, mini-rounds and the `marathon` profile, dropped by [ADR 0009](decisions/0009-case-file-mode.md).
- A video for a book's finale puzzle.

- 9:16 Shorts for the Ambient and Storytime modes. Quiz Shorts are planned as Q6 ([PLAN.md §11](PLAN.md)).

## Not planned

- Uploading to YouTube: the owner uploads and answers the AI-use question.
- Cloud TTS: the owner chose a local model (no cost, no key, no data leaving the PC).
- Parsing `interior.pdf` for grids: fragile; ADR 0002 uses an export instead.
- Scraping YouTube or YouTube Studio: niche research is done by hand.

## Planning notes

- Phase 0 worksheet results set the episode length, puzzles per episode, narration density and grid size.
