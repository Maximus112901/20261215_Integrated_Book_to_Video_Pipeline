# Q5 plan: sound and narration for case file videos

- **Status:** Approved (2026-12-05). Owner answers are at the end.
- **Size:** Decision. It adds a dependency and model files (ADR 0003), a new audio stage and new keys in a stored format.
- **Engine:** [ADR 0003](../decisions/0003-local-tts-kokoro.md).
- **Replaces:** the narration flow in PLAN §4 for the case file mode. The quiz mode gets narration later.

## Goal

`generate` writes a case file MP4 with sound: a narrator, foley and a quiet bed that ducks under the voice. The mix is normalized to a target in config, and a loudness report is written next to the video.

## What changes

1. **Dependency and model.** `uv add kokoro-onnx==0.6.1` (needs the owner's permission at the prompt). The agent downloads `kokoro-v1.0.onnx` and `voices-v1.0.bin` once from the kokoro-onnx release `model-files-v1.1` into `input/models/kokoro/`. A `LICENCES.toml` entry records the source, licence and access date. `config/audio.toml` holds the SHA-256 of each file.
2. **Narration lines in the episode spec.** The case spec keeps one file and one approval hash (answer to question 2 below). New line keys:
   - top `lines`: `intro`, `board`, `hint_1`, `hint_2`, `solution`, `outro` (exists)
   - each `rounds[].lines`: `intro`, `nudge`, `reveal`
   Each line is at most 200 characters. Unknown keys are rejected. `TODO:` lines block approval as now. `plan` drafts them all as `TODO:` lines. A `made_for_kids` spec may not ask for comments. Story text is spoken only from the pack, never from the spec (answer to question 3).
3. **Cue plan (pure, `application/`).** Each line, and each piece of pack story text the narrator reads, becomes a `Cue` attached to a segment, with an offset. A screen that holds text stretches to `max(planned, cues + pad)`. A solve window never stretches: a `nudge` must fit inside it, or `generate` fails with the line named. Chapters are checked again after the stretch.
4. **Speech (port `SpeechSynth`).** `KokoroSpeechSynth` in `infrastructure/`. Its cache is `cache/tts/<sha256>.wav`. The key is `sha256(text, voice, speed, package version, model hash)`. Its measured duration feeds the cue plan.
5. **Foley and bed.** Files in `input/audio/foley/` and `input/audio/beds/`, each in that folder's `LICENCES.toml`, or the render refuses them (domain rule). The source of the files is question 4.
   - foley: a soft tick per found word, a chime when the clue builds, a page turn at a board, a clock tick in the last `low_time_s`
   - bed: one loop per video, crossfaded at the seam
6. **Duck schedule (pure).** Cue windows → merged windows → one piecewise-linear `volume` expression with `eval=frame` [44] for the bed: −10 dB under speech, 400 ms attack, 800 ms release (config). `sidechaincompress` stays the fallback if the expression is too long.
7. **Mix and mux (golden ffmpeg argument lists).** `adelay` places each clip, `amix` with `normalize=0` [44], then two-pass `loudnorm` in linear mode to `I` and `TP` from config [44]. Output: AAC-LC, stereo, 48 kHz, 384 kbps [45], muxed onto the joined video with `-c:v copy`. `ebur128=peak=true` writes `loudness.txt`.
8. **Config.** New file `config/audio.toml`: voice, speed, model hashes, pads, duck depth and times, foley levels, bed level, loudness target. The target starts at −14 LUFS and −1.5 dBTP. It is **unverified**: no primary source for YouTube's level was found (ADR 0003).

## Not doing

- Quiz-mode narration, Shorts, story animation, captions or subtitles.
- Word-level timing or lip sync.
- `script-request` and a separate narration file (PLAN §4). The spec holds the lines.
- Writing the real host lines. A model or the owner fills the `TODO:` lines as now. The test video uses obvious dummy lines.

## Tests

- **Thorough:** spec parser for the new keys (missing, unknown, too long, `TODO:`, comment prompt in `made_for_kids`); cue plan and stretch (offsets, pads, `nudge` that does not fit, chapters after stretch); duck schedule (overlap, adjacent, edges, golden expression); mix and mux argument lists (golden, Windows paths); TTS cache key; model hash check; licence gate for audio files.
- **Light:** `KokoroSpeechSynth` with a test that is skipped when the model is missing. No full MP4 in the default run.

## Acceptance criteria

| # | Criterion | Check |
|---|---|---|
| 1 | ADR 0003 accepted, references [34] to [47] in REFERENCES.md, RISKS TTS row updated | Read the files |
| 2 | `.\check.ps1` passes with kokoro-onnx in `uv.lock` | Run the gate |
| 3 | `generate` refuses a missing model file, a wrong hash and an unlisted audio file | Tests |
| 4 | The spec parser accepts the new line keys and rejects the bad cases above | Tests |
| 5 | Cue offsets, stretch and chapters are right, and a long `nudge` fails with its name | Tests |
| 6 | The duck expression matches its golden string, with windows merged | Tests |
| 7 | The ffmpeg mix, loudnorm and mux arguments match golden lists | Tests |
| 8 | A narrated draft of the 2-puzzle sample has one AAC stereo 48 kHz stream, and its audio length is within one frame of the video | `ffprobe` |
| 9 | `loudness.txt` shows integrated loudness within ±1 LU of the target and true peak at or under the target | `ebur128` report |
| 10 | The bed level under speech is about 10 dB lower than between cues | `ebur128` short-term values on the bed stem |
| 11 | A second `generate` synthesizes no new clip | Log line: 0 new clips |
| 12 | Narration audio is clear, the voice suits the host, and nothing talks over a reveal | **Owner judges** |
| 13 | Foley and bed sound right, and their level suits the voice | **Owner judges** |

## Order of work

1. Owner approval, then `uv add` and the model download.
2. Config, spec keys, cue plan, duck schedule, argument lists, with tests.
3. `KokoroSpeechSynth` and the cache. Three voice samples for the owner: `af_heart`, `af_bella`, `bf_emma`.
4. Foley and bed, mixer, mux, loudness report.
5. Narrated draft of the 2-puzzle sample, checks 8 to 11, documents.

## Owner answers (2026-12-05)

1. **Engine:** Kokoro through kokoro-onnx (ADR 0003).
2. **Lines:** in the episode spec, as the reserved `lines` keys.
3. **Narrator:** reads the pack's opening, case notes, hints and solution text aloud, plus the new host lines.
4. **Sound:** foley and bed are generated by code in this repository, with a licence entry that says so.

## As built (2026-12-05): changes from the plan

- **Loudness.** Two-pass loudnorm in linear mode cannot reach the target. Raw speech peaks sit about 20 dB over its loudness, and the quiet solve windows lower the whole video's loudness further. loudnorm then falls back to dynamic mode, which measured −21.8 LUFS and would lift the ducked bed. As built: a peak compressor on the voice stem with make-up gain, gain to the target found by measure and correct, and a limiter at 96 kHz on the whole mix. On the test draft: −14.2 LUFS, true peak −4.7 dBFS, and the limiter takes about 7 dB off the highest peaks. Settings: `[loudness]` in `config/audio.toml`.
- **Mix.** numpy places the voice and foley and ducks the bed, instead of one ffmpeg graph with `adelay` per event. A video has about 70 foley events. The duck is the same piecewise-linear schedule (`domain/duck.py`), applied in numpy, so its test checks breakpoints rather than an expression string.
- **Test video.** The repository's synthetic format 2 fixture (mystery 1, 3 puzzles), not the factory sample. The temporary root of the C3 run was gone, and the factory still writes format 1. Rebuilding a format 2 copy of real book data by hand was not attempted.
- **Spec lines.** Every narration key is optional. A missing key means nothing is said there.
