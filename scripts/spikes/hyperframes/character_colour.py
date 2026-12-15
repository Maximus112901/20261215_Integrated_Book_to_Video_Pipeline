"""Compare background colours of a HyperFrames clip and the Pillow path (ADR 0007 rule 4)."""

import subprocess
from pathlib import Path

from PIL import Image

OUT = Path("work/hf_char/cmp")
W, H = 1920, 1080
top, bottom = (0x2B, 0x21, 0x18), (0x18, 0x12, 0x0D)
image = Image.new("RGB", (W, H))
for y in range(H):
    mix = y / (H - 1)
    colour = tuple(round(a + (b - a) * mix) for a, b in zip(top, bottom, strict=True))
    image.paste(colour, (0, y, W, y + 1))
image.save(OUT / "pillow.png")
subprocess.run(
    [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-loop",
        "1",
        "-i",
        str(OUT / "pillow.png"),
        "-t",
        "1",
        "-r",
        "30",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_range",
        "tv",
        str(OUT / "pillow.mp4"),
    ],
    check=True,
)
for name, source in (
    ("pillow", OUT / "pillow.mp4"),
    ("hf", Path("work/hf_char/renders/scene.mp4")),
):
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(source),
            "-frames:v",
            "1",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=rgb24",
            str(OUT / f"{name}_decoded.png"),
        ],
        check=True,
    )
pillow = Image.open(OUT / "pillow_decoded.png").convert("RGB")
html = Image.open(OUT / "hf_decoded.png").convert("RGB")
worst = 0
for point in ((20, 20), (20, 540), (20, 1060), (1900, 20), (1900, 1060)):
    left, right = pillow.getpixel(point), html.getpixel(point)
    diff = max(abs(a - b) for a, b in zip(left, right, strict=True))
    worst = max(worst, diff)
    print(point, "pillow", left, "hyperframes", right, "diff", diff)
print("worst channel difference:", worst)
