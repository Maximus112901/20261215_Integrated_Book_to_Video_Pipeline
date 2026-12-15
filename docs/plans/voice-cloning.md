# Plan: a custom narrator voice from the owner's voice and a friend's voice (Decision)

Status: approved 2026-12-07 and built as [ADR 0013](../decisions/0013-custom-narrator-voice.md). Written 2026-12-06. Run 11 Slice (b) builds it. Kokoro `af_heart` stays the fallback.

## Size

Decision. It adds a model, a new data type (voice recordings of two people) and a second speech engine. It may change [ADR 0003](../decisions/0003-local-tts-kokoro.md). On approval the agent writes ADR 0013 from this plan.

## Request

The owner wants one narrator voice that no other channel has. It combines the owner's voice and a friend's voice. The owner's earlier idea was to start from the owner's voice and convert it to a female voice. It comes before the first final video. Everything runs on this PC.

## Needs

1. The model and its weights permit commercial use. The channel may earn money.
2. It runs offline from files on disk. The app makes no network call.
3. It needs only a short recording, not hours.
4. It runs on this PC: Ryzen 9 4900HS, 23 GB RAM, GTX 1660 Ti with 6 GB VRAM, Windows, Python 3.13.

## Sources read (all opened on 2026-12-06, see [56] to [60])

| Option | Code licence | Weights licence | Commercial use | Fits |
|---|---|---|---|---|
| Chatterbox (Resemble AI) [56] | MIT | MIT (card says "Licensed under MIT") | Not forbidden by the licence | Zero-shot cloning from a reference clip. Python 3.10 to 3.13 with torch 2.6.0 pinned. No VRAM figure stated. **README says it is retired and unmaintained since August 2026.** Every output carries a PerTh watermark. No way to switch it off was found |
| OpenVoice V2 (MyShell) [57] | MIT | MIT, "Free for commercial use" | Yes, stated | Tone colour cloning. Needs MeloTTS. Pins old packages (numpy 1.22.0, librosa 0.9.1, gradio 3.48.0) and states Python 3.9 in its usage guide. No hardware figure stated |
| XTTS-v2 (Coqui) [58] | Not read | Coqui Public Model License 1.0.0: "only non-commercial use" | **No.** The licence excludes any use with "direct or indirect payment" | Excluded |
| F5-TTS [59] | MIT | CC-BY-NC, because of its training data Emilia | **No** | Excluded |
| Kokoro voice blend [60] | Apache-2.0 (ADR 0003) | Apache-2.0 | Yes | Blends two fixed voicepacks. Cannot make a voice from a recording. The card names no encoder |

The XTTS code licence was not read. It does not matter, because the weights exclude commercial use.

## Recommendation

1. **Try Chatterbox first,** in a spike. It has the clearest fit: MIT on code and weights, zero-shot, and a torch pin that supports Python 3.13.
2. **OpenVoice V2 is the second option** if Chatterbox does not fit the GPU or sounds poor. Its old pins make it harder to install.
3. **Kokoro `af_heart` stays** if neither passes the owner's ear at stop B.

The retirement of Chatterbox means no fixes will come. The tool runs from a pinned local copy, so this does not break a render. A security flaw would not be patched. This is acceptable for a local tool that reads only the owner's own recordings.

## Isolated environment (so `uv.lock` does not change)

The model runs in its own Python environment in `work/voice_env/`, called as a subprocess, as ffmpeg and HyperFrames are. The main project gains no package. The new packages live in the isolated environment. The agent lists them with `uv pip compile` at the start of the Slice. The count is **not measured today**. torch alone is large (several GB). The agent reports the size before it installs.

The model weights download once by hand into `input/models/voice/`, with a `LICENCES.toml` entry and a SHA-256, as for Kokoro. After that the subprocess runs with network access off (`HF_HUB_OFFLINE=1`). The agent tests this offline.

## Blending two voices (the open technical point)

None of the sources read describes blending two speakers in Chatterbox or OpenVoice. Three ways exist. The spike decides which one works.

| Way | How | Risk |
|---|---|---|
| A. Average the speaker embeddings | Compute each speaker's embedding, average, feed the mix | The sources do not show an API for this. Needs a read of the code. May sound unstable |
| B. Mix the reference clips | Layer or alternate short clips of both voices into one reference | Crude. The result may sound like neither person |
| C. Voice conversion in two steps | Clone the friend's voice, then convert toward the owner's, or the reverse | Chatterbox has a conversion example (`example_vc.py`), not opened. Two passes add artefacts |

