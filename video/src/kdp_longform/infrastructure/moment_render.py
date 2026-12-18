"""Draws the frames of a moment with Pillow (ADR 0011).

Every motion is a pure function of the time `t`, and every effect repeats a whole number of
times over the moment, so a `loop` moment ends on its first frame. The same spec gives the same
frames: effect points come from a generator seeded by the moment id.
"""

import math
import tomllib
from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from random import Random
from typing import Protocol

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat

from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.moment import (
    Actor,
    Moment,
    MomentRules,
    actor_state,
    camera_view,
    shot_at,
)

PLATE_FOLDER = "assets/plates"
REQUIRED_KEYS = ("path", "licence", "source", "commercial_use", "video_use", "accessed")
# A figure drawn by the caller: (actor, pose, expression, height in pixels) -> RGBA picture.
ActorDrawer = Callable[[Actor, str, str, int], Image.Image]


class PlateSource(Protocol):
    def image(self, plate: str) -> Image.Image: ...


class LicensedPlates:
    """Plate pictures from `assets/plates/`. A plate with no licence entry, with `video_use`
    false, or without the owner's approval of its exact bytes is refused (ADR 0011, item 7)."""

    def __init__(self, root: Path, approvals: frozenset[tuple[str, str]] = frozenset()) -> None:
        self.folder = root / PLATE_FOLDER
        self.approvals = approvals
        self.pictures: dict[str, Image.Image] = {}  # one check and one read for each plate
        record = self.folder / "LICENCES.toml"
        try:
            with record.open("rb") as handle:
                entries = tomllib.load(handle).get("file", [])
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise PlanError(f"cannot read {record}: {error}") from error
        self.entries = {entry.get("path"): entry for entry in entries}

    def image(self, plate: str) -> Image.Image:
        if plate not in self.pictures:
            self.pictures[plate] = self._checked(plate)
        return self.pictures[plate]

    def _checked(self, plate: str) -> Image.Image:
        name = f"{plate}.png"
        entry = self.entries.get(name)
        if entry is None:
            raise PlanError(f"plate {name} has no entry in {self.folder / 'LICENCES.toml'}")
        missing = [key for key in REQUIRED_KEYS if key not in entry]
        if missing:
            raise PlanError(f"plate {name}: its licence entry lacks {missing}")
        if entry["commercial_use"] is not True or entry["video_use"] is not True:
            raise PlanError(f"plate {name} is not cleared for commercial video use")
        path = self.folder / name
        if not path.is_file():
            raise PlanError(f"plate {name} is listed but the file is missing")
        digest = sha256(path.read_bytes()).hexdigest()
        if (f"{PLATE_FOLDER}/{name}", digest) not in self.approvals:
            raise PlanError(f"plate {name} has no owner approval for these bytes")
        with Image.open(path) as picture:
            return picture.convert("RGB")


def silhouette_actor(actor: Actor, pose: str, expression: str, height_px: int) -> Image.Image:
    """A flat dark figure: head, body and legs. It needs no rig (ADR 0011, item 3)."""
    width = max(2, round(height_px * 0.34))
    figure = Image.new("RGBA", (width, height_px), (0, 0, 0, 0))
    pen = ImageDraw.Draw(figure)
    ink = (12, 12, 16, 255)
    head = round(height_px * 0.14)
    pen.ellipse((width / 2 - head / 2, 0, width / 2 + head / 2, head), fill=ink)
    pen.rectangle((width * 0.15, head, width * 0.85, height_px * 0.62), fill=ink)
    pen.rectangle((width * 0.22, height_px * 0.62, width * 0.45, height_px), fill=ink)
    pen.rectangle((width * 0.55, height_px * 0.62, width * 0.78, height_px), fill=ink)
    return figure


def _crop_view(plate: Image.Image, view: tuple[float, float, float], size: tuple[int, int]):
    zoom, cx, cy = view
    width, height = plate.size
    box_w, box_h = width / zoom, height / zoom
    left, top = cx * width - box_w / 2, cy * height - box_h / 2
    return plate.resize(size, Image.Resampling.BICUBIC, box=(left, top, left + box_w, top + box_h))


