"""The Snowdrift POV cold open: a draft test render, not approved (spike, ADR 0029).

Run from `video/` with the toon2d virtualenv:
    work/t2d-venv/bin/python scripts/spikes/toon2d/snowdrift/coldopen.py OUT.mp4

The typed lines are the spec's `pov_cold_open` block. The beats follow
`book/designs/snowdrift-two/cold_open/case-1.md`, which the owner has not reviewed. No place, no
weapon and no harm is shown. The masked figure is a generic code-drawn outline with only the sheet's
shared traits (tall, short hair, peaked cap, long coat), so no suspect's rig is used.
"""

import json
import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import skia

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "engine"))
from toon2d.paint import blurred, ellipse, fill, ink, path_smooth, rng, rrect, stroke  # noqa: E402
from toon2d.text import draw_text, text_width  # noqa: E402

W, H, FPS, RATE = 1920, 1080, 30, 24000
LENGTH_S = 24.5
MOTIVE, VICTIM, AFTERMATH, REACTION, STING, QUESTION = 0.0, 4.0, 9.0, 14.0, 21.0, 23.0
LINE_AT = (0.5, 4.6, 9.6, 14.8, 17.6, 21.2)  # one per beat 1 to 6
TYPE_S = 0.045  # seconds a letter
RIM = "#9fb8e8"


def snowfall(cv, t, seed, n=130, size=4.0, alpha=0.8):
    random = rng(seed)
    for _ in range(n):
        x, y, k = random.uniform(0, W), random.uniform(0, H), random.uniform(0.5, 1.3)
        cv.drawCircle(
            (x - t * 40 * k + 12 * math.sin(t + x)) % W,
            (y + t * 90 * k) % H,
            size * k,
            fill("#ffffff", alpha),
        )


def motive(cv, t):
    """Greyscale: a sealed envelope changes hands beside the standing train."""
    cv.clear(skia.Color(34, 34, 38))
    cv.drawRect(skia.Rect.MakeXYWH(0, 150, W, 520), fill("#54545a"))
    for i in range(6):
        pane = rrect(80 + i * 320, 240, 220, 240, 40)
        cv.drawPath(pane, fill("#c9c9c4"))
        cv.drawPath(pane, ink(10))
    cv.drawRect(skia.Rect.MakeXYWH(0, 770, W, 310), fill("#77777d"))
    cv.drawLine(0, 770, W, 770, ink(8))
    reach = min(1.0, t / 1.6)
    reach = reach * reach * (3 - 2 * reach)
    take = max(0.0, min(1.0, (t - 2.2) / 1.4))
    envelope_x = 860 + 200 * take
    for side, start in ((-1, 250), (1, 1670)):
        hand = start + (envelope_x + side * 150 - start) * reach
        cv.drawPath(
            rrect(min(hand, start + side * 500), 560, abs(start + side * 500 - hand), 120, 50),
            fill("#96969c"),
        )
        cv.drawPath(
            rrect(min(hand, start + side * 500), 560, abs(start + side * 500 - hand), 120, 50),
            ink(8),
        )
        cv.drawPath(ellipse(hand, 620, 62, 50), fill("#b9b9b4"))
        cv.drawPath(ellipse(hand, 620, 62, 50), ink(8))
    cv.drawPath(rrect(envelope_x - 140, 540, 280, 170, 8), fill("#e8e8e2"))
    cv.drawPath(rrect(envelope_x - 140, 540, 280, 170, 8), ink(9))
    flap = path_smooth(
        [(envelope_x - 136, 546), (envelope_x, 636), (envelope_x + 136, 546)], close=False
    )
    cv.drawPath(flap, ink(7))
    cv.drawCircle(envelope_x, 634, 26, fill("#3a3a40"))
    snowfall(cv, t, 1)


