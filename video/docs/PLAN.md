# KDP long-form pipeline: design plan

> **Status:** approved by the owner on 2026-11-29. This is the **target design, not what is built.** What is built is in [ARCHITECTURE.md](ARCHITECTURE.md); progress is in [ROADMAP.md](../../docs/ROADMAP.md). Change this plan only through an ADR in [decisions/](decisions/).

> **Amended 2026-11-29 by [ADR 0005](decisions/0005-quiz-challenge-mode.md) and [ADR 0006](decisions/0006-quiz-episode-spec.md):** a third mode, Quiz Challenge, is built first. See §11. Where §11 differs from an earlier section, §11 applies.

> **Amended 2026-12-03 by [ADR 0009](decisions/0009-case-file-mode.md):** the Case File mode is built next ([plan](plans/case-file-mode.md)). It replaces Cozy Mystery Storytime and the five other quiz round types.

**Size: Decision.** It adds new dependencies (Pillow, PyMuPDF, pydantic, a local TTS model), a cross-repo data contract and a new stored format. Under CLAUDE.md, no application code is written until this plan is approved.

## Context

The owner sells word search and mystery puzzle books on Amazon KDP. The books are made by the sibling project `20261117_Amazon_KDP` ("Puzzle Book Factory"). The owner wants a local Python pipeline that turns each book into 16:9 long-form YouTube videos (1920x1080, 10 to 30 min) in two formats: **Ambient Puzzle Sessions** and **Cozy Mystery Storytime**. The owner also asked for the plan to fit an AI-voiced "relaxing solve with me" niche, and for a place for YouTube Studio niche research.

Owner decisions already made (2026-11-29):

1. Grids and word coordinates come from a **new export in the KDP project** (`video_pack.json`).
2. Narration uses a **local open TTS model**. No cloud TTS, no API key.
3. Ambient sessions get **companion commentary**: theme intro, short facts about the words, and each word named as it is revealed.
4. Niche research is a **Phase 0 worksheet** that the owner fills in by hand. Building starts in parallel, because the values that research tunes live in config.

## 1. Workspace audit

**This repository** holds only the project template: the Clean Architecture skeleton (`src/word_search_faceless_youtube_channel/` with a demo `Note` use case), `tests/test_architecture.py` (enforces the layer import rule), guardrail hooks, `check.ps1`, and TODO docs. **It holds no KDP assets.**

**The assets are in `..\20261117_Amazon_KDP`** (read-only for this project):

| Asset | Where | Format | Notes |
|---|---|---|---|
| Book export | `out/<slug>/book.json` (3 books: `historical_murder_mystery_word_search`, `cozy_cruise_murder_mystery_word_search`, `detective_word_kit`) | JSON, `format_version` 3 | Title, author, theme, grid size, difficulty, 60 word lists with sub-themes, story cases (prologue, beats, clues, finale phrase, epilogue). **No filled grids and no word coordinates.** |
| Puzzle seeds | `out/<slug>/provenance.json` → `algorithm.puzzle_seeds` | JSON | Grids can be rebuilt only by the KDP generator. |
| Grids with coordinates | Only in memory: `puzzlebook/puzzles/wordsearch.py` → `Puzzle.data = {grid, placements[{word,row,col,dr,dc}], words}`; `casefile.py` is similar | Python | This is what the reveal needs. Hence the new export. |
| Cover | `out/<slug>/cover.pdf` (full wrap) | PDF | Crop the front panel for the attribution thumbnail. |
| Interior | `out/<slug>/interior.pdf` | PDF | Not parsed (fragile). Fallback only. |
| Cover art | `designs/<design>/art.svg` + `LICENCES.toml` | SVG | Illustration for Ken Burns motion. |
| Case illustrations | `designs/<slug>/interior/case-1..6.svg` + `LICENCES.toml` | SVG | One per story case. |
| Pack art | `puzzlebook/assets/interior_art/eras.v1/*.svg` + `LICENCES.toml` | SVG | Props (candle, key, blade…) for scene decoration. |
| Fonts | `puzzlebook/assets/fonts/` + `fonts.toml` (OFL, licence recorded) | TTF | Reusable for video typography. The licence records carry over. |

**Toolchain on this PC (checked):** ffmpeg 7.1 with `loudnorm`, `sidechaincompress`, `acrossfade`, `xfade`; H.264 encoders `libx264`, `h264_nvenc`, `h264_amf`, `h264_qsv`; uv with CPython 3.13.9.

