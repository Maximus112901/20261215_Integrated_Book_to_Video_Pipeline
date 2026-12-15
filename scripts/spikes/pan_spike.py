"""M1 spike: which Pillow call gives a smooth, shimmer-free camera pan over a 2x layer?

Trial code, not part of the app. Run from the repository root:

    uv run --with pillow==13.0.0 python scripts/spikes/pan_spike.py

Writes MP4 clips, a comparison PNG and results.md to work/spike_pan/ (git-ignored).
"""

import math
import statistics
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageMath

OUTPUT_DIR = Path(__file__).resolve().parents[2] / "work" / "spike_pan"
STAGE = 888
LAYER_SCALE = 2
REFERENCE_SCALE = 4
FPS = 30
FRAMES = 6 * FPS
GRID_CELLS = 15
GRID_MARGIN = 20
CELL = (STAGE - 2 * GRID_MARGIN) / GRID_CELLS
MARKER_CELL = 7
MARKER = GRID_MARGIN + (MARKER_CELL + 0.5) * CELL
MARKER_RADIUS = 8
PAPER = (246, 240, 228)
INK = (40, 40, 40)
MARKER_RED = (200, 0, 0)
MOTION_LIMIT_PX = 0.1


@dataclass(frozen=True)
class Camera:
    center_x: float
    center_y: float
    zoom: float

    def box(self, scale: int) -> tuple[float, float, float, float]:
        """Visible region in layer pixels, clamped so it never leaves the stage."""
        size = STAGE / self.zoom
        left = min(max(self.center_x - size / 2, 0.0), STAGE - size)
        top = min(max(self.center_y - size / 2, 0.0), STAGE - size)
        right = min((left + size) * scale, STAGE * scale)
        bottom = min((top + size) * scale, STAGE * scale)
        return (left * scale, top * scale, right, bottom)


def ease_in_out(progress: float) -> float:
    if progress < 0.5:
        return 4 * progress**3
    return 1 - (-2 * progress + 2) ** 3 / 2


def drift(progress: float) -> Camera:
    # 34 stage px over 180 frames at zoom 1.06 is about 0.2 output px per frame.
    offset = 34 * (progress - 0.5)
    return Camera(STAGE / 2 + offset, STAGE / 2 + offset / 2, 1.06)


def push_in(progress: float) -> Camera:
    return Camera(STAGE / 2, STAGE / 2, 1.0 + 0.06 * progress)


def reveal(progress: float) -> Camera:
    eased = ease_in_out(min(progress * 2, 1.0))
    settle = max(progress - 0.5, 0.0) * 12
    return Camera(STAGE / 2 + 110 * eased + settle, STAGE / 2 - 90 * eased, 1.0 + 0.35 * eased)


PATHS: dict[str, Callable[[float], Camera]] = {
    "drift": drift,
    "push_in": push_in,
    "reveal": reveal,
}


def draw_scene(scale: int) -> Image.Image:
    image = Image.new("RGB", (STAGE * scale, STAGE * scale), PAPER)
    draw = ImageDraw.Draw(image)

    def fill_rect(left: float, top: float, right: float, bottom: float, color) -> None:
        # Pillow includes the end pixel, so subtract 1 to keep every scale aligned.
        draw.rectangle(
            (
                round(left * scale),
                round(top * scale),
                round(right * scale) - 1,
                round(bottom * scale) - 1,
            ),
            fill=color,
        )

    grid_end = STAGE - GRID_MARGIN
    for i in range(GRID_CELLS + 1):
        position = round(GRID_MARGIN + i * CELL)
        width = 2 if i % 5 == 0 else 1
        fill_rect(position, GRID_MARGIN, position + width, grid_end, INK)
        fill_rect(GRID_MARGIN, position, grid_end, position + width, INK)
    font = ImageFont.load_default(size=34 * scale)
    for row in range(GRID_CELLS):
        for column in range(GRID_CELLS):
            # The marker and its neighbours stay empty, so only the dot has a red tint there.
            if abs(row - MARKER_CELL) <= 1 and abs(column - MARKER_CELL) <= 1:
                continue
            letter = chr(ord("A") + (row * 7 + column * 3) % 26)
            center = (
                (GRID_MARGIN + (column + 0.5) * CELL) * scale,
                (GRID_MARGIN + (row + 0.5) * CELL) * scale,
            )
            draw.text(center, letter, font=font, fill=INK, anchor="mm")
    left = round((MARKER - MARKER_RADIUS) * scale)
    top = round((MARKER - MARKER_RADIUS) * scale)
    diameter = 2 * MARKER_RADIUS * scale
    draw.ellipse((left, top, left + diameter - 1, top + diameter - 1), fill=MARKER_RED)
    return image