"Convert to a female voice" has no stated feature in any source. The spike tries a pitch and formant shift of the owner's clips with ffmpeg, before cloning. The result is not measured. If the friend's recordings alone give the wanted voice, way A or B may not be needed. The agent does not assume anything about the friend's voice.

## Recordings

1. **Owner:** 3 to 5 lines of the script, plus a few breaths, in a quiet room. Each reference clip is 5 to 12 seconds. The sources give 6 s (XTTS [58]) and under 12 s (F5-TTS [59]) as advice for those models. Chatterbox gives no length. The spike tries 5, 10 and 15 seconds.
2. **Friend:** the same. The friend reads the same lines.
3. Format: WAV, 24 bit or higher, 44.1 or 48 kHz, mono, no music, no echo. Keep the raw files in `input/voices/` outside git.
4. The agent writes an audition script that renders the same 10 lines in `af_heart` and in each candidate voice.

## Written consent from the friend

Before the agent touches the friend's recording, the owner gives the agent a written statement from the friend. It says:

1. The friend agrees to a synthetic voice made from their recording.
2. The voice may appear in videos of a channel that may earn money.
3. The agreement covers all future videos of the channel, or a stated end date.
4. The friend may withdraw. The plan for withdrawal: the owner stops new videos with the voice, and the owner decides about old ones.
5. The owner keeps the statement. The statement is not in git.

Without this statement the agent skips the friend's voice and tries the owner's voice alone.

## Time and size (not measured)

- **Training:** none for zero-shot. Chatterbox and OpenVoice clone at run time.
- **Render time per line:** not measured. The spike measures it on the 1660 Ti and on CPU. The 24 min case-002 draft has 95 lines. The agent reports the total.
- **GPU:** not known to be needed. The sources show `device="cuda"` examples and a `cpu` option. VRAM use is not stated, so 6 GB may or may not fit.
- The speech cache key gains the voice recipe: model hash, reference clip hashes, blend weights, shift values and package versions. A new recipe never reuses old clips.

## YouTube

The owner answers YouTube's AI-use question for a realistic synthetic voice. YouTube's page says content that "seems realistic" needs disclosure [49]. The plan assumes a cloned voice is such content. The owner confirms.

## What the sources do not establish

- No source says how to blend two speakers in either model.
- No source gives the VRAM need of Chatterbox, or a safe reference length for it.
- The PerTh watermark cannot be switched off by any documented option. Its effect on audio quality and on YouTube is not known.
- Weights licences do not cover the training data or the consent of the people in it.
- Whether an MIT licence on weights settles use in a monetized channel is the agent's reading. It is not legal advice.
- OpenVoice's Python 3.9 statement is old. It may work on newer Python. Not tested.

## Effect on ADR 0003

ADR 0003 stays valid for the fallback voice. A second engine sits behind the same `SpeechSynth` port. The change is in infrastructure and config. The ADR gets a "superseded in part" note only if the owner picks the new voice at stop B.

## Stop conditions in run 11 Slice (b)

- A model licence forbids commercial use.
- The friend's written statement is missing. The agent then goes on with the owner's voice alone.
- The recordings do not fit the model, or the voice sounds unusable on the owner's own listening test.

Slices (a) and (c) go on in each case.

## Tests (at the Slice)

- Thorough: the cache key changes when any recipe part changes, the loader refuses a model file with a wrong hash, and the code refuses a voice with no consent file.
- Light: one smoke test with a fake engine that the audition script lists all voices.
- None: how the voice sounds. The owner's ear decides at stop B.

## Owner decisions (2026-12-07)

1. Model order approved: Chatterbox, then OpenVoice V2, then `af_heart`.
2. The voice model runs in an isolated environment under `work/`. `uv.lock` does not change.
3. One take per reference line. The owner checks each clip right after recording.
4. The friend agreed verbally. The written statement is in `input/voices/consent/` and still needs the friend's signature or typed "I agree". The agent checks the file before it touches the friend's recording.
5. Still open: whether the owner accepts the retired status of Chatterbox. The order approval above implies yes.

## Open choices for the owner

1. Approve the order: Chatterbox, then OpenVoice V2, then `af_heart`.
2. Accept that a retired model is used from a pinned local copy.
3. Accept the isolated environment, which keeps `uv.lock` unchanged.
4. Confirm the friend agrees in writing.
