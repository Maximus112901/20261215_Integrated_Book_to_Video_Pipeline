"""Write the HyperFrames trial project: index.html and its local assets.

Run from the repository root, after the approved `npm ci`:

    uv run --no-project --python 3.13 python scripts/spikes/hyperframes/generate_html.py [camera]

camera is "transform" (default, CSS transform), "viewbox" (SVG viewBox) or "layer"
(CSS transform with will-change). A non-default camera writes to project_<camera>.
"""

import html
import json
import math
import shutil
import struct
import sys
import wave
from pathlib import Path

import scene

FONT_SOURCE = scene.ROOT.parent / "20261117_Amazon_KDP" / "puzzlebook" / "assets" / "fonts"
# Both fonts have an OFL record in that folder's fonts.toml. The files are only read there.
FONT_FILES = (
    "Oswald-Bold.ttf",
    "OFL-Oswald.txt",
    "AtkinsonHyperlegible-Bold.ttf",
    "OFL.txt",
    "fonts.toml",
)
GSAP_FILE = scene.TRIAL / "node" / "node_modules" / "gsap" / "dist" / "gsap.min.js"
SAMPLE_RATE = 48000


def css_color(color: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


def write_sound(assets: Path) -> None:
    """A short two-tone chime with a decaying envelope."""
    samples = bytearray()
    for index in range(int(SAMPLE_RATE * scene.SOUND_SECONDS)):
        time_s = index / SAMPLE_RATE
        envelope = min(time_s / 0.01, 1.0) * math.exp(-6 * time_s)
        value = math.sin(2 * math.pi * 880 * time_s) + 0.6 * math.sin(2 * math.pi * 1320 * time_s)
        sample = int(9000 * envelope * value)
        samples += struct.pack("<hh", sample, sample)
    with wave.open(str(assets / "chime.wav"), "wb") as target:
        target.setnchannels(2)
        target.setsampwidth(2)
        target.setframerate(SAMPLE_RATE)
        target.writeframes(bytes(samples))


def grid_svg() -> str:
    grid = scene.build_grid()
    parts = [
        f'<svg width="{scene.STAGE}" height="{scene.STAGE}" '
        f'viewBox="0 0 {scene.STAGE} {scene.STAGE}">',
        f'<rect width="{scene.STAGE}" height="{scene.STAGE}" fill="{css_color(scene.PAPER)}"/>',
    ]
    for index, placement in enumerate(scene.REVEALED):
        x, y = scene.cell_center(placement.row, placement.column)
        parts.append(
            f'<line id="sweep{index}" x1="{x}" y1="{y}" x2="{x}" y2="{y}" opacity="0" '
            f'stroke="{css_color(scene.HIGHLIGHT)}" stroke-width="{scene.HIGHLIGHT_WIDTH}" '
            'stroke-linecap="round"/>'
        )
    for row, line in enumerate(grid):
        for column, letter in enumerate(line):
            x, y = scene.cell_center(row, column)
            parts.append(f'<text class="letter" x="{x}" y="{y}">{html.escape(letter)}</text>')
    dot_x, dot_y = scene.dot_center()
    parts.append(
        f'<circle cx="{dot_x}" cy="{dot_y}" r="{scene.DOT_RADIUS}" fill="{css_color(scene.INK)}"/>'
    )
    parts.append("</svg>")
    return "\n".join(parts)


def page(camera: str) -> str:
    words = "\n".join(
        f'<li id="word-{placement.word}">{placement.word}</li>' for placement in scene.PLACEMENTS
    )
    sounds = "\n".join(
        f'<audio id="chime{index}" src="assets/chime.wav" data-start="{start}" '
        f'data-duration="{scene.SOUND_SECONDS}" data-volume="0.8"></audio>'
        for index, start in enumerate(scene.SOUND_STARTS)
    )
    sweeps = []
    for index, placement in enumerate(scene.REVEALED):
        end_x, end_y = scene.cell_center(*placement.cells()[-1])
        sweeps.append(
            {
                "index": index,
                "word": placement.word,
                "start": placement.sweep_start,
                "x": end_x,
                "y": end_y,
            }
        )
    config = {
        "duration": scene.DURATION,
        "stage": scene.STAGE,
        "sweeps": sweeps,
        "sweepSeconds": scene.SWEEP_SECONDS,
        "timerStart": scene.TIMER_START,
        "timerEnd": scene.TIMER_END,
        "bumperHoldEnd": scene.BUMPER_HOLD_END,
        "bumperEnd": scene.BUMPER_END,
        "height": scene.HEIGHT,
        "total": len(scene.PLACEMENTS),
    }
    panel_width = scene.PANEL_RIGHT - scene.PANEL_X
    layer_rule = "#world { will-change: transform; }" if camera == "layer" else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width={scene.WIDTH}, height={scene.HEIGHT}">
<script src="assets/gsap.min.js"></script>
<style>
@font-face {{ font-family: "TrialHead"; src: url("assets/Oswald-Bold.ttf"); font-weight: 700; }}
@font-face {{ font-family: "TrialGrid"; src: url("assets/AtkinsonHyperlegible-Bold.ttf");
  font-weight: 700; }}
body {{ margin: 0; }}
#root {{ position: relative; width: {scene.WIDTH}px; height: {scene.HEIGHT}px; overflow: hidden;
  background: {css_color(scene.BACKGROUND)}; color: {css_color(scene.CREAM)};
  font-family: "TrialHead"; font-weight: 700; }}
