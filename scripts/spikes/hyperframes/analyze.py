"""Check rendered trial videos: frame identity, highlight cells, motion and text crops.

    uv run --no-project --python 3.13 --with pillow==13.0.0 \
        python scripts/spikes/hyperframes/analyze.py identical a.mp4 b.mp4
    ... analyze.py highlights video.mp4
    ... analyze.py motion video.mp4
    ... analyze.py crops hyperframes.mp4 pillow.mp4
    ... analyze.py difference a.mp4 b.mp4
"""

import math
import statistics
import subprocess
import sys
from pathlib import Path

import scene
from PIL import Image, ImageChops, ImageDraw, ImageFont

OUTPUT = scene.TRIAL / "results"
# Two mid-solve frames with no highlight, then frames during and after every sweep.
HIGHLIGHT_TIMES = (
    3.0, 9.9, 10.75, 11.6, 13.0, 15.9, 16.75, 17.6, 20.0, 21.9, 22.75, 23.6, 26.0, 29.9,
)  # fmt: skip
MOTION_START = 2.7


def hashes(video: str, stream: str) -> list[str]:
    command = ["ffmpeg", "-v", "error", "-i", video, "-map", f"0:{stream}", "-f", "framemd5", "-"]
    listing = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    return [line.split(",")[-1].strip() for line in listing.splitlines() if line[:1] != "#"]


