# ADR 0003: We use Kokoro-82M through kokoro-onnx for local narration

- **Status:** Accepted (2026-12-05). The owner chose Kokoro and approved the [Q5 plan](../plans/q5-narration.md).
- **Size:** Decision (see `CLAUDE.md`). It adds a dependency, a model file and an audio stage.

## Context

The case file video is silent. RISKS.md says no upload happens before narration, because a silent puzzle video with story cards is at risk under YouTube's monetization policy [1]. The owner chose a local TTS model with no cost, no key and no data leaving the PC (BACKLOG, PLAN §4). The app may make no network call. The machine is a Ryzen 9 4900HS laptop with 23 GB RAM and a GTX 1660 Ti (6 GB), on Windows, with Python 3.13.

The engine must meet these needs:

1. The model weights and the voice permit commercial use.
2. It runs offline on Windows with Python 3.13, from files on disk.
3. The voice is good enough for a sassy but friendly host over a 9 to 30 min video.
4. It installs without a C++ build, a GPU driver stack or a separate system installer.

If nothing is decided, Q5 cannot start and no video can be uploaded.

## Decision

We use the **Kokoro-82M v1.0** model [34], a decoder built on StyleTTS 2 [41], in its ONNX export, through the **kokoro-onnx 0.6.1** package [36]. The model files `kokoro-v1.0.onnx` and `voices-v1.0.bin` sit in `input/models/kokoro/`. A `LICENCES.toml` entry and a SHA-256 in `config/audio.toml` pin them. The app loads them from disk and refuses a missing file or a wrong hash. The owner (or the agent, with the owner's permission) downloads them once by hand. The app never downloads.

The default voice is `af_heart`, the only English voice with grade A in VOICES.md [35]. The voice name and speed are config values. Each narration line is synthesized once and cached by `sha256(text, voice, speed, package version, model hash)`.

The engine sits behind an application port, `SpeechSynth`. Tests use a fake synth and never load the model. A later engine swap changes only the infrastructure class and the config.

This ADR covers the engine only. The narration lines, the mix, ducking and loudness are in the [Q5 plan](../plans/q5-narration.md).

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: Kokoro-82M via kokoro-onnx | Apache-2.0 weights; the card says the model is used in commercial APIs [34]. 82 M parameters, about 300 MB (80 MB quantized) [36]. Python 3.10 to 3.13 [36]. Resolves on Windows to 13 packages, all wheels (checked with `uv pip compile`, 2026-12-05). espeak-ng ships in the `espeakng-loader` wheel [37], so no system install | Phonemizer [38] and espeak-ng [47] are GPL-3.0-or-later. One maintainer for kokoro-onnx. The training data includes "synthetic audio from closed TTS providers" [34] |
| `kokoro` (hexgrad, PyTorch) | The reference package, Apache-2.0 [46] | Needs PyTorch (gigabytes) and a separate espeak-ng install on Windows [46]. Same model, same quality |
| Piper (piper1-gpl) with a public-domain voice | Small and fast. Some voices have a clear dataset licence, for example `en_GB-cori-high` from LibriVox, public domain [40] | The engine is GPL-3.0-or-later [39]. Piper grants no licence over voices and "takes no position" on commercial use of the audio [39]. The common `lessac` voices exclude commercial use [39]. Its VITS voices sound flatter than Kokoro's to the agent, which is not a measured result |
| Windows built-in voices (SAPI) | Already installed, no dependency | Their licence for audio in monetized videos was not researched. Robotic voice. Windows-only API |
| Cloud TTS | Best quality | The owner ruled it out (BACKLOG). Breaks the no-network rule |

## What the sources do not establish

- **No listening test.** VOICES.md grades describe "the quality and quantity" of training data [35]. They are not listener scores. The owner judges the voice.
- **Training data.** The card says the data is "permissive/non-copyrighted" and includes synthetic audio from closed TTS providers [34]. Those providers' terms are not known here. The Apache licence covers the weights. It does not settle claims on the training data. Two named sources are CC BY 3.0 and CC BY 4.0 [34], which may ask for credit.
- **GPL parts.** Phonemizer [38] and espeak-ng [47] are GPL-3.0-or-later. The GPL governs distribution of the program. This tool runs on one PC and is not distributed. The repository holds only a dependency name, not GPL code. Audio output is not a copy of the program. This is the agent's reading, not legal advice. Someone who later ships the tool must check it again.
- **YouTube loudness.** YouTube's upload page gives AAC-LC, stereo, 48 kHz and 384 kbps for stereo [45]. It says nothing about loudness. No primary source for "−14 LUFS" was found. The value stays a config start value, marked unverified. BS.1770-5 [42] defines the measurement. EBU R 128 sets −23 LUFS for broadcast [43], which is not YouTube's level.
- **Short lines.** VOICES.md says voices are weak on utterances under 10 to 20 tokens and rush over 400 tokens [35]. Very short host lines may sound poor.
- **Speed on this PC.** Not measured. kokoro-onnx claims "near real-time on macOS M1" [36]. The cache limits the cost to new lines.

## Consequences

- Narration becomes possible offline, with no account and no cost per line.
- About 330 MB of model files must be kept outside git and checked by hash.
- `onnxruntime`, `numpy`, `phonemizer` and `espeakng-loader` enter `uv.lock`. Updates of the package or model change the cache key, so old clips are not reused by mistake.
- Revisit if the owner rejects the voice, if a voice with a clear licence and better quality appears, if the training-data question becomes a known problem, or if the tool is ever shared.

## References

[1], [34] to [43], [45] to [47]. [44] (ffmpeg filters) supports the Q5 plan in `docs/REFERENCES.md`.