#stage {{ position: absolute; left: {scene.STAGE_X}px; top: {scene.STAGE_Y}px;
  width: {scene.STAGE}px; height: {scene.STAGE}px; overflow: hidden; }}
#world {{ width: {scene.STAGE}px; height: {scene.STAGE}px; transform-origin: 0 0; }}
#world svg {{ display: block; }}
{layer_rule}
.letter {{ font-family: "TrialGrid"; font-weight: 700; font-size: {scene.LETTER_SIZE}px;
  fill: {css_color(scene.INK)}; text-anchor: middle; dominant-baseline: central; }}
.panel {{ position: absolute; left: {scene.PANEL_X}px; width: {panel_width}px; margin: 0;
  line-height: 1.2; white-space: nowrap; }}
#header {{ top: 96px; font-size: 56px; }}
#words {{ top: 220px; font-size: 44px; list-style: none; padding: 0; display: grid;
  grid-template-columns: 1fr 1fr; row-gap: 34px; }}
#words li.found {{ color: {css_color(scene.HIGHLIGHT)}; text-decoration: line-through; }}
#timer {{ top: 690px; font-size: 52px; }}
#bar {{ position: absolute; left: {scene.PANEL_X}px; top: {scene.BAR_Y}px; width: {panel_width}px;
  height: {scene.BAR_HEIGHT}px; background: #3a405c; }}
#fill {{ width: 100%; height: 100%; background: {css_color(scene.ACCENT)};
  transform-origin: 0 50%; }}
#score {{ top: 840px; font-size: 40px; }}
#badge {{ top: 910px; font-size: 28px; opacity: 0.75; }}
#bumper {{ position: absolute; inset: 0; z-index: 10; display: flex; flex-direction: column;
  align-items: center; justify-content: center; background: {css_color(scene.ACCENT)};
  color: #ffffff; }}
#bumper h1 {{ font-size: 160px; margin: 0; }}
#bumper p {{ font-size: 64px; margin: 0; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{scene.DURATION}"
  data-width="{scene.WIDTH}" data-height="{scene.HEIGHT}">
<div id="stage"><div id="world">
{grid_svg()}
</div></div>
<h2 id="header" class="panel">Puzzle 1 of 1 · At the Harbour</h2>
<ul id="words" class="panel">
{words}
</ul>
<div id="timer" class="panel">00:24</div>
<div id="bar"><div id="fill"></div></div>
<div id="score" class="panel">Score: add your finds · 0 / {len(scene.PLACEMENTS)}</div>
<div id="badge" class="panel">From: {html.escape(scene.BOOK_TITLE)} on Amazon</div>
<div id="bumper" class="clip" data-start="0" data-duration="{scene.BUMPER_END}"
  data-layout-allow-overlap>