def frame_at(video: str, index: int) -> Image.Image:
    command = ["ffmpeg", "-v", "error", "-i", video, "-vf", f"select=eq(n\\,{index})"]
    command += ["-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    return Image.frombytes("RGB", (scene.WIDTH, scene.HEIGHT), raw)


def psnr(first: Image.Image, second: Image.Image) -> float:
    squared = total = 0
    for first_band, second_band in zip(first.split(), second.split(), strict=True):
        pairs = zip(first_band.tobytes(), second_band.tobytes(), strict=True)
        squared += sum((a - b) ** 2 for a, b in pairs)
        total += first.width * first.height
    return math.inf if squared == 0 else 10 * math.log10(255**2 * total / squared)


def identical(first: str, second: str) -> None:
    for stream, name in (("v:0", "video"), ("a:0", "audio")):
        one, two = hashes(first, stream), hashes(second, stream)
        differing = [i for i, (a, b) in enumerate(zip(one, two, strict=False)) if a != b]
        print(f"{name}: {len(one)} vs {len(two)} frames, {len(differing)} differ", end="")
        if differing and name == "video":
            worst = [psnr(frame_at(first, i), frame_at(second, i)) for i in differing[:5]]
            print(f"; first at {differing[:5]}, PSNR dB {[round(v, 1) for v in worst]}", end="")
        print()


def highlight_share(frame: Image.Image, row: int, column: int, time_s: float) -> float:
    """Share of the non-ink pixels near a cell centre that have the highlight colour."""
    center_x, center_y = scene.to_screen(scene.cell_center(row, column), time_s)
    radius = 0.22 * scene.CELL * scene.camera_at(time_s)[2]
    yellow = background = 0
    for y in range(int(center_y - radius), int(center_y + radius) + 1):
        for x in range(int(center_x - radius), int(center_x + radius) + 1):
            if math.hypot(x + 0.5 - center_x, y + 0.5 - center_y) > radius:
                continue
            red, green, blue = frame.getpixel((x, y))
            if red < 170 or green < 130:
                continue
            background += 1
            yellow += red - blue > 100
    return yellow / background if background else 0.0


def highlights(video: str) -> None:
    wrong_total = 0
    covered_shares, clear_shares = [], []
    for time_s in HIGHLIGHT_TIMES:
        index = round(time_s * scene.FPS)
        time_s = index / scene.FPS
        frame = frame_at(video, index)
        done, partial = set(), set()
        for placement in scene.REVEALED:
            progress = scene.sweep_progress(placement, time_s)
            if progress is None:
                continue
            reach = progress * (len(placement.word) - 1)
            for position, cell in enumerate(placement.cells()):
                # The round cap extends about half a cell past the sweep's tip.
                if progress >= 1 or position <= reach - 0.3:
                    done.add(cell)
                elif position < reach + 0.8:
                    partial.add(cell)
        missed, extra = [], []
        for row in range(scene.GRID_CELLS):
            for column in range(scene.GRID_CELLS):
                cell = (row, column)
                if cell in partial:
                    continue
                share = highlight_share(frame, row, column, time_s)
                (covered_shares if cell in done else clear_shares).append(share)
                # Blur and half-resolution colour around black letters lower a covered
                # cell's share, so the limit is the middle. The extremes show the margin.
                if cell in done and share < 0.5:
                    missed.append((cell, round(share, 2)))
                if cell not in done and share >= 0.5:
                    extra.append((cell, round(share, 2)))
        wrong_total += len(missed) + len(extra)
        print(
            f"t={time_s:6.3f} expected {len(done):2d} partial-skipped {len(partial)} "
            f"missed {missed} extra {extra}"
        )
    print(f"{len(HIGHLIGHT_TIMES)} frames, {wrong_total} wrong or missed cells")
    print(
        f"lowest share of an expected cell {min(covered_shares):.2f}, "
        f"highest share of any other cell {max(clear_shares):.2f}"
    )


def stage_frames(video: str):
    crop = f"crop={scene.STAGE}:{scene.STAGE}:{scene.STAGE_X}:{scene.STAGE_Y}"
    command = ["ffmpeg", "-v", "error", "-i", video, "-vf", crop]
    command += ["-f", "rawvideo", "-pix_fmt", "gray", "-"]
    process = subprocess.Popen(command, stdout=subprocess.PIPE)
    size = scene.STAGE * scene.STAGE
    while len(data := process.stdout.read(size)) == size:
        yield Image.frombytes("L", (scene.STAGE, scene.STAGE), data)
    process.wait()


def dark_centroid(frame: Image.Image, x: float, y: float, radius: int) -> tuple[float, float]:
    left, top = int(x) - radius, int(y) - radius
    size = 2 * radius + 1
    pixels = frame.crop((left, top, left + size, top + size)).tobytes()
    total = sum_x = sum_y = 0.0
    for offset, value in enumerate(pixels):
        weight = max(215 - value, 0)
        row, column = divmod(offset, size)
        total += weight
        sum_x += weight * (left + column + 0.5)
        sum_y += weight * (top + row + 0.5)
    return (sum_x / total, sum_y / total)


def motion(video: str) -> None:
    targets = {
        "dot": (scene.dot_center(), 13),
        "letter": (scene.cell_center(*scene.TRACKED_LETTER), 24),
    }
    samples: dict[str, list[tuple[float, float, float]]] = {name: [] for name in targets}
    for index, frame in enumerate(stage_frames(video)):
        time_s = index / scene.FPS
        if time_s < MOTION_START:
            continue
        zoom = scene.camera_at(time_s)[2]
        for name, (point, radius) in targets.items():
            screen_x, screen_y = scene.to_screen(point, time_s)
            expected = (screen_x - scene.STAGE_X, screen_y - scene.STAGE_Y)
            measured = dark_centroid(frame, *expected, round(radius * zoom))
            samples[name].append(
                (measured[0] - expected[0], measured[1] - expected[1], zoom)
            )  # fmt: skip
    for name, rows in samples.items():
        # Ink can sit at a fixed offset from the computed point (glyph shape, or how a shape
        # was rasterised). That offset scales with zoom and is not motion error.
        base_x = statistics.fmean(x / zoom for x, _, zoom in rows)
        base_y = statistics.fmean(y / zoom for _, y, zoom in rows)
        raw = max(math.hypot(x, y) for x, y, _ in rows)
        residuals = [(x - base_x * zoom, y - base_y * zoom) for x, y, zoom in rows]
        errors = [math.hypot(*residual) for residual in residuals]
        pairs = list(zip(residuals, residuals[1:], strict=False))
        steps = [math.dist(a, b) for a, b in pairs]
        axis_steps = [max(abs(b[axis] - a[axis]) for a, b in pairs) for axis in (0, 1)]
        print(
            f"{name}: {len(rows)} frames, raw max {raw:.3f}; after the fixed offset "
            f"({base_x:.3f}, {base_y:.3f}): max {max(errors):.3f} px, "
            f"mean {statistics.fmean(errors):.3f}, max step {max(steps):.3f} "
            f"(x {axis_steps[0]:.3f}, y {axis_steps[1]:.3f}), "
            f"mean step {statistics.fmean(steps):.3f}"
        )


def difference(first: str, second: str) -> None:
    one, two = hashes(first, "v:0"), hashes(second, "v:0")
    differing = [i for i, (a, b) in enumerate(zip(one, two, strict=True)) if a != b]
    if not differing:
        print("no differing frames")
        return
    print(f"{len(differing)} differing frames, from {differing[0]} to {differing[-1]}")
    for index in differing[:: max(len(differing) // 8, 1)]:
        delta = ImageChops.difference(frame_at(first, index), frame_at(second, index))
        red, green, blue = delta.split()
        largest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        counts = largest.histogram()
        peak = max(value for value, count in enumerate(counts) if count)
        print(
            f"  frame {index}: max difference {peak}/255, {sum(counts[1:])} pixels differ, "
            f"{sum(counts[9:])} by more than 8, inside {largest.getbbox()}"
        )


def crops(*videos: str) -> None:
    regions = [("grid", (240, 160, 440, 280)), ("panel", (1050, 840, 1250, 960))]
    zoom, label = 4, 30
    sheet = Image.new("RGB", (len(videos) * 808, len(regions) * (480 + label)), "white")
    draw = ImageDraw.Draw(sheet)
    caption = ImageFont.load_default(size=20)
    for column, video in enumerate(videos):
        name = Path(video).stem
        frame = frame_at(video, 20 * scene.FPS)
        for row, (region, box) in enumerate(regions):
            position = (column * 808, row * (480 + label))
            draw.text(position, f"{name}: {region}, 4x", font=caption, fill="black")
            enlarged = frame.crop(box).resize((800, 120 * zoom), Image.Resampling.NEAREST)
            sheet.paste(enlarged, (position[0], position[1] + label))
        frame.save(OUTPUT / f"frame600_{name.lower()}.png")
    sheet.save(OUTPUT / "text_crops.png")
    print(f"Wrote {Path(OUTPUT) / 'text_crops.png'}")


if __name__ == "__main__":
    commands = {
        "identical": identical,
        "highlights": highlights,
        "motion": motion,
        "crops": crops,
        "difference": difference,
    }
    commands[sys.argv[1]](*sys.argv[2:])
