# ADR 0025: A designed narrator voice with Qwen3-TTS, and recorded voice stems

- **Status:** Accepted for the build (2026-12-16). The owner approved the download (both models, `input/models/voice/qwen3-tts/`), the style prompt "Warm storyteller", WAV and MP3 stems, and float32 for narration only. The voice itself is **not chosen**: the owner listens at gate O2.
- **Size:** Decision. It adds two models, a second isolated environment, a new process boundary, a new stored format (the voice profile) and a reader of the owner's audio files.
- **Run:** Run F items 2 and 3 of the [roadmap](../../../docs/ROADMAP.md). The owner decided on 2026-12-15 that the narrator voice comes from Qwen3-TTS. Chatterbox ([ADR 0013](0013-custom-narrator-voice.md)) is not extended.

## Context

The tool has one speech port, `SpeechSynth.clip(text) -> SpeechClip(path, duration_s)`. Kokoro and Chatterbox implement it. A video plans from the measured length of each clip, so a new source must return a real WAV and its real length.

Narration lines have no ID today. The planner finds them by text (`spoken_texts`) and the cache keys on text. Item 2 needs a line ID, so this ADR defines one.

## Decision

### Out of scope (owner, 2026-12-16)

- No voice cloning of a person. No consent-file check. No real person's recording as a clone reference.
- The profile format has a `kind` key so a clone profile can come later. No clone code is built. The idea is in [BACKLOG](../../../docs/BACKLOG.md).

### Item 2: voice stems

1. A **line ID** is the first 12 hex characters of SHA-256 over the line's text after Unicode NFC. The same text always has the same ID, so the ID needs no spec change.
2. The owner puts a file named `<line ID>.wav` or `<line ID>.mp3` in `input/voices/stems/<book slug>/`. A command `voice-stems list` prints each line ID with its text and says which have a file.
3. `StemSpeechSynth` implements `SpeechSynth`. For a line with a stem, it decodes the file with the project's ffmpeg helper to a 24 kHz mono 16-bit WAV in `cache/tts_stems/`. It measures the length from that WAV. For a line with no stem, it asks the generated source it wraps (Kokoro or Qwen). The cache key holds the SHA-256 of the file, so a changed stem makes a new clip.
4. A stem is untrusted input. The decoder refuses a file over a size limit, a length over a limit, a file with no audio stream and a file that is not mono or stereo. The limits live in `config/voice_stems.toml`. ffmpeg runs with no network and no shell.
5. A stem is the owner's own recording. The tool does not check whose voice it holds. `upload.md` already says "Yes: check" for a realistic synthetic voice, and a stem keeps that rule.

### Item 3: a designed voice

