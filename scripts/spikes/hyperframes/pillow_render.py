"""The same trial scene drawn with Pillow (ADR 0004 method C) and encoded with ffmpeg, one process.

    uv run --no-project --python 3.13 --with pillow==13.0.0 \
        python scripts/spikes/hyperframes/pillow_render.py <output.mp4>

Needs the assets written by generate_html.py (fonts and the sound).
"""

import subprocess
import sys

import scene
from PIL import Image, ImageDraw, ImageFont

SCALE = 2
LAYER = scene.STAGE * SCALE


def font(name: str, size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(scene.ASSETS / name), round(size))


class Composer:
    def __init__(self) -> None:
        grid_font = font("AtkinsonHyperlegible-Bold.ttf", scene.LETTER_SIZE * SCALE)
        self.fonts = {size: font("Oswald-Bold.ttf", size) for size in (28, 40, 44, 52, 56)}
        self.ink = Image.new("L", (LAYER, LAYER), 0)
        draw = ImageDraw.Draw(self.ink)
        for row, line in enumerate(scene.build_grid()):
            for column, letter in enumerate(line):
                x, y = scene.cell_center(row, column)
                draw.text((x * SCALE, y * SCALE), letter, font=grid_font, fill=255, anchor="mm")
        dot_x, dot_y = scene.dot_center()
        radius = scene.DOT_RADIUS
        draw.ellipse(
            [(dot_x - radius) * SCALE, (dot_y - radius) * SCALE,
             (dot_x + radius) * SCALE - 1, (dot_y + radius) * SCALE - 1],
            fill=255,
        )  # fmt: skip
        self.layer_key: tuple | None = None
        self.layer: Image.Image | None = None
        self.panel_key: tuple | None = None
        self.panel: Image.Image | None = None
        self.bumper = self.draw_bumper()

    def stage_layer(self, time_s: float) -> Image.Image:
        key = tuple(scene.sweep_progress(placement, time_s) for placement in scene.REVEALED)
        if key != self.layer_key:
            layer = Image.new("RGB", (LAYER, LAYER), scene.PAPER)
            draw = ImageDraw.Draw(layer)
            for placement, progress in zip(scene.REVEALED, key, strict=True):
                if progress is None:
                    continue
                start = scene.cell_center(placement.row, placement.column)
                end = scene.cell_center(*placement.cells()[-1])
                tip = tuple(a + (b - a) * progress for a, b in zip(start, end, strict=True))
                points = [(x * SCALE, y * SCALE) for x, y in (start, tip)]
                radius = scene.HIGHLIGHT_WIDTH * SCALE / 2
                draw.line(points, fill=scene.HIGHLIGHT, width=round(2 * radius))
                for x, y in points:
                    draw.ellipse(
                        [x - radius, y - radius, x + radius, y + radius], fill=scene.HIGHLIGHT
                    )
            layer.paste(scene.INK, (0, 0), self.ink)
            self.layer_key, self.layer = key, layer
        return self.layer

    def panel_image(self, time_s: float) -> Image.Image:
        key = (scene.timer_text(time_s), scene.found_count(time_s))
        if key != self.panel_key:
            panel = Image.new("RGB", (scene.WIDTH, scene.HEIGHT), scene.BACKGROUND)
            draw = ImageDraw.Draw(panel)

            def text(x: float, y: float, content: str, size: int, color) -> None:
                # y is the middle of a CSS line box with line-height 1.2.
                draw.text(
                    (x, y + size * 0.6), content, font=self.fonts[size], fill=color, anchor="lm"
                )

            text(scene.PANEL_X, 96, "Puzzle 1 of 1 · At the Harbour", 56, scene.CREAM)
            for index, placement in enumerate(scene.PLACEMENTS):
                x = scene.PANEL_X + (index % 2) * (scene.PANEL_RIGHT - scene.PANEL_X) / 2
                y = 220 + (index // 2) * (44 * 1.2 + 34)
                found = (scene.sweep_progress(placement, time_s) or 0) >= 1.0
                color = scene.HIGHLIGHT if found else scene.CREAM
                text(x, y, placement.word, 44, color)
                if found:
                    middle = y + 44 * 0.6
                    width = self.fonts[44].getlength(placement.word)
                    draw.rectangle([x, middle - 2, x + width, middle + 1], fill=color)
            text(scene.PANEL_X, 690, key[0], 52, scene.CREAM)
            draw.rectangle(
                [scene.PANEL_X, scene.BAR_Y, scene.PANEL_RIGHT - 1,
                 scene.BAR_Y + scene.BAR_HEIGHT - 1],
                fill=(58, 64, 92),
            )  # fmt: skip
            score = f"Score: add your finds · {key[1]} / {len(scene.PLACEMENTS)}"
            text(scene.PANEL_X, 840, score, 40, scene.CREAM)
            badge = f"From: {scene.BOOK_TITLE} on Amazon"
            text(scene.PANEL_X, 910, badge, 28, (186, 178, 166))
            self.panel_key, self.panel = key, panel
        return self.panel

    def draw_bumper(self) -> Image.Image:
        bumper = Image.new("RGB", (scene.WIDTH, scene.HEIGHT), scene.ACCENT)
        draw = ImageDraw.Draw(bumper)
        middle = scene.WIDTH / 2
        draw.text((middle, 405), "ACT 2", font=font("Oswald-Bold.ttf", 64), anchor="mm")
        draw.text((middle, 570), "A BIT TRICKY", font=font("Oswald-Bold.ttf", 160), anchor="mm")
        return bumper

    def frame(self, time_s: float) -> Image.Image:
        frame = self.panel_image(time_s).copy()
        left, top, zoom = scene.camera_at(time_s)
        size = scene.STAGE / zoom
        box = (left * SCALE, top * SCALE, (left + size) * SCALE, (top + size) * SCALE)
        stage = self.stage_layer(time_s).resize(
            (scene.STAGE, scene.STAGE), Image.Resampling.BICUBIC, box=box
        )
        frame.paste(stage, (scene.STAGE_X, scene.STAGE_Y))
        filled = (scene.PANEL_RIGHT - scene.PANEL_X) * scene.timer_fraction(time_s)
        if filled >= 1:
            ImageDraw.Draw(frame).rectangle(
                [scene.PANEL_X, scene.BAR_Y, scene.PANEL_X + round(filled) - 1,
                 scene.BAR_Y + scene.BAR_HEIGHT - 1],
                fill=scene.ACCENT,
            )  # fmt: skip
        if time_s < scene.BUMPER_END:
            frame.paste(self.bumper, (0, round(scene.bumper_offset(time_s))))
        return frame


def encoder_command(output: str) -> list[str]:
    command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24"]
    command += ["-s", f"{scene.WIDTH}x{scene.HEIGHT}", "-r", str(scene.FPS), "-i", "-"]
    for _ in scene.SOUND_STARTS:
        command += ["-i", str(scene.ASSETS / "chime.wav")]
    chains = [
        f"[{index}:a]volume=0.8,adelay={round(start * 1000)}:all=1[sound{index}]"
        for index, start in enumerate(scene.SOUND_STARTS, start=1)
    ]
    inputs = "".join(f"[sound{index}]" for index in range(1, len(scene.SOUND_STARTS) + 1))
    chains.append(
        f"{inputs}amix=inputs={len(scene.SOUND_STARTS)}:normalize=0,"
        f"apad,atrim=0:{scene.DURATION}[mix]"
    )
    command += ["-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[mix]"]
    # CRF 16 matches the HyperFrames default quality; the BT.709 tags match its output.
    command += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"]
    command += ["-c:v", "libx264", "-crf", "16", "-colorspace", "bt709", "-color_primaries"]
    command += ["bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", output]
    return command


def main() -> None:
    composer = Composer()
    encoder = subprocess.Popen(encoder_command(sys.argv[1]), stdin=subprocess.PIPE)
    for index in range(scene.FRAMES):
        encoder.stdin.write(composer.frame(index / scene.FPS).tobytes())
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError("ffmpeg failed")


if __name__ == "__main__":
    main()