def victim(cv, t):
    """Greyscale: a plain backlit outline standing in a doorway."""
    cv.clear(skia.Color(16, 16, 20))
    cv.save()
    zoom = 1.0 + 0.04 * t
    cv.translate(W / 2, 560)
    cv.scale(zoom, zoom)
    cv.translate(-W / 2, -560)
    cv.drawRect(skia.Rect.MakeXYWH(760, 130, 400, 800), blurred(fill("#d8d8d4"), 30))
    cv.drawRect(skia.Rect.MakeXYWH(780, 150, 360, 760), fill("#cfcfca"))
    body = path_smooth([(900, 430), (1020, 430), (1045, 700), (1010, 912), (910, 912), (875, 700)])
    cv.drawPath(body, fill("#141418"))
    cv.drawPath(ellipse(960, 368, 58, 66), fill("#141418"))
    cv.drawRect(skia.Rect.MakeXYWH(768, 140, 384, 780), stroke("#3a3a40", 24))
    cv.restore()
    cv.drawRect(skia.Rect.MakeXYWH(0, 930, W, 150), fill("#26262c"))


def aftermath(cv, t):
    """Colour: a swinging lamp, a fallen hat and a long plain shadow."""
    cv.clear(skia.Color(70, 36, 40))
    for x in range(0, W, 160):
        cv.drawRect(skia.Rect.MakeXYWH(x, 0, 150, 640), fill("#6a3a34"))
    cv.drawRect(skia.Rect.MakeXYWH(0, 640, W, 440), fill("#8a5a3a"))
    cv.drawLine(0, 640, W, 640, ink(10))
    for i in range(-8, 9):
        cv.drawLine(960 + i * 90, 640, 960 + i * 260, H, stroke("#4a2a20", 5))
    swing = 16 * math.sin(t * 2.4) * math.exp(-t * 0.12)
    cv.drawCircle(960 + swing * 12, 620, 420, blurred(fill("#ffd27a", 0.22), 90))
    shadow = path_smooth(
        [(1240, 660), (1400, 660), (1060, 900), (700, 1040), (560, 990), (900, 830)]
    )
    cv.drawPath(shadow, blurred(fill("#1a0c10", 0.7), 10))
    cv.drawPath(ellipse(620, 1010, 110, 56), blurred(fill("#1a0c10", 0.7), 10))
    cv.save()
    cv.translate(560, 820)
    cv.rotate(-14)
    cv.drawPath(ellipse(0, 40, 150, 34), fill("#2a2030"))
    cv.drawPath(ellipse(0, 40, 150, 34), ink(8))
    dome = path_smooth([(-92, 40), (-84, -40), (-30, -72), (40, -68), (88, -30), (92, 40)])
    cv.drawPath(dome, fill("#342838"))
    cv.drawPath(dome, ink(8))
    cv.drawPath(rrect(-90, 6, 180, 24, 6), fill("#8a2a3a"))
    cv.restore()
    cv.save()
    cv.translate(960, -20)
    cv.rotate(swing)
    cv.drawLine(0, 0, 0, 250, ink(8))
    cv.drawPath(ellipse(0, 300, 36, 36), fill("#fff0b8"))
    cv.drawPath(
        path_smooth([(-90, 288), (-52, 230), (0, 212), (52, 230), (90, 288), (0, 296)]),
        fill("#2f7a68"),
    )
    cv.restore()