1. **Two models, never loaded together.** `Qwen3-TTS-12Hz-1.7B-VoiceDesign` designs the voice. `Qwen3-TTS-12Hz-0.6B-Base` narrates. Both are Apache-2.0 [84]. The code runs in `work/qwen_env/`, a Python 3.13 environment that the main project never imports. `pyproject.toml` and `uv.lock` do not change. The dependency check is in [Package check](#package-check).
2. **The worker** `scripts/voice/qwen_worker.py` copies the Chatterbox pattern: JSON lines on stdin and stdout, `HF_HUB_OFFLINE=1`, a child process that loads the model once per run. It is a new file. The Chatterbox worker is not changed.
3. **Limits for the 6 GB GTX 1660 Ti:** `attn_implementation` `sdpa` (fallback `eager`), no `flash-attn`, batch size 1, one model loaded at a time. The design model runs in `float16`. The narration model runs in `float32`, because `float16` gives NaN there (see [Measured](#measured-2026-12-16-gtx-1660-ti)). The owner approved that exception on 2026-12-16. The speech codec runs in `float32` in both models. Between models the worker deletes the model, runs `gc.collect()` and `torch.cuda.empty_cache()`, or the parent ends the child and starts a new one. The parent does the second, because it frees all VRAM.
4. **Design step** (`voice-design`): the owner's style prompt and a sample line go to `generate_voice_design` [82]. The result is one WAV. The step trims silence, normalizes the peak and writes the profile.
5. **Voice profile** in `input/voices/profiles/<profile id>/`:
   - `reference.wav`: 24 kHz mono 16-bit, the designed sample.
   - `transcript.txt`: the sample line, exactly as spoken.
   - `profile.toml`: `format_version = 1`, `kind = "designed"`, `id`, `created`, `[design]` (`model`, `prompt`, `sample_line`, `seed`, `language`), `[reference]` (`sha256`, `seconds`, `sample_rate`).
   - The parser is strict. It rejects an unknown key, a missing key, a `kind` other than `designed`, a hash that does not match the WAV, and a transcript that differs from `sample_line`. A later clone profile adds `kind = "cloned"` and a `[consent]` table. Today the parser says "kind cloned is not built" and stops.
   - The profile holds only the prompt, the sample line and hashes. It holds no personal data.
6. **Narration** (`QwenSpeechSynth`, behind `SpeechSynth`): `0.6B-Base` runs `generate_voice_clone` with the profile's `reference.wav` and `transcript.txt` as the reference [82]. It is a clone of the designed sample. It is not a clone of a person. The cache key holds the model file hashes, the profile's reference hash, the generation values, the seed and the package version, as ADR 0013 does.
7. **`voice-narrate`** writes numbered WAVs, one merged track and `timestamps.json` (start and end of each line, in seconds) to `work/voice_narrate/<profile id>/`. It reuses `audition`'s joining code where it fits.
8. `config/audio.toml` `[voice] engine` gets the value `qwen`. The default stays `kokoro` until the owner picks a voice.
9. Model files go in `input/models/voice/qwen3-tts/<model>/`, each with a `LICENCES.toml` entry and a SHA-256 in `config/voice_qwen.toml`. The existing licence gate applies.
10. Voice profiles, stems, model caches, the environment and all audio output are in git-ignored folders (`input/`, `cache/`, `work/`, `output/`). A test proves each path is ignored.

### Package check

Checked on 2026-12-16 with `uv pip install --dry-run` in a scratch environment, Python 3.13, outside the repository [83]:

- `qwen-tts` 0.1.1 resolves with no conflict. It pins `transformers==4.57.3` and `accelerate==1.12.0`. It does not pin torch.
- It also pulls `gradio`, `onnxruntime`, `librosa`, `sox` and `pydantic`. The tool never runs `gradio`. Those packages exist only in the isolated environment.
- The main project's `pyproject.toml` and `uv.lock` were not read or changed by this check.
- Not checked: that a CUDA torch wheel for sm_75 (Turing) installs and matches `torchaudio`. The dry run resolved `torch 2.15.0` with `torchaudio 2.11.1`, which looks wrong, so the build pins both from the CUDA index and the smoke test proves the pair.

## Consequences

- **Disk:** about 2.5 GB for `0.6B-Base`, 4.5 GB for `1.7B-VoiceDesign` [84]. The environment adds several GB, as ADR 0013's did (about 2 GB). Only the owner's approval starts the download.
- **VRAM and precision:** the vendor states no figure and tests only `bfloat16` with `flash_attention_2` [81][82]. The measured values are below. Narration needs `float32`, which uses 5.06 GB of the 6 GB. Nothing else may use the GPU during a narration run.
- **Supply chain:** `qwen-tts` is not published with Trusted Publishing [83]. The build pins the exact versions and hashes of the wheels. The worker loads weights from local files only, and it loads `safetensors`, not pickles.
- **YouTube:** a designed voice is a realistic synthetic voice. The owner answers the AI-use question, as in ADR 0013.
- **Not supported by sources:** how good the voice sounds, any VRAM figure, and `float16` behaviour. These are tested or left to the owner.

## Measured (2026-12-16, GTX 1660 Ti)

- `1.7B-VoiceDesign` in `float16`, `sdpa`: peak 4.7 GB VRAM, a 3.4 s sample from the first try.
- With the speech codec (`speech_tokenizer`, stored as float32) in `float16`, every clip was NaN, in `sdpa` and in `eager`. The worker now casts the codec to `float32`. That costs about 0.7 GB.
- `0.6B-Base` in `float16`, codec in `float32`: a `device-side assert` in `torch.multinomial`. A hook search found the first non-finite value in `talker.code_predictor.model.layers.2.mlp.down_proj`, so the code predictor overflows. A try with only the predictor in `float32` failed on a dtype mismatch and was dropped.
- `0.6B-Base` in `float32`: peak 5.06 GB VRAM, a finite clip. About 12 s for a 2 s line in a first run, and about 20 s per line over 10 lines. A video with many new lines is a long background job. Cached lines cost nothing.
- Neither vendor page states a VRAM figure or `float16` behaviour [81][82][84]. These numbers are this machine's own.
- `qwen-tts` prints a `sox` error at import because SoX is not installed. It is only a warning. The worker moves file descriptor 1 to stderr so that no such output can break a protocol line.
- The exact versions of the isolated environment are in `scripts/voice/qwen_requirements.txt` (`uv pip freeze`). `torch 2.8.0+cu126` and `torchaudio 2.8.0+cu126` are a matching pair.

## Acceptance criteria

"Owner" means that only the owner can judge it. The agent prepares it and does not pass it.

| # | Criterion | How it is checked | Judge |
|---|---|---|---|
| A1 | The profile parser rejects an unknown key, a missing key, a bad `kind`, a hash mismatch and a transcript mismatch. | Unit tests | Agent |
| A2 | A line ID is stable for the same text and differs for a changed word. | Unit tests | Agent |
| A3 | A line with a stem returns the stem's measured length. A line with no stem goes to the wrapped source. A changed stem makes a new cache key. | Unit tests with a fake source | Agent |
| A4 | The decoder refuses a file over the size limit, over the length limit, with no audio, and a non-audio file renamed `.wav`. | Unit tests, small fixtures | Agent |
| A5 | The worker's protocol and the parent's handling of a failed or ended child match the Chatterbox pattern. | Unit tests with a fake child | Agent |
| A6 | `pyproject.toml` and `uv.lock` are unchanged. The new folders are git-ignored. | `git diff`, `git check-ignore` | Agent |
| A7 | Smoke test: on CUDA, `sdpa`, one short WAV from each model (design `float16`, narration `float32`), finite and not silent. It skips with no GPU, no model or no `RUN_GPU_SMOKE=1`. | `tests/test_qwen_smoke.py`, run here: passed | Agent |
| A8 | `1.7B-VoiceDesign` makes one sample on the GTX 1660 Ti, and VRAM use is recorded. | Real run: `voice-design` wrote profile `warm-storyteller-1`, 4.7 GB peak | Agent |
| A9 | One recorded stem renders in an episode with generated lines, and the plan uses the stem's real length. | `generate --draft --until-puzzle 1`: 1 of 6 lines from a stem (a stand-in MP3, not a recording of the owner), 5 generated | Agent |
| A10 | `voice-narrate` writes numbered WAVs, a merged track and a `timestamps.json` whose times match the WAV lengths. | Test plus a real run of 10 lines (45.4 s) | Agent |
| A11 | The default gate `.\check.ps1` passes with no model and no GPU. | Gate run | Agent |
| O1 | The style prompt describes the voice the owner wants. | Listening | **Owner** |
| O2 | The designed voice is good enough to be the narrator, and the owner picks one. | Listening check | **Owner** |
| O3 | A recorded stem sounds right beside generated lines (level, pace, gap). | Listening check | **Owner** |
| O4 | Answer to YouTube's AI-use question, and any upload. | At upload | **Owner** |

## Amendment 1: humanized delivery (2026-12-16, Run F item 6)

- **Size:** Slice. No new model, dependency or stored format. ffmpeg's `rubberband` filter does the stretch.
- **Why:** `0.6B-Base` takes no style instruction, and only Kokoro read `Line.speed`. So delivery is done to the audio after the voice makes it.

1. A spoken spec line may hold `*emphasis*`, `{pause 300}`, `{slow}` and `{fast}` ([voice guide](../../../docs/voice-style.md#delivery-markers-video-only)). Another brace or asterisk is refused when the spec is read. The line's text, its line ID and its captions hold no marker.
2. `DeliverySpeechSynth` wraps every generated voice. A line with no marker, no own speed and no variation goes to the voice unchanged, so its old cache key stays. Any other line is spoken in pieces, then stretched, made louder, trimmed at the joins and joined with its pauses. Its length is measured from the result.
3. `config/audio.toml` `[delivery]` holds the bounds. `variation` is off. When on, speed, pitch and marked pauses change by an amount that comes from the line's text, so a plan never changes between runs. "Pauses inside a line" means the marked pauses: the tool adds no new pause.
4. `Line.speed` now works for `custom` and `qwen`. Kokoro still reads it itself. A recorded stem is never changed.
5. Delivered clips are cached in `cache/tts_delivery/`.

**Not supported:** how natural the pieces sound. A voice that speaks a single word alone can sound cut. Only the owner's listening check judges it.

**Female profile (Run F item 5):** `warm-storyteller-f1` was designed with "adult woman" in the prompt and seed 7. The owner has not picked a voice.

## Amendment 2: the whole line is spoken, and the narrator is picked (2026-12-16)

- **Size:** Slice. No new model, dependency or stored format.
- **Why:** the owner heard amendment 1. The pause after "wait," sounded ok. The pause and the emphasis in the middle of a phrase sounded unnatural. Each piece was spoken alone, so a piece got the intonation of a whole sentence.
- **Evidence:** `0.6B-Base` has no instruction control [82]. Five samples with an ellipsis, a comma, a dash or capitals left no silence inside the phrase, and the owner heard no difference. So the plain text stays.

This replaces items 1 to 3 of amendment 1:

1. The voice speaks each line once, whole. Speech is never cut.
2. `{pause N}`, `{slow}` and `{fast}` work only at punctuation (or the line's start, for speed). Anywhere else the spec is refused.
3. A pause lengthens the silence nearest the mark, up to the marked length. A longer silence of the voice stays. With no silence near, the line plays unchanged and a warning prints. `[delivery] min_silence_ms` and `search_share` set what counts.
4. `*word*` is accepted and changes nothing.

**The narrator (owner gate O2, closed):** `warm-storyteller-f1`, engine `qwen`, `variation` on. New lines take about 20 s each on the GPU. `upload.md` drafts "AI use: Yes: check".

**Measured:** in the four demo lines every mark found a silence. One marked 400 ms pause grew from 260 to 410 ms. One 300 ms mark kept the voice's own 450 ms.

**Not supported:** how natural a lengthened pause sounds [85], [86]. The owner judges it by ear.

## Amendment 3: a faster pace and more speed variation (2026-12-16)

- **Size:** Slice. No new model, dependency or stored format.
- **What changes:** `[delivery]` gets `pace`, `exclaim_tempo` and `ellipsis_tempo`. `speed_jitter` rises from 0.04 to 0.07.
- **Why:** the owner found `warm-storyteller-f1` monotonous and a bit slow.
- **What stays:** speech is never cut. Kokoro and recorded stems do not change. A marked pause keeps its marked length.

`pace` is the speed of every line of the `qwen` and `custom` voices. A line that ends with `!` or `...` also takes its own factor. The values are in `config/audio.toml`. They are start values that the owner tunes by ear.

**Not supported:** how natural a stretched line sounds at these values. Only the owner's listening check judges it. A faster pace also shortens a video.

## Amendment 4: a livelier narrator (2026-12-16)

- **Size:** Tweak. A config value changes.
- **What changes:** the narrator is `dramatic-storyteller-f1`, designed with a wider-range prompt and a 13 s sample.
- **Why:** the owner found `warm-storyteller-f1` monotonous inside each line and across lines.

**Tried and dropped:** separate `bright` and `hushed` reference profiles for single lines. The owner heard three different voices, because the design model does not keep one identity across designs. The code was removed.

## Amendment 5: pace and expression come from Qwen3-TTS, not from ffmpeg (2026-12-16)

- **Size:** Slice. No new model, dependency or stored format.
- **What changes:** every speed and pitch change is off. Narration gets five settings. A test script compares variants.
- **Why:** the owner found the processed voice unnatural, and asked to test the model's own settings and prompts instead.
- **What stays:** both models, `float32` narration, the pauses, the ffmpeg code, the profiles and the compressor.

| `[delivery]` value | Before | Now | Reason |
|---|---|---|---|
| `variation` | true | false | It shifted the pitch of every line by up to 0.4 semitones and its speed by up to 7 %. |
| `pace` | 1.10 | 1.0 | No stretch of any line. |
| `exclaim_tempo`, `ellipsis_tempo` | 1.05, 0.93 | 1.0 | No stretch by line ending. |
| `slow_rate`, `fast_rate` | 0.88, 1.12 | 1.0 | `{slow}` and `{fast}` stay valid and change nothing. |

This replaces the values of amendment 3. A marked pause and the pauses between lines only add silence, so they stay. To turn a change on again, edit `config/audio.toml`.

**Model controls.** `0.6B-Base` takes no style instruction and has no speed setting (read in the installed `qwen-tts` 0.1.1). What can change its delivery is the reference audio, `x_vector_only`, the sampling values and the text. `[voice]` in `config/voice_qwen.toml` now holds `x_vector_only`, `temperature`, `subtalker_temperature`, `top_p` and `top_k`, at the model's own values. A value that differs from them enters the cache key, so older clips stay valid.

**Test.** `scripts/voice_ab.py` speaks the lines of `config/voice_ab_lines.txt` with each variant of `config/voice_ab.toml`, with no post-processing and no mix. Round 1 compares references. Round 2 compares model settings on the reference that the owner picks.

**Profile limits.** A profile now takes a prompt of 1000 characters (before: 500) and a sample line of 400 (before: 200). The new prompt has 509 characters, and a 200-character line is too short for a 15 to 20 s reference. The 30 s reference limit stays. `voice-design` now checks both lengths before the model loads.

**Not supported:** that a clone follows the pace of its reference. No vendor source states it. The script measures words per minute, and the owner judges by ear.

**Measured, round 1 (2026-12-16, GTX 1660 Ti, seven test lines, one run each).** Words per minute count the raw clips without the silence at both ends.

| Variant | Words per minute | Reference | Peak VRAM |
|---|---|---|---|
| Current `dramatic-storyteller-f1` | 186 | 13.5 s | 5.27 GB |
| New prompt, seed 7 | 195 | 15.0 s | 5.31 GB |
| New prompt, "Medium-brisk" | 193 | 15.1 s | 5.30 GB |
| New prompt, seed 11 | 192 | 17.2 s | 5.43 GB |

The three new references read 3 to 5 % faster than the current one. The word "brisk" made no measurable difference. The differences are small and come from one run each. The owner listened and picked seed 11.

**The narrator (2026-12-16):** `audiobook-seed11-f1`, with the model's own settings. It replaces `dramatic-storyteller-f1` of amendment 4. Round 2 was not run. The owner wants to look at the voice again after a couple of uploads.

