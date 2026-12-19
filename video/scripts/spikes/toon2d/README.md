# toon2d landscape spike (2026-12-19)

A spike, not wired into the render. It tests whether the owner's `toon2d-shorts` engine (a CPU-only
cartoon scene renderer on skia-python) can draw 16:9 scenes for the cloud / iPhone path. See
[ADR 0029](../../../docs/decisions/0029-toon2d-landscape-engine-spike.md).

- `engine/`: the engine as the owner supplied it (zip `toon2d-shorts` 1.1.1, MIT), with the five
  edits in `landscape.patch`: frame 1920x1080 (`scene.py`), caption defaults (`text.py`), default
  frame (`director.py`), size check (`qa.py`) and a wider `shop_counter` set (`sets.py`).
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
the Kokoro voice took 12 s. Sets that fill 16:9 as they are: `street`, `kitchen`. Widened here:
`shop_counter`. Still show a dark band at the right edge: `field`, `prehistoric`, `desert_rails`,
`town_top`. No licence gate, safe-zone check or pack input is connected.