### Proposed directory layout

```
config/
  video.toml              # stage size, safe zone, pacing, audio levels, encoder (all tunable values)
  themes/<theme>.toml     # one ThemeSkin per file
input/                    # git-ignored except LICENCES.toml and README
  books/<slug>/           # copied by `import-book`: video_pack.json, cover.pdf, art/*.svg, hashes.json
  audio/beds|foley|music/ + LICENCES.toml
  fonts/ + fonts.toml
  narration/<slug>/<episode>.json   # model-written scripts (untrusted, validated)
cache/                    # git-ignored, safe to delete
  raster/<sha256>.png     # SVG/PDF rasters
  tts/<sha256>.wav        # one clip per narration cue
  segments/<sha256>.mp4   # rendered video segments
work/<slug>/<episode>/    # git-ignored temp files for one render
output/<slug>/<episode>/  # the only place finished files go
  video.mp4  chapters.txt  description.md  upload_notes.md  episode.json
```

`import-book` **copies** from the KDP `out/<slug>/` and design folders into `input/books/<slug>/`. It never writes into the KDP project. Renders are then reproducible from this repo alone.

## 2. Modular architecture

The package is renamed `word_search_faceless_youtube_channel` → **`kdp_longform`**, so `python -m kdp_longform` works. The template `Note` demo is deleted. This is a Tweak, done first, because no code depends on the template yet.

### Layers (the existing `tests/test_architecture.py` enforces them)

| Layer | Holds | Examples |
|---|---|---|
| `domain/` (pure, no I/O) | Value objects and math | `Rect`, `StageSpec`, `SafeZone`, `Grid`, `Placement`, `Keyframe`, `Easing`, `CameraPath`, `Segment`, `Cue`, `Chapter`, `DuckWindow`, `ThemeSkin`, `PacingProfile` |
| `application/` | Use cases, directors, engines, ports | `GenerateEpisode`, `Director` protocol, both directors, `PuzzleFocusEngine`, `MotionEngine`, `ChapterAndHookRegistry`, `VideoRenderer` (orchestrator) |
| `adapters/` | Format conversion, port implementations without heavy I/O | `VideoPackLoader` (the `AssetLoader`), `TomlThemeRegistry`, `NarrationScriptParser`, `FfmpegCommandBuilder`, `ChaptersWriter`, CLI (argparse) |
| `infrastructure/` | Libraries and processes | `PillowCanvasComposer`, `PyMuPdfRasterizer`, `FfmpegProcess` (subprocess), `FfmpegAudioMixer`, `LocalTtsSynth`, `FileSegmentCache` |
| `main.py` | Composition root | Wires concrete classes. The CLI entry is `__main__.py` → `main.main()`. |