def affine_data(camera: Camera, output_size: int) -> tuple[float, ...]:
    left, top, right, _ = camera.box(LAYER_SCALE)
    step = (right - left) / output_size
    return (step, 0.0, left, 0.0, step, top)


def method_affine(layer: Image.Image, camera: Camera) -> Image.Image:
    return layer.transform(
        (STAGE, STAGE),
        Image.Transform.AFFINE,
        affine_data(camera, STAGE),
        resample=Image.Resampling.BICUBIC,
    )


def method_resize_lanczos(layer: Image.Image, camera: Camera) -> Image.Image:
    return layer.resize((STAGE, STAGE), Image.Resampling.LANCZOS, box=camera.box(LAYER_SCALE))


def method_resize_bicubic(layer: Image.Image, camera: Camera) -> Image.Image:
    return layer.resize((STAGE, STAGE), Image.Resampling.BICUBIC, box=camera.box(LAYER_SCALE))


def method_affine_reduce(layer: Image.Image, camera: Camera) -> Image.Image:
    size = STAGE * LAYER_SCALE
    return layer.transform(
        (size, size),
        Image.Transform.AFFINE,
        affine_data(camera, size),
        resample=Image.Resampling.BICUBIC,
    ).reduce(LAYER_SCALE)


METHODS: dict[str, Callable[[Image.Image, Camera], Image.Image]] = {
    "A_affine_bicubic": method_affine,
    "B_resize_lanczos": method_resize_lanczos,
    "C_resize_bicubic": method_resize_bicubic,
    "D_affine_reduce": method_affine_reduce,
}


def expected_marker(camera: Camera) -> tuple[float, float]:
    left, top, right, _ = camera.box(1)
    factor = STAGE / (right - left)
    return ((MARKER - left) * factor, (MARKER - top) * factor)


def measured_marker(frame: Image.Image, camera: Camera) -> tuple[float, float]:
    """Centroid of the red tint (red minus green above the paper's own tint)."""
    expected_x, expected_y = expected_marker(camera)
    radius = math.ceil(MARKER_RADIUS * camera.zoom) + 6
    origin_x, origin_y = int(expected_x) - radius, int(expected_y) - radius
    size = 2 * radius + 1
    window = frame.crop((origin_x, origin_y, origin_x + size, origin_y + size)).load()
    paper_tint = PAPER[0] - PAPER[1]
    total = sum_x = sum_y = 0.0
    for y in range(size):
        for x in range(size):
            red, green, _ = window[x, y]
            weight = red - green - paper_tint
            total += weight
            # A pixel's centre is half a pixel past its index.
            sum_x += weight * (origin_x + x + 0.5)
            sum_y += weight * (origin_y + y + 0.5)
    return (sum_x / total, sum_y / total)


def difference(first: Image.Image, second: Image.Image) -> Image.Image:
    return ImageMath.lambda_eval(lambda names: names["a"] - names["b"], a=first, b=second)


def root_mean_square(image: Image.Image) -> float:
    squared = ImageMath.lambda_eval(lambda names: names["a"] * names["a"], a=image)
    # A 1x1 box resize of a float image is its mean.
    return math.sqrt(squared.resize((1, 1), Image.Resampling.BOX).getpixel((0, 0)))


def open_encoder(target: Path) -> subprocess.Popen:
    command = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24"]
    command += ["-s", f"{STAGE}x{STAGE}", "-r", str(FPS), "-i", "-"]
    command += ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", str(target)]
    return subprocess.Popen(command, stdin=subprocess.PIPE)


