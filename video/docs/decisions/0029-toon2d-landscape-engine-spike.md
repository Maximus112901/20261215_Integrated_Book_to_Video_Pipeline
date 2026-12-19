# ADR 0029: Test the toon2d engine as a 16:9 cloud scene renderer, as a spike only

- **Status:** Proposed (2026-12-19). Becomes **Accepted** when the owner approves integration. Nothing here is wired into `generate`, `release` or the licence gate.
- **Size:** Decision (a new dependency, skia-python, and a new rendering engine).

## Context

The owner wants to make videos from an iPhone through a Claude cloud session. That container has 4 CPUs, no GPU and no Windows, so the Qwen narrator ([ADR 0025](0025-qwen3-tts-designed-voice-and-voice-stems.md)) is out and Kokoro ([ADR 0003](0003-local-tts-kokoro.md)) is the cloud voice. HyperFrames ([ADR 0028](0028-hyperframes-main-engine.md)) already runs there, but it draws our own rigs and plates. The owner supplied `toon2d-shorts` [89], a CPU-only cartoon scene engine for vertical Shorts, and asked whether it can serve a 16:9 pipeline instead. If nothing is decided, the cloud path keeps HyperFrames and Pillow only.

## Decision

We keep toon2d as a **spike** under `scripts/spikes/toon2d/`. We do not add skia-python to `pyproject.toml`, and we do not change the render. The owner decides after reading the result below whether to plan an integration.

What the spike showed (run in the cloud container, 2026-12-19):

- skia-python 144.1 [88] imports only after `libegl1` and `libgl1` are installed. This matches the README's Linux requirement [87].
- Four constants and one set were enough to render 1920x1080: frame size, plane margins, caption defaults, default frame, size check, and a world-centre constant `WX, WY` so the camera stays on the portrait-painted sets (`landscape.patch`). A 58.8 s scene with Kokoro narration, 7 scenes, 3 sets and 2 characters rendered in 77 s with 4 workers (0.03 s per frame) and the engine's own `check` passed (1920x1080, 30 fps, -14 LUFS).
- The dark right-edge band came from the camera centre, not the painted width. With `WX, WY`, six of seven sets filled 16:9 in a stills sheet; `town_top` still shows thin side bands.

What stays: puzzle rounds stay in Pillow, the character scenes and cold open stay in HyperFrames, and every domain rule in [AGENTS.md](../../../AGENTS.md) still binds. toon2d has its own cast and sets, so it does not replace the detective, the rigs or the plates, and none of its art has a likeness or licence record.

If the owner approves an integration, it needs its own plan: a port in `application/`, an adapter in `infrastructure/`, pack-only story facts, the licence gate for its font and art, the safe zone and tunables from config, no network (its `doctor` calls PyPI), the container's ffmpeg through `TOON2D_FFMPEG`, and tests.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: spike only | Costs no dependency; shows what a port needs | Nothing ships yet |
| Replace HyperFrames and Pillow with toon2d | One CPU engine, phone-friendly | Loses the puzzle grids, the detective and the licence trail; rewrites sets |
| Add toon2d for a separate Shorts format | Matches what it was built for (1080x1920) | A new format with its own plan; not the 16:9 ask |
| Do nothing | No risk | The cloud path has no cheap scene renderer |

## What the sources do not establish

- [87] lists platforms and the libEGL need. It says nothing about speed, so the 0.03 s per frame is our measurement on one scene in one container, not a general figure. The engine's README claims 0.11 s per frame on 2 cores for portrait [89]; the two are not comparable (workers, scene and frame size differ).
- [88] has no licence field, so the licence is read from the repository's LICENSE [87].
- [89] came as a zip with no upstream address, so we cannot check its history or for updates. Its claims that the characters and sets are original, and its notices about ffmpeg and model licences, were not verified against their own pages.
- We looked at three of its sets and two characters, not the whole library, and ran no Windows test.

## Consequences

- If integrated: a new dependency with a system library (libEGL) that the cloud setup script must install, and about 2,500 lines of set painting to widen or redo for 16:9.
- Six of the seven sets we tried filled 16:9 once the camera centre was fixed; `town_top` still needs work. Character frames needed landscape-sized windows.
- What would make us drop it: the owner prefers the existing rigs and plates, or the characters cannot be replaced with our rigs.