**As built (ART-A, ART-B, 2026-12-06):** `PyMuPdfRasterizer` is `infrastructure/pymupdf_rasteriser.py`. It implements the port `ArtRasteriser` in `application/art_raster.py` and caches PNG files in `cache/raster/`. `domain/art_motion.py` holds `Keyframe` and `Track`. `domain/camera.py` holds `clamp_rect`. The art licence gate is `infrastructure/art_licences.py`. Details: [ARCHITECTURE §2](ARCHITECTURE.md#2-components) and [ADR 0010](decisions/0010-book-art-in-videos.md). The other names in the table above stay as designed.

**As built (ART-D, 2026-12-06):** a `character_scene` segment sits beside the Pillow segments. HyperFrames draws it and ffmpeg re-encodes it with the same options, so the concat join still copies. See [ADR 0011](decisions/0011-character-scenes.md) and [ARCHITECTURE §2.5](ARCHITECTURE.md#25-hyperframes-setup-character-scenes).

### Core abstractions

- **`AssetLoader`** (port `BookSource`, adapter `VideoPackLoader`): reads `input/books/<slug>/video_pack.json`. It validates the file strictly with pydantic and returns a domain `BookAssets` (title, theme, puzzles with grid and placements, story cases, art paths, cover path). It rejects an unknown `format_version`, and a placement whose letters do not spell its word in the grid.
- **`PuzzleFocusEngine`**: maps grid cells to stage pixels (`cell_rect(row, col)`, `word_path(placement) -> polyline`, `word_bbox`). It also gives each word an ROI: its bounding box plus padding, at the aspect ratio of the stage. It splits the grid into sectors for guided pans.
- **`ThemeRegistry`** (port; adapter reads `config/themes/*.toml`): `ThemeSkin` = palette, background texture (procedural paper, parchment or noir grain, made with a seed), vignette strength, light tint, fonts (by licensed font id), highlight style (pen, marker, ink), ambient bed set, foley set. It maps book theme → skin, with a CLI override `--theme`.
- **`ChapterAndHookRegistry`**: builds the cold open (10–20 s) and the chapter list from the episode's segments. It enforces YouTube's chapter rules as tests (first chapter at 0:00, at least 3 chapters, each at least 10 s; these rules are checked against YouTube's help page in ADR research). It writes `chapters.txt` as `MM:SS Title` or `H:MM:SS Title`.
- **`MotionEngine`**: keyframes `(t, center_x, center_y, zoom)` with easing (ease-in-out cubic, plus a slow sine drift). It clamps the ROI so the camera never shows beyond the stage source. It limits speed and zoom (for example zoom ≤ 1.35, pan speed ≤ a set number of px/s) for comfortable long viewing. **Invariant: no segment has a constant camera.** Every segment gets at least a drift. `camera_at(t)` is a pure function.
- **`CanvasComposer`** (port; `PillowCanvasComposer`): draws one frame from a `SceneState` (layers, camera transform, overlays at time t). Static layers (background, grid board, art) are drawn once at 2x size and cached. Each frame applies one affine transform (bicubic) and draws the overlays. This keeps sub-pixel pans smooth, which ffmpeg `zoompan` and `crop` do not.
- **`AudioMixer`** (port; `FfmpegAudioMixer`): takes an `AudioSchedule` (buses, clips with start times, duck windows) and writes one mixed, loudness-normalized track. See §4.
- **`VideoRenderer`**: for each segment, it computes the cache key. On a cache miss, it pipes raw RGB frames from the composer into `ffmpeg` (libx264 by default, NVENC as an option). It runs segments in parallel processes. Then it joins segments with the concat demuxer, without re-encoding, and muxes the mixed audio.

### Directors (Strategy pattern)

```python
class Director(Protocol):
    mode: str  # "ambient_puzzles" | "cozy_storytime"

    def plan(
        self,
        book: BookAssets,
        skin: ThemeSkin,
        pacing: PacingProfile,
        script: NarrationScript | None,
    ) -> EpisodePlan: ...
```

`EpisodePlan` is pure data: ordered `Segment`s (scene layers, camera path, timed overlays), `AudioSchedule`, `Chapter`s, and the narration cues the script must fill. A director **only plans**. It never draws or encodes. That is why it can be tested in milliseconds.

- **`AmbientPuzzleDirector`**: cold open → title card → N puzzle blocks (N from `--puzzles` or from target length) → outro. Each block: establishing view → solve window with timer → word-by-word reveal → full-grid recap → transition.
- **`CozyStorytimeDirector`**: cold open → prologue → for each case: chapter title, narrated beats over the case illustration (Ken Burns), clue interlude (grid view, "pause now and find…", countdown, reveal) → finale phrase reveal → epilogue → outro. The KDP `story.cases` (beats, clues, phrase) supply the content.
- **Later, not planned now:** a `ShortsDirector` reuses everything with a `StageSpec(1080, 1920)` and its own layout. Stage size is a parameter everywhere, never a constant.

## 3. 16:9 visual, safe zone, attribution and pacing

All numbers below are starting values in `config/video.toml`. Tests check the rules, not the numbers.

### Split-stage layout (1920x1080)

```
 0                                                                  1920
 ┌──────────────────────────────────────────────────────────────────┐ 0
 │  margin 72                                    [keep clear: cards] │
 │ ┌────────────────────────────┐   ┌────────────────────────────┐   │
 │ │                            │   │ Puzzle 4 of 12 · Sub-theme  │   │ header
 │ │   STAGE (square, ~888px)   │   │────────────────────────────│   │
 │ │   grid or illustration     │   │  WORD BANK (2-3 columns,    │   │
 │ │   x 96..984, y 72..960     │   │  found words struck through)│   │
 │ │                            │   │────────────────────────────│   │
 │ │                            │   │  ◔ 00:42  ▮▮▮▮▯▯ 9/15 found │   │ timer + progress
 │ │                            │   │ [cover] From: <Book Title>  │   │ attribution badge
 │ └────────────────────────────┘   └──────── on Amazon ─────────┘   │
 │                                                [keep clear: BR]   │ 960
 │  bottom band 120px: player controls, no content                   │
 └──────────────────────────────────────────────────────────────────┘ 1080
```

- **Stage:** a square of about 888 px. A 15x15 grid gives about 59 px cells, which stays readable on a TV and on a laptop. Phone readability is a Phase 0 research question.
- **Right panel:** x about 1056–1800. It holds the header, the word bank (or the clue card in storytime), the timer and progress, and the attribution badge.
- **Safe zone (config, tested):** a 72 px outer margin; the bottom 120 px band kept clear (player controls and progress bar); a bottom-right keep-clear box of about 360x220 (watermark and end-screen area); a top-right keep-clear box of about 300x110 (cards "i" icon). **Test:** every layout box, including the badge and all text, lies inside the safe zone at every pacing profile.
- **Attribution badge:** the front-cover thumbnail (cropped from `cover.pdf`, about 120 px tall) and the text `From: {Book Title} on Amazon`. It sits at the lower part of the right panel, above the bottom band and left of the bottom-right box. It uses 60–80% opacity and the skin's typography. The text comes only from `video_pack.json`. Nothing is invented.
- **Storytime layout:** the illustration fills the stage, or goes full-bleed with a soft vignette in narration segments. Captions are in the lower third, but above the 120 px band. The chapter title appears as a 3 s fade.

### Camera motion (tuned for long viewing)

- Establishing: slow push-in from zoom 1.00 to 1.06 over the shot.
- The camera may stay still ([ADR 0008](decisions/0008-no-dead-frames.md)). Motion comes from the timer, the reveals, the animated characters and the transitions. This section lists camera options, and none is required.
- Solve window: the camera holds the settled framing. An optional slow sine drift (`drift_amplitude_px` in config, 0 = off, period over 20 s) is available. Guided sector pans are an option at most every 15 s, with ease-in-out over ≥ 2 s.
- Reveal (as built, 2026-12-02): the camera holds the settled framing. The owner found the per-word pan and zoom distracting. The reveal pace is about 2.5–3 s per word. The earlier design eased the camera to each word's ROI (zoom ≤ 1.35). It is not built.
- Ken Burns: one keyframe pair per beat, with alternating directions. The direction sequence comes from the episode seed, so renders are deterministic.

### Pacing (Ambient, defaults)

| Part | Default | Notes |
|---|---|---|
| Cold open | 12–18 s | The hardest puzzle zoomed in, the challenge line ("15 hidden castle words, can you beat the timer?") and narration |
| Title card | 5 s | Theme, episode number |
| Per puzzle | about 2 min: establish 6 s, solve window 60 s, reveal 15 × 2.7 s, recap 5 s, transition 1.5 s | 10 puzzles ≈ 20 min, 14 ≈ 28 min |
| Outro | 15–20 s | Book attribution and next-episode line. It leaves room for end-screen elements. |

Chapters: "Intro", then "Puzzle 1: The Castle Gatehouse"… and "Answers recap" if a separate recap is on.

## 4. Audio, narration/TTS and foley

### Buses

1. **Ambient bed:** rain, hearth or study music from `input/audio/beds/`. It loops with `acrossfade` at the loop seam (2–4 s). It changes bed at chapter boundaries.
2. **Foley:** a pencil or highlighter stroke at each word reveal, a soft chime at a puzzle's completion, a page turn at a transition, a clock tick in the last 5 s of a timer (optional).
3. **Narration:** one WAV per cue from local TTS.

### Narration flow (follows the KDP project's ADR 0013 pattern)

1. `kdp_longform script-request --book <slug> --mode …` writes a request file. It lists the puzzles, words, sub-themes and the cue slots the director needs, and holds no personal data.
2. Claude Code (or the owner) writes `input/narration/<slug>/<episode>.json`.
3. `generate` parses it as **strict JSON** and validates it: every cue slot filled, length limits per cue, no unknown keys. It rejects the file rather than repairing it.
4. Each cue is synthesized to its own WAV (cached by `sha256(text, voice, engine, version)`). Its measured duration feeds back into the timeline. Segments stretch to fit their narration, so timing never depends on word-level timestamps.

The **owner reads the script before render**. Word facts written by a model can be wrong. This is a recorded risk, and the CLI shows the script with a `--approve` step.

### Ducking and loudness

- **Ducking:** the timeline gives `DuckWindow(start, end)` for each narration cue. A pure function turns the windows into a piecewise-linear `volume` expression (−10 dB under speech, 400 ms attack, 800 ms release) for the bed bus. This is deterministic, so it can be tested as a string. `sidechaincompress` is the fallback if the expression grows too long for very long episodes.
- **Mix:** `amix` of the buses, then a two-pass `loudnorm` to a target set in config. The starting value is −14 LUFS integrated with a −1.5 dBTP true peak. The exact YouTube playback reference is checked in ADR research before the value is fixed.
- **Licences:** each audio file needs a `LICENCES.toml` entry (source, licence, commercial use, access date), like the KDP project's licence gate. The render refuses an unlisted file. Music with Content ID registration is a recorded risk.

## 5. YPP monetization and anti-repetition (changed by the policy check)

YouTube's channel monetization policies page (read 2026-11-29) lists as not monetizable: *"image slideshows, templated storylines, or scrolling text with minimal or no narrative, commentary, or educational value"*, and AI content from *"generic or unoriginal templates"* that looks mass-produced. The reused-content rule applies to the whole channel. So theme skins alone are not a defence. The plan adds these safeguards:

- **Original narration per episode** (owner decision 3): a theme intro, word facts and solving tips, written for that episode.
- **A variation check (tested):** the episode plan records its skin, bed, camera seed, puzzle set and script hash. `generate` warns if a new episode repeats an earlier one's puzzle set or script, using `output/*/*/episode.json`.
- **AI disclosure notes:** YouTube's disclosure page (read 2026-11-29) requires disclosure of *realistic* altered or synthetic content. It lists AI help with scripts as production assistance that needs no disclosure. It does not mention text-to-speech by name, and it says disclosure alone does not affect the ability to earn money. `upload_notes.md` gives a suggested answer to the AI-use question and the reason. The owner makes the final choice at upload. Nothing is uploaded by the tool.

## 6. Phase 0: YouTube Studio niche research (owner, by hand)

Added as `docs/research/youtube-niche-worksheet.md`. The owner runs searches in the YouTube Studio Research tab, if the channel has one, and on YouTube itself. Nothing is scraped. Suggested terms: `word search`, `word search puzzle`, `solve with me`, `puzzle with me`, `relaxing puzzle`, `study with me`, `cozy mystery story`, `bedtime mystery`, `mystery riddles`, `brain games for seniors`.

For each term, record: Studio's interest level and any "content gap" flag; then for the top 5 videos: length, voice (AI, human, none), puzzles per video, views, upload age, grid size on screen, and whether it has chapters.

| Finding | Sets (in `config/video.toml`) |
|---|---|
| Typical length of top videos | target episode length, puzzles per episode |
| Voice style that wins | narration density (cues per puzzle) |
| Grid legibility on phones | grid size cap, stage size, font size |
| Mystery or puzzle has more demand | which director gets built first in M4 |

## 7. Milestones

Each milestone ends with something the owner can run and look at. Tests cover the pure logic; the agent runs each command and reports what it saw.

**M0: Initialize (docs and contracts, no pipeline code)**
- Rename the package to `kdp_longform`, delete the template `Note` demo, keep `test_architecture.py`.
- Fill in CLAUDE.md (what it is, domain rules below, the thorough-test list), ROADMAP phases M1–M4 as **planned**, RISKS, the Phase 0 worksheet.
- ADR drafts, each with the research rule (primary sources, opened): **0001** rendering stack (Pillow + PyMuPDF + ffmpeg via subprocess, pydantic at the boundary, pytest-cov); **0002** `video_pack.json` contract v1; **0003** local TTS engine (decided at the start of M3).
- **KDP project, separate session in that repo:** add `puzzlebook video-pack <slug>`, which writes `out/<slug>/video_pack.json` (grids, placements, words, sub-themes, story cases, art paths, book title, format version). In that repo, this changes its six-file export contract, so it follows that repo's own Decision rules.
- Accept: `.\check.ps1` passes, and `uv run python -m kdp_longform --help` shows the commands.

**M1: Ingest and still frames**
- `VideoPackLoader`, `import-book`, `PuzzleFocusEngine`, `ThemeRegistry` with 3 skins (cozy mystery, botanical, noir), the layout and safe zone, `MotionEngine` math, `PillowCanvasComposer`, `PyMuPdfRasterizer`.
- Accept: `uv run python -m kdp_longform still --book historical_murder_mystery_word_search --puzzle 3 --at 80 --theme cozy_mystery` writes a PNG with the grid, word bank, timer, badge and the first reveals highlighted on the right cells.

**M2: Silent-to-ambient video, Ambient Puzzle Sessions**
- `AmbientPuzzleDirector`, `ChapterAndHookRegistry`, `VideoRenderer` with the segment cache, `FfmpegCommandBuilder`, `AudioMixer` with beds and foley (no narration yet), loudnorm, `chapters.txt`.
- Accept: `generate --book <slug> --mode ambient_puzzles --theme cozy_mystery --puzzles 3` writes a ~6 min MP4 and `chapters.txt`. A second run with no change re-encodes no segment. The render time is measured and recorded, and an NFR target is set from it.

**M3: Narration**
- ADR 0003 accepted. `script-request`, `NarrationScriptParser`, `LocalTtsSynth`, the TTS cache, timeline stretch to fit, ducking.
- Accept: the same command with a script gives narrated commentary, and the bed audibly ducks under speech. The mix measures within ±1 LU of the target (ffmpeg `ebur128` report).

**M4: Cozy Storytime and the full CLI**
- `CozyStorytimeDirector` (Ken Burns over case art, clue interludes, finale), the cold open for both modes, `description.md` (chapters, attribution, link placeholder) and `upload_notes.md`, the variation check.
- Accept: `uv run python -m kdp_longform generate --book historical_murder_mystery_word_search --mode cozy_storytime --theme cozy_mystery` and the same with `--mode ambient_puzzles` each write a ready-to-upload 16:9 MP4, `chapters.txt` and `description.md` in `output/<slug>/<episode>/`.

## 8. Domain rules to add to CLAUDE.md

- Book facts (title, words, answers, story text) come only from `video_pack.json`. Nothing is invented.
- Generated files go only to `output/<slug>/<episode>/`. The tool never writes into the KDP project.
- The render refuses any font, art or audio file with no `LICENCES.toml` or `fonts.toml` entry.
- Narration scripts and `video_pack.json` are untrusted: strict JSON, validated, never repaired silently.
- The app makes no network call. TTS runs locally.
- No segment has a static camera. All text and the badge stay inside the safe zone.
- A highlighted reveal covers exactly the cells of its placement, and those cells spell the word.
- The tool never uploads to YouTube. The owner uploads and answers the AI-use question.

## 9. Testing strategy

All tests use synthetic fixtures (a 5x5 and a 15x15 `video_pack.json` in `tests/fixtures/`, tiny generated PNGs, a silent WAV) and `tmp_path`. No real book, no MP4 render in the default run.

**Thorough (target 100% line and branch coverage on `domain/` and the engines in `application/`):**
- `VideoPackLoader`: valid pack, each missing or extra key, wrong version, a placement that runs off the grid, letters that do not spell the word, non-A–Z text, duplicate words.
- Cell → stage mapping for every direction (8 directions), grid sizes 5–20, and non-square stages (9:16).
- ROI clamping at all 4 edges and corners, with zoom limits. Keyframe interpolation at, between and outside keyframes. Easing endpoints and monotonicity. The no-static-camera check.
- Timer and chapter math: `MM:SS` and `H:MM:SS` formats, YouTube's chapter rules, chapters that still fit after narration stretches the timeline.
- Duck schedule: overlapping and adjacent windows merged, attack and release at the episode's edges, the volume expression string.
- `FfmpegCommandBuilder`: golden argument lists for encode, concat and mix. Paths with spaces and Windows backslashes are escaped correctly.
- Safe-zone check for every layout box in every config profile. Segment cache keys change when any input changes, and stay the same when nothing changes.
- `NarrationScriptParser`: the same strict cases as the loader.

**Light:** each director gives the expected segment order and total length for a fixture book (one success and one failure). Composer smoke test at 192x108. CLI smoke test (`--help`, `still` on a fixture).

**Opt-in, marked `render`, skipped without ffmpeg:** encode a 3 s segment and check it with `ffprobe` (1920x1080, H.264, AAC, the expected duration).

## 10. Risks (go into docs/RISKS.md)

| Risk | Mitigation |
|---|---|
| YPP rejects the channel as inauthentic or repetitive content | Original per-episode narration, the variation check, distinct skins and beds, Phase 0 research |
| Model-written word facts are wrong | The owner reviews the script before render (`--approve`) |
| Music or beds get Content ID claims | The licence gate. Prefer beds with clear commercial licences. |
| Motion fatigue over 30 min | Zoom and speed caps in config, drift instead of constant pans, owner review of M2 output |
| Long render times | 2x layer cache, parallel segments, segment cache, optional NVENC. Measured in M2. |
| The `video_pack.json` contract drifts between repos | `format_version`, strict validation, a fixture shared in both repos' tests |
| The local TTS model or voice licence does not allow commercial use | ADR 0003 opens the model's and voice's licence files before the choice |

## Verification

- After M0: `.\check.ps1` passes (ruff, format, pytest including the architecture and hook tests). `python -m kdp_longform --help` runs.
- Each later milestone: `.\check.ps1`, then the milestone's accept command run by the agent, with what was seen reported (frame PNGs opened and described, `ffprobe` output for the MP4, the `ebur128` loudness report, `chapters.txt` contents).
- What cannot be checked by script goes to the owner's checklist: legibility on a phone, motion comfort, voice quality, and whether each episode feels distinct.

## 11. Quiz Challenge mode (added 2026-11-29)

The rules and values are in [ADR 0005](decisions/0005-quiz-challenge-mode.md). The episode format is in [ADR 0006](decisions/0006-quiz-episode-spec.md). This section covers the design and the order of work.

### Layers

| Layer | New parts |
|---|---|
| `domain/` | grid and placement, `rounds/` (one file per type, common protocol), episode, pacing, points, mirror and scramble math |
| `application/` | `QuizChallengeDirector`, `PlanEpisode`, timer and variation use cases, `layouts/` (landscape first, portrait later), ports |
| `adapters/` | strict loaders for the pack and the episode spec, TOML registries, CLI |
| `infrastructure/` | Pillow composer, ffmpeg, audio mixer, TTS |

The mode reuses the parts in §2: `VideoPackLoader`, `PuzzleFocusEngine`, `MotionEngine`, `CanvasComposer`, `VideoRenderer`, the segment cache and the `AudioMixer`.

### Visuals and audio

- A countdown progress bar, a drifting procedural background, a highlight sweep along each placement, and act bumpers.
- Camera drift stays on during timers, at a small amplitude.
- Sound effects: tick, reveal chime, bumper whoosh. Each file needs a `LICENCES.toml` entry.
- Emoji clues need a colour emoji font that passes the licence gate. Text clues come first.

### Commands

`import-book` → `plan --book --profile --seed` → a model fills the text → `approve <spec>` → `generate <spec>`.

Later: `short --episode <id> --round <id>` renders one `speed_blitz` or single-grid round at 1080x1920, for 30 to 60 s.

### Milestones

These come before the milestones in §7. Q1 covers the same ground as M1.

| ID | Delivers | Accept |
|---|---|---|
| Q0 | ADR 0005 and 0006, rule changes, documents | The owner reads the documents |
| Q1 | Pack loader, `import-book`, grid geometry, layout, composer | `still` writes a PNG with correct highlights |
| Q2 | Episode spec parser, profiles, `standard_word_search` and `speed_blitz`, timers, points, planner | `plan` writes a spec and a timeline summary inside the length band |
| Q3 | Renderer, progress bar, sweeps, bumpers, sound effects, chapters | A short MP4 without narration, checked with `ffprobe` |
| Q4 | The other four round types, prompts, style packs, history check, `approve` | A full MP4 in both profiles |
| Q5 | ADR 0003, local TTS, phrase banks, ducking | A narrated MP4 and a loudness report |
| Q6 | Portrait layout and `short` | A 30 to 60 s 9:16 MP4 |

After Q6: Ambient (M2 and M3 work not already covered) and Storytime (M4).

### Tests

Add to §9, as thorough tests: the episode spec parser, every round rule, mirrored and sweep cell mapping, timer limits, points totals, the rhythm rule, length bands, the book cap, and the safe zone for each layout.

## Sources read for this plan (2026-11-29)

- YouTube Help, "YouTube channel monetization policies": https://support.google.com/youtube/answer/1311392
- YouTube Help, "Disclosing use of altered or synthetic content": https://support.google.com/youtube/answer/14328491

These become IEEE entries in `docs/REFERENCES.md` in M0, with ADR research adding YouTube's chapter rules, loudness reference, and ffmpeg and TTS documentation.
