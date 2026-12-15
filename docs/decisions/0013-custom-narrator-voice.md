# ADR 0013: A custom narrator voice from two recordings, made with Chatterbox in an isolated environment

- **Status:** Accepted for the build (2026-12-07). The owner approved the order of models and the isolated environment in [plans/voice-cloning.md](../plans/voice-cloning.md). The friend signed the consent statement on 2026-12-07. The voice itself is **not chosen**: the owner listens at stop B, and Kokoro `af_heart` stays the default until then.
- **Size:** Decision. It adds a model, voice recordings of two people and a second speech engine.

## Context

The owner wants a narrator voice that no other channel has, made from the owner's voice and a friend's voice. All work stays on this PC ([ADR 0003](0003-local-tts-kokoro.md): no network call by the app).

## Decision

1. The second engine is **Chatterbox** (code `chatterbox-tts` 0.1.7, weights `ResembleAI/chatterbox`, MIT on the model card, read 2026-12-07). Its README says the project is retired. The tool runs a pinned local copy. Every output carries Resemble's PerTh watermark. The tool does not remove it.
2. It runs in `work/voice_env/`, a separate Python 3.13 environment that the main project never imports. `uv.lock` is unchanged. The app starts `scripts/voice/chatterbox_worker.py` as a child process with `HF_HUB_OFFLINE=1`. The weights were downloaded once by hand into `input/models/voice/chatterbox/`. A `LICENCES.toml` entry and a SHA-256 in `config/voice_custom.toml` pin every file.
3. The blend averages the two speakers' embeddings (the voice-encoder embedding for T3 and the x-vector for S3Gen). The prompt tokens and mel come from the owner's clip. The weight is `friend_weight`.
4. The speech cache key holds the whole recipe: model file hashes, reference clip hashes, weight, generation values, seed and package version.
5. The code refuses to start without a consent file that has a signature line for both people. The statement is in `input/voices/consent/` and not in git.
6. `config/audio.toml` `[voice] engine` is `kokoro` until the owner picks the custom voice. `voice-audition` renders the same lines in `af_heart` and each blend, into `work/voice_audition/`.
7. A per-line `speed` marker has no effect with the custom voice.

## Consequences

- `work/voice_env/` is about 2 GB with the CUDA 12.4 build of torch 2.6.0 and 3.2 GB of weights. A GTX 1660 Ti (6 GB) runs it at about 5.8 GB of VRAM use. The CPU alone needs about 8 s per second of speech.
- A security flaw in the retired package will not be patched. The package reads only the owner's recordings and the narration text.
- ADR 0003 stays valid for the fallback voice. It gets a note only if the owner picks the custom voice.
- The owner answers YouTube's AI-use question for a realistic synthetic voice.