def figure(cv, t, mouth_open):
    """The masked figure: near black, a rim light on jaw, mouth and hands, never eyes or brows."""
    dark = fill("#07060c")
    breathe = 4 * math.sin(t * 2.2)
    cv.save()
    cv.translate(960, breathe)
    coat = path_smooth(
        [(-150, 470), (150, 470), (340, 640), (390, 1120), (-390, 1120), (-340, 640)]
    )
    cv.drawPath(coat, fill("#0e0c16"))
    cv.drawPath(coat, stroke("#2a2840", 5))
    for side in (-1, 1):
        lapel = path_smooth(
            [(side * 130, 468), (side * 30, 520), (side * 70, 700), (side * 190, 560)]
        )
        cv.drawPath(lapel, stroke("#2a2840", 5))
    cv.drawPath(ellipse(0, 330, 132, 158), dark)
    jaw = path_smooth([(-124, 360), (-84, 450), (0, 490), (84, 450), (124, 360)], close=False)
    cv.drawPath(jaw, stroke(RIM, 7, 0.9))
    cv.drawPath(
        path_smooth([(-136, 250), (-140, 300), (-128, 330)], close=False), stroke("#1c1a2a", 16)
    )
    cv.drawPath(
        path_smooth([(136, 250), (140, 300), (128, 330)], close=False), stroke("#1c1a2a", 16)
    )
    crown = path_smooth([(-150, 228), (-176, 130), (0, 92), (176, 130), (150, 228)])
    cv.drawPath(crown, fill("#12101c"))
    cv.drawPath(crown, stroke(RIM, 4, 0.55))
    cv.drawPath(rrect(-148, 200, 296, 46, 10), fill("#0b0a12"))
    peak = path_smooth([(-160, 244), (0, 232), (160, 244), (110, 292), (0, 304), (-110, 292)])
    cv.drawPath(peak, dark)
    cv.drawPath(peak, stroke(RIM, 4, 0.55))
    lips = 3 + 16 * mouth_open
    cv.drawPath(ellipse(0, 418, 36, lips), stroke(RIM, 5, 0.95))
    tremble = 3 * math.sin(t * 23)
    for side in (-1, 1):
        x, y = side * 120 + tremble * side, 760
        arm = path_smooth(
            [(side * 320, 640), (side * 300, 840), (x + side * 30, y + 30)], close=False
        )
        cv.drawPath(arm, stroke("#2a2840", 46))
        hand = path_smooth(
            [
                (x - 46, y),
                (x - 30, y - 62),
                (x + 30, y - 62),
                (x + 46, y),
                (x + 20, y + 40),
                (x - 20, y + 40),
            ]
        )
        cv.drawPath(hand, dark)
        cv.drawPath(hand, stroke(RIM, 6, 0.85))
        for finger in (-18, 0, 18):
            cv.drawLine(x + finger, y - 54, x + finger, y - 6, stroke(RIM, 3, 0.6))
    cv.restore()


def reaction(cv, t):
    cv.clear(skia.Color(2, 2, 6))
    cv.drawCircle(960, 420, 520, blurred(fill("#28305a", 0.45), 140))
    zoom = 1.0 + 0.012 * t
    cv.save()
    cv.translate(960, 420)
    cv.scale(zoom, zoom)
    cv.translate(-960, -420)
    # one slow mouthed word while its line is typed: no voice, so no chattering loop
    figure(cv, t, math.sin(math.pi * min(1.0, max(0.0, (t - 0.9) / 0.9))))
    cv.restore()


def sting(cv, t):
    """Footsteps lead away and the snow covers them."""
    cv.clear(skia.Color(150, 170, 214))
    cv.drawRect(skia.Rect.MakeXYWH(0, 0, W, 300), fill("#1c2448"))
    for i in range(9):
        born = i * 0.16
        if t < born:
            continue
        cover = max(0.0, min(1.0, (t - born - 0.5) / 1.3))
        k = 1.0 - i * 0.075
        x = 760 + i * 55 + (48 if i % 2 else -48) * k
        cv.drawPath(ellipse(x, 1000 - i * 76, 44 * k, 62 * k), fill("#4a5688", 1.0 - 0.85 * cover))
    snowfall(cv, t, 7, n=320, size=6.5, alpha=0.95)


def question(cv, t, text):
    cv.clear(skia.Color(8, 8, 18))
    snowfall(cv, t, 9, n=90, size=3.5, alpha=0.5)
    size = 84
    while text_width(text, size) > W - 240:
        size -= 2
    draw_text(cv, text, W / 2, 570, size, "#fff3d6")