<p>ACT 2</p><h1>A BIT TRICKY</h1>
</div>
{sounds}
</div>
<script>
const config = {json.dumps(config)};
const element = (id) => document.getElementById(id);
const timeline = gsap.timeline({{ paused: true }});
const clock = {{ time: 0 }};

// Same camera as scene.camera_at.
const cameraMode = {json.dumps(camera)};
function applyCamera(time) {{
  const zoom = 1.04 + 0.04 * time / config.duration;
  const centerX = config.stage / 2 + 14 * Math.sin(2 * Math.PI * time / 24);
  const centerY = config.stage / 2 + 10 * Math.sin(2 * Math.PI * time / 31 + 1);
  const size = config.stage / zoom;
  const left = Math.min(Math.max(centerX - size / 2, 0), config.stage - size);
  const top = Math.min(Math.max(centerY - size / 2, 0), config.stage - size);
  if (cameraMode === "viewbox") {{
    element("world").firstElementChild.setAttribute("viewBox",
      `${{left}} ${{top}} ${{size}} ${{size}}`);
    return;
  }}
  element("world").style.transform =
    `matrix(${{zoom}}, 0, 0, ${{zoom}}, ${{-left * zoom}}, ${{-top * zoom}})`;
}}

// Text state is a pure function of time, so seeking in any order gives the same frame.
function applyText(time) {{
  const span = config.timerEnd - config.timerStart;
  const fraction = Math.min(Math.max((config.timerEnd - time) / span, 0), 1);
  const seconds = Math.ceil(fraction * span - 1e-6);
  element("timer").textContent = `00:${{String(seconds).padStart(2, "0")}}`;
  let found = 0;
  for (const sweep of config.sweeps) {{
    const done = time >= sweep.start + config.sweepSeconds - 1e-6;
    element(`word-${{sweep.word}}`).classList.toggle("found", done);
    if (done) found += 1;
  }}
  element("score").textContent = `Score: add your finds · ${{found}} / ${{config.total}}`;
}}

timeline.to(clock, {{
  time: config.duration, duration: config.duration, ease: "none",
  onUpdate: () => {{ applyCamera(clock.time); applyText(clock.time); }},
}}, 0);
timeline.fromTo("#fill", {{ scaleX: 1 }},
  {{ scaleX: 0, duration: config.timerEnd - config.timerStart, ease: "none",
     immediateRender: true }}, config.timerStart);
timeline.fromTo("#bumper", {{ y: 0 }},
  {{ y: -config.height, duration: config.bumperEnd - config.bumperHoldEnd,
     ease: "power2.inOut", immediateRender: false }}, config.bumperHoldEnd);
for (const sweep of config.sweeps) {{
  const line = `#sweep${{sweep.index}}`;
  timeline.set(line, {{ attr: {{ opacity: 1 }} }}, sweep.start);
  timeline.to(line, {{ attr: {{ x2: sweep.x, y2: sweep.y }}, duration: config.sweepSeconds,
    ease: "none" }}, sweep.start);
}}
applyCamera(0);
applyText(0);
window.__timelines = window.__timelines || {{}};
window.__timelines.main = timeline;
</script>
</body>
</html>
"""


def main() -> None:
    camera = sys.argv[1] if len(sys.argv) > 1 else "transform"
    if camera not in ("transform", "viewbox", "layer"):
        raise SystemExit(f"unknown camera mode: {camera}")
    project = scene.PROJECT
    if camera != "transform":
        project = scene.TRIAL / f"project_{camera}"
    assets = project / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in FONT_FILES:
        shutil.copyfile(FONT_SOURCE / name, assets / name)
    shutil.copyfile(GSAP_FILE, assets / "gsap.min.js")
    write_sound(assets)
    (project / "index.html").write_text(page(camera), encoding="utf-8")
    print(f"Wrote {project}")


if __name__ == "__main__":
    main()