@dataclass
class Result:
    max_error: float
    max_step_error: float
    fidelity: float
    shimmer: float
    milliseconds: float


def measure(
    path_name: str,
    cameras: list[Camera],
    references: list[Image.Image],
    method_name: str,
    layer: Image.Image,
) -> Result:
    method = METHODS[method_name]
    errors, step_errors, fidelities, shimmers, durations = [], [], [], [], []
    previous_offset = previous_difference = None
    encoder = open_encoder(OUTPUT_DIR / f"{path_name}_{method_name}.mp4")
    for camera, reference in zip(cameras, references, strict=True):
        started = time.perf_counter()
        frame = method(layer, camera)
        durations.append((time.perf_counter() - started) * 1000)
        encoder.stdin.write(frame.tobytes())

        expected = expected_marker(camera)
        measured = measured_marker(frame, camera)
        offset = (measured[0] - expected[0], measured[1] - expected[1])
        errors.append(math.hypot(*offset))
        if previous_offset is not None:
            step_errors.append(math.dist(offset, previous_offset))
        previous_offset = offset

        current_difference = difference(frame.convert("F"), reference)
        fidelities.append(root_mean_square(current_difference))
        if previous_difference is not None:
            shimmers.append(root_mean_square(difference(current_difference, previous_difference)))
        previous_difference = current_difference
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for {path_name} {method_name}")
    return Result(
        max(errors),
        max(step_errors),
        statistics.fmean(fidelities),
        statistics.fmean(shimmers),
        statistics.median(durations),
    )


def reference_frame(reference_layer: Image.Image, camera: Camera) -> Image.Image:
    return reference_layer.resize(
        (STAGE, STAGE), Image.Resampling.LANCZOS, box=camera.box(REFERENCE_SCALE)
    )


def write_comparison(layer: Image.Image, reference_layer: Image.Image) -> None:
    crop_size, enlargement, label_height = 90, 4, 28
    tile = crop_size * enlargement
    # (path, progress, top-left of the crop in output pixels)
    views = [("drift", 0.37, (40, 40)), ("reveal", 1.0, (150, 150))]
    columns = ["reference", *METHODS]
    sheet = Image.new(
        "RGB", (len(columns) * (tile + 8), len(views) * (tile + label_height)), "white"
    )
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=18)
    for row, (path_name, progress, (crop_x, crop_y)) in enumerate(views):
        camera = PATHS[path_name](progress)
        for column, name in enumerate(columns):
            if name == "reference":
                frame = reference_frame(reference_layer, camera)
            else:
                frame = METHODS[name](layer, camera)
            crop = frame.crop((crop_x, crop_y, crop_x + crop_size, crop_y + crop_size))
            position = (column * (tile + 8), row * (tile + label_height))
            draw.text(position, f"{path_name}: {name}", font=font, fill="black")
            sheet.paste(
                crop.resize((tile, tile), Image.Resampling.NEAREST),
                (position[0], position[1] + label_height),
            )
    sheet.save(OUTPUT_DIR / "comparison.png")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    reference_layer = draw_scene(REFERENCE_SCALE)
    # Derived from the reference, so the scores compare methods and not two drawings.
    layer = reference_layer.reduce(REFERENCE_SCALE // LAYER_SCALE)
    lines = [
        "| Path | Method | Max motion error px | Max step error px "
        "| RMS vs reference | Shimmer RMS | Median ms | Motion |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for path_name, path in PATHS.items():
        cameras = [path(i / (FRAMES - 1)) for i in range(FRAMES)]
        references = [reference_frame(reference_layer, camera).convert("F") for camera in cameras]
        for method_name in METHODS:
            result = measure(path_name, cameras, references, method_name, layer)
            verdict = "pass" if result.max_error <= MOTION_LIMIT_PX else "FAIL"
            lines.append(
                f"| {path_name} | {method_name} | {result.max_error:.3f} "
                f"| {result.max_step_error:.3f} | {result.fidelity:.2f} "
                f"| {result.shimmer:.2f} | {result.milliseconds:.1f} | {verdict} |"
            )
            print(lines[-1], flush=True)
    write_comparison(layer, reference_layer)
    (OUTPUT_DIR / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