def typed(cv, t, lines):
    """The newest line that has started, typed letter by letter."""
    current = None
    for start, line in zip(LINE_AT, lines, strict=True):
        if start <= t < start + 3.4:
            current = (start, line)
    if current is None:
        return
    start, line = current
    shown = line[: int((t - start) / TYPE_S) + 1]
    width = text_width(line, 58)
    cv.drawRoundRect(
        skia.Rect.MakeXYWH(W / 2 - width / 2 - 34, 908, width + 68, 100),
        18,
        18,
        fill("#05040a", 0.8),
    )
    draw_text(cv, shown, W / 2 - width / 2, 978, 58, "#f4f6ff", align="left")


def frame(cv, t, lines, detective_line):
    beats = (
        (QUESTION, None),
        (STING, sting),
        (REACTION, reaction),
        (AFTERMATH, aftermath),
        (VICTIM, victim),
        (MOTIVE, motive),
    )
    start, draw = next(beat for beat in beats if t >= beat[0])
    cv.save()
    if draw is None:
        question(cv, t - start, detective_line)
    else:
        draw(cv, t - start)
    cv.restore()
    if draw is not None:
        typed(cv, t, lines)
    fade = min((t - start) / 0.25, 1.0)  # each beat comes up out of black
    if fade < 1.0:
        cv.drawRect(skia.Rect.MakeXYWH(0, 0, W, H), fill("#000000", 1.0 - fade))


def soundtrack():
    """Wind, a slow heartbeat, a tick for each typed letter's word and a thud on each cut."""
    times = np.arange(int(LENGTH_S * RATE)) / RATE
    noise = np.random.default_rng(1893).standard_normal(times.size)
    wind = np.convolve(noise, np.ones(60) / 60, mode="same")
    audio = wind * (0.5 + 0.5 * np.sin(2 * np.pi * times / 5.0)) * 0.5

    def add(at, clip):
        start = int(at * RATE)
        clip = clip[: max(0, audio.size - start)]
        audio[start : start + clip.size] += clip

    t = np.arange(int(0.25 * RATE)) / RATE
    beat = np.sin(2 * np.pi * 52 * t) * np.exp(-t / 0.06)
    at = VICTIM
    while at < STING:
        gap = 1.1 if at < REACTION else 0.78
        add(at, beat * 0.35)
        add(at + 0.22, beat * 0.22)
        at += gap
    for cut in (VICTIM, AFTERMATH, REACTION, QUESTION):
        t = np.arange(int(0.9 * RATE)) / RATE
        add(cut, np.sin(2 * np.pi * 44 * t) * np.exp(-t / 0.22) * 0.5)
    return np.clip(audio, -1, 1)


def main(out: str) -> None:
    spec = json.loads((HERE / "data" / "episode-spec.json").read_text(encoding="utf-8"))
    block = spec["pov_cold_open"]
    lines = [line["text"] for line in block["lines"]]
    surface = skia.Surface(W, H)
    with tempfile.TemporaryDirectory() as work:
        sound = os.path.join(work, "sound.wav")
        with wave.open(sound, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(RATE)
            handle.writeframes((soundtrack() * 32767).astype(np.int16).tobytes())
        command = [
            os.environ.get("TOON2D_FFMPEG", "ffmpeg"), "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", sound, "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", out,
        ]  # fmt: skip
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
        info = skia.ImageInfo.Make(W, H, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
        pixels = bytearray(W * H * 4)
        for number in range(int(LENGTH_S * FPS)):
            frame(surface.getCanvas(), number / FPS, lines, block["detective_line"])
            surface.readPixels(info, pixels, W * 4, 0, 0)
            encoder.stdin.write(pixels)
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise SystemExit("ffmpeg failed")


if __name__ == "__main__":
    main(sys.argv[1])