def _effect(
    image: Image.Image, name: str, intensity: float, moment: Moment, t: float, rng: Random
) -> Image.Image:
    """Draws one effect. `phase` goes round once per moment, and every rate is a whole number
    of rounds, so the effect is the same at 0 and at the end."""
    width, height = image.size
    phase = 2 * math.pi * t / moment.seconds
    layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
    pen = ImageDraw.Draw(layer)
    if name == "dust":
        for _ in range(round(60 * intensity)):
            x, y, speed = rng.random(), rng.random(), rng.choice((1, 2))
            drift = 0.03 * math.sin(phase * speed + y * 6)
            radius = 1 + rng.random() * 2
            px, py = (x + drift) % 1 * width, (y + 0.02 * math.cos(phase * speed)) % 1 * height
            pen.ellipse(
                (px - radius, py - radius, px + radius, py + radius), fill=(255, 245, 220, 140)
            )
    elif name == "light_pool":
        pen.ellipse(
            (width * 0.25, height * 0.45, width * 0.75, height * 1.05), fill=(255, 235, 170, 70)
        )
        layer = layer.filter(ImageFilter.GaussianBlur(width / 40))
    elif name == "flicker":
        level = 0.5 + 0.5 * math.sin(phase * 7) * math.sin(phase * 3 + 1)
        pen.rectangle((0, 0, width, height), fill=(0, 0, 0, round(110 * intensity * level)))
    elif name == "rain":
        for _ in range(round(90 * intensity)):
            x, y = rng.random() * width, (rng.random() + t / moment.seconds * 3) % 1 * height
            pen.line((x, y, x - 6, y + 26), fill=(200, 215, 235, 120), width=1)
    elif name == "snow":
        for _ in range(round(140 * intensity)):
            x, y, fall = rng.random(), rng.random(), rng.choice((1, 2))
            px = (x + 0.015 * math.sin(phase * fall + y * 9)) % 1 * width
            py = (y + t / moment.seconds * fall) % 1 * height
            radius = 1.5 + rng.random() * 2.5
            pen.ellipse(
                (px - radius, py - radius, px + radius, py + radius), fill=(245, 248, 255, 190)
            )
    elif name == "smoke":
        for _ in range(round(8 * intensity)):
            x, y = rng.random(), rng.random()
            px = (x + 0.04 * math.sin(phase + y * 5)) % 1 * width
            py = (y - t / moment.seconds) % 1 * height
            pen.ellipse((px - 90, py - 60, px + 90, py + 60), fill=(190, 190, 190, 45))
        layer = layer.filter(ImageFilter.GaussianBlur(width / 60))
    elif name == "lamp_swing":
        shift = math.sin(phase * 2) * width * 0.05
        pen.ellipse(
            (width * 0.4 + shift, -height * 0.2, width * 0.6 + shift, height * 0.35),
            fill=(255, 225, 150, round(90 * intensity)),
        )
        layer = layer.filter(ImageFilter.GaussianBlur(width / 50))
    elif name == "shadow_cross":
        centre = (0.5 + 0.5 * math.sin(phase)) * width
        pen.rectangle(
            (centre - width * 0.08, 0, centre + width * 0.08, height),
            fill=(0, 0, 0, round(140 * intensity)),
        )
        layer = layer.filter(ImageFilter.GaussianBlur(width / 80))
    elif name == "vignette":
        for step in range(8):
            inset = step * width * 0.02
            pen.rectangle(
                (inset, inset, width - inset, height - inset),
                outline=(0, 0, 0, round(40 * intensity)),
                width=int(width * 0.03),
            )
        layer = layer.filter(ImageFilter.GaussianBlur(width / 30))
    return Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB")


def _shot_frame(
    moment: Moment,
    index: int,
    progress: float,
    t: float,
    size: tuple[int, int],
    plates: PlateSource,
    rules: MomentRules,
    draw_actor: ActorDrawer,
) -> Image.Image:
    shot = moment.shots[index]
    view = camera_view(
        shot.camera,
        progress,
        t,
        max_zoom=rules.max_zoom,
        zoom_travel=rules.zoom_travel,
        pan_travel=rules.pan_travel,
        drift_amplitude=rules.drift_amplitude,
        shake_amplitude=rules.shake_amplitude,
        shake_hz=rules.shake_hz,
        loop_s=moment.seconds if moment.loop else None,
    )
    frame = _crop_view(plates.image(shot.plate), view, size).convert("RGB")
    for number, effect in enumerate(moment.effects):
        # A new generator for each frame, seeded the same, so points do not jump between frames.
        rng = Random(f"{moment.moment_id}-{number}")
        frame = _effect(frame, effect.name, effect.intensity, moment, t, rng)
    zoom = view[0]
    for actor in moment.actors:
        state = actor_state(actor, t)
        if state is None:
            continue
        x, y, pose, expression = state
        height = round(size[1] * rules.actor_height * actor.scale * zoom)
        figure = draw_actor(actor, pose, expression, height)
        if actor.facing == "left":
            figure = figure.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        # The actor stands on the plate, so the camera moves it with the plate.
        px = (x - (view[1] - 0.5 / zoom)) * zoom * size[0]
        py = (y - (view[2] - 0.5 / zoom)) * zoom * size[1]
        frame.paste(figure, (round(px - figure.width / 2), round(py - figure.height)), figure)
    return frame


def render_moment_frame(
    moment: Moment,
    t: float,
    size: tuple[int, int],
    plates: PlateSource,
    rules: MomentRules,
    draw_actor: ActorDrawer = silhouette_actor,
) -> Image.Image:
    """The frame at `t` seconds, 0 up to the moment's length."""
    index, progress = shot_at(moment, t)
    frame = _shot_frame(moment, index, progress, t, size, plates, rules, draw_actor)
    shot = moment.shots[index]
    if index + 1 < len(moment.shots) and shot.transition in ("dissolve", "flash"):
        length = rules.dissolve_s if shot.transition == "dissolve" else rules.flash_s
        end = sum(item.seconds for item in moment.shots[: index + 1])
        if t > end - length:
            share = (t - (end - length)) / length
            following = _shot_frame(moment, index + 1, 0.0, t, size, plates, rules, draw_actor)
            if shot.transition == "dissolve":
                frame = Image.blend(frame, following, share)
            else:
                white = Image.new("RGB", size, (255, 255, 255))
                strength = 1 - abs(2 * share - 1)
                frame = Image.blend(following if share > 0.5 else frame, white, strength)
    return frame


def frame_difference(first: Image.Image, second: Image.Image) -> float:
    """The mean absolute difference per channel, 0 to 255."""
    return sum(ImageStat.Stat(ImageChops.difference(first, second)).mean) / 3


def loop_problem(
    moment: Moment,
    size: tuple[int, int],
    plates: PlateSource,
    rules: MomentRules,
    draw_actor: ActorDrawer = silhouette_actor,
) -> str | None:
    """None when the first and last frames match within the loop limit, else the reason."""
    first = render_moment_frame(moment, 0.0, size, plates, rules, draw_actor)
    last = render_moment_frame(moment, moment.seconds, size, plates, rules, draw_actor)
    difference = frame_difference(first, last)
    if difference > rules.loop_limit:
        return (
            f"moment {moment.moment_id} is a loop but its last frame differs from its first "
            f"by {difference:.2f}, above {rules.loop_limit:g}"
        )
    return None
