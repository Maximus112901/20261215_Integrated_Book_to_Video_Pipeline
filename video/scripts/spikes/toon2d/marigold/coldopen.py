"""The Marigold cold open: a stopped watch, fog and a swinging lamp (spike, ADR 0029; not approved).

Run from `video/` (Skia comes in for this one run only):
    uv run --with skia-python==144.1 python scripts/spikes/toon2d/marigold/coldopen.py OUT.mp4
The narration is the brief's (BRIEF.md). The title it announces is a working title: the owner has
not decided it.
"""

import math
import os
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
import skia
from make_clip import FPS, Voice, shared

sys.path.insert(0, str(Path(__file__).parent.parent / "engine"))
from toon2d.paint import blurred, ellipse, fill, ink, path_smooth, rng, stroke  # noqa: E402
from toon2d.text import draw_text  # noqa: E402

W, H = 1920, 1080
LEAD_S = 3.0  # the watch ticks before anyone speaks
GAP_S = 1.9
TAIL_S = 3.0
LINES = (
    "Eleven-forty.",
    "A watch stops.",
    "Six clues, one killer.",
    "Only 1% get all six.",
    "Ready?",
)
STOPS_AT = 1  # the line during which the watch stops ticking


CRACKS = (  # the smashed glass, from the point of the blow
    ((70, -70), (150, -60), (215, -110)),
    ((70, -70), (60, -150), (90, -215)),
    ((70, -70), (110, 10), (190, 60), (200, 120)),
    ((70, -70), (10, -40), (-60, -90)),
)


# two equal channels, at the level of the main video
LEVEL = "pan=stereo|c0=c0|c1=c0,loudnorm=I=-14.5:TP=-1.5:LRA=11,alimiter=limit=0.79:level=disabled"


def watch(cv, x, y, hand):
    """A pocket watch with a smashed glass. `hand` is the second hand's angle in radians."""
    cv.drawPath(ellipse(x, y - 318, 58, 58), stroke("#d9a441", 30))
    cv.drawPath(ellipse(x, y, 270, 270), fill("#d9a441"))
    cv.drawPath(ellipse(x, y, 270, 270), ink(14))
    cv.drawPath(ellipse(x, y, 222, 222), fill("#f4ecd8"))
    cv.drawPath(ellipse(x, y, 222, 222), ink(8))
    for i in range(12):
        angle = i * math.tau / 12
        inner, outer = 180, 208
        cv.drawLine(
            x + inner * math.sin(angle), y - inner * math.cos(angle),
            x + outer * math.sin(angle), y - outer * math.cos(angle), ink(12),
        )  # fmt: skip
    for share, length, width in ((11.667 / 12, 112, 24), (40 / 60, 170, 16)):  # 11:40
        angle = share * math.tau
        cv.drawLine(x, y, x + length * math.sin(angle), y - length * math.cos(angle), ink(width))
    cv.drawLine(x, y, x + 180 * math.sin(hand), y - 180 * math.cos(hand), stroke("#c8323c", 7))
    cv.drawPath(ellipse(x, y, 18, 18), fill("#1b1220"))
    for points in CRACKS:
        for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
            cv.drawLine(x + x0, y + y0, x + x1, y + y1, stroke("#5a4a6a", 4))


def lamp(cv, t):
    swing = 13 * math.sin(t * 1.9)
    cv.save()
    cv.translate(400, -40)
    cv.rotate(swing)
    cv.drawLine(0, 0, 0, 330, ink(10))
    cv.drawCircle(0, 420, 330, blurred(fill("#ffd27a", 0.28), 90))
    cv.drawPath(ellipse(0, 392, 46, 56), fill("#fff0b8"))
    cv.drawPath(
        path_smooth([(-100, 352), (-56, 300), (0, 282), (56, 300), (100, 352), (0, 360)]),
        fill("#2f7a68"),
    )
    cv.drawPath(
        path_smooth([(-100, 352), (-56, 300), (0, 282), (56, 300), (100, 352), (0, 360)]), ink(8)
    )
    cv.restore()


def fog(cv, t):
    random = rng(1894)
    for band in range(4):
        y = 560 + band * 150
        for _ in range(7):
            start, wide = random.uniform(0, W + 800), random.uniform(260, 520)
            x = (start + t * (30 + band * 16) * (-1 if band % 2 else 1)) % (W + 800) - 400
            cv.drawPath(
                ellipse(x, y + random.uniform(-30, 30), wide, 56),
                blurred(fill("#c9d2ee", 0.13), 34),
            )


def frame(cv, t, spoken):
    cv.clear(skia.Color(12, 16, 40))
    lamp(cv, t)
    stop = spoken[STOPS_AT][0]
    hand = math.tau * min(math.floor(t), math.floor(stop)) / 60
    cv.save()
    cv.translate(1130, 560)
    grow = 1.0 + 0.008 * t
    cv.scale(grow, grow)
    watch(cv, 0, 0, hand)
    cv.restore()
    fog(cv, t)
    for i, (start, _) in enumerate(spoken):
        until = spoken[i + 1][0] if i + 1 < len(spoken) else 1e9
        if start <= t < until:
            draw_text(cv, LINES[i], W / 2, 990, 84, "#fff3d6", outline="#1b1220", ow=14)
    if t < 0.5:
        cv.drawRect(skia.Rect.MakeWH(W, H), fill("#000000", 1.0 - t / 0.5))


def main(out: str) -> None:
    voice = Voice()
    voice.pieces.append(np.zeros(int(LEAD_S * voice.rate), dtype=np.float32))
    voice.cursor = LEAD_S
    for i, text in enumerate(LINES):
        voice.say(text, TAIL_S if i == len(LINES) - 1 else GAP_S)
    ticks = [(float(second), "clock") for second in range(int(voice.spoken[STOPS_AT][0]) + 1)]
    cues = [*ticks, (voice.spoken[STOPS_AT][0], "thud")]
    with tempfile.TemporaryDirectory() as work:
        audio = shared.mix(
            np.concatenate(voice.pieces), voice.rate, cues, voice.spoken, 0.0, Path(work) / "audio",
            shared.load_audio_settings(shared.AUDIO_CONFIG), shared.FOLEY_BOOST_DB,
        )  # fmt: skip
        audio *= min(1.0, shared.PEAK_CEILING / float(np.max(np.abs(audio))))
        sound = os.path.join(work, "sound.wav")
        with wave.open(sound, "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(voice.rate)
            handle.writeframes((audio * 32767).astype(np.int16).tobytes())
        command = [
            os.environ.get("TOON2D_FFMPEG", "ffmpeg"), "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-i", sound, "-af", LEVEL, "-ar", "48000",
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", out,
        ]  # fmt: skip
        encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
        surface = skia.Surface(W, H)
        info = skia.ImageInfo.Make(W, H, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType)
        pixels = bytearray(W * H * 4)
        for number in range(int(voice.cursor * FPS)):
            frame(surface.getCanvas(), number / FPS, voice.spoken)
            surface.readPixels(info, pixels, W * 4, 0, 0)
            encoder.stdin.write(pixels)
        encoder.stdin.close()
        if encoder.wait() != 0:
            raise SystemExit("ffmpeg failed")
    captions = [
        shared.Cue(start, text, end - start)
        for (start, end), text in zip(voice.spoken, LINES, strict=True)
    ]
    Path(out).with_suffix(".en.srt").write_text(shared.srt_text(captions), encoding="utf-8")
    print(f"{voice.cursor:.1f} s -> {out}")


if __name__ == "__main__":
    main(sys.argv[1])
