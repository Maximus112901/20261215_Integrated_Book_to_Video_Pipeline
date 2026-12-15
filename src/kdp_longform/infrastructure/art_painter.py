"""Draws book art onto frames: hook backdrop, round vignette, bumper strip, cover badge, large
cover (ADR 0010). Every picture position is a pure function of time. Each paste is recorded in
`drawn`, so a test can check that it stays in its layout box."""

import math
from dataclasses import dataclass

from PIL import Image, ImageDraw

from kdp_longform.domain.art import ArtSet
from kdp_longform.domain.art_motion import fade_window, mix_color, pulse_amount, ramp, wave
from kdp_longform.domain.camera import clamp_rect
from kdp_longform.domain.settings import Rect, VideoSettings

RESAMPLE = Image.Resampling.BICUBIC
MASK_SUPERSAMPLE = 4  # rounded corners are drawn large and shrunk, so their edge is smooth


@dataclass(frozen=True)
class DrawnArt:
    name: str
    box: Rect  # stage pixels
    allowed: Rect  # the layout box it belongs to


def _int_box(box: Rect) -> tuple[int, int]:
    return round(box.x), round(box.y)


class ArtPainter:
    def __init__(self, art: ArtSet, settings: VideoSettings, scene_index: int) -> None:
        self._settings = settings.art
        self._stage = settings.stage
        self._scene_ref = art.scene(scene_index)
        self._cover_ref = art.cover
        self._scene: Image.Image | None = None
        self._small: Image.Image | None = None
        self._thumb: Image.Image | None = None
        self._front: Image.Image | None = None
        self._masks: dict[tuple, Image.Image] = {}
        self._covers: dict[int, Image.Image] = {}
        self.drawn: list[DrawnArt] = []

    @property
    def has_scene(self) -> bool:
        return self._scene_ref is not None

    @property
    def has_cover(self) -> bool:
        return self._cover_ref is not None

    # ----- pictures -----

    def _scene_rgb(self) -> Image.Image:
        if self._scene is None:
            assert self._scene_ref is not None
            with Image.open(self._scene_ref.path) as handle:
                self._scene = handle.convert("RGB")
        return self._scene

    def _scene_small(self) -> Image.Image:
        """Half size, for the small windows: resizing the full raster to 232 px wastes time."""
        if self._small is None:
            self._small = self._scene_rgb().reduce(2)
        return self._small

    def _front_rgb(self) -> Image.Image:
        """The front panel of the cover: the right part of the wrap-around PDF."""
        if self._front is None:
            assert self._cover_ref is not None
            with Image.open(self._cover_ref.path) as handle:
                whole = handle.convert("RGB")
            width, height = whole.size
            front = min(width, round(height * self._settings.cover_front_aspect))
            self._front = whole.crop((width - front, 0, width, height))
        return self._front

    def _mask(self, size: tuple[int, int], radius: int) -> Image.Image:
        key = (size, radius)
        if key not in self._masks:
            big = Image.new("L", (size[0] * MASK_SUPERSAMPLE, size[1] * MASK_SUPERSAMPLE), 0)
            ImageDraw.Draw(big).rounded_rectangle(
                (0, 0, big.width - 1, big.height - 1), radius * MASK_SUPERSAMPLE, fill=255
            )
            self._masks[key] = big.resize(size, Image.Resampling.LANCZOS)
        return self._masks[key]

    def scene_view(
        self,
        size: tuple[int, int],
        zoom: float,
        focus: tuple[float, float],
        shift_px: tuple[float, float] = (0.0, 0.0),
        small: bool = False,
    ) -> Image.Image:
        """The scene cropped to fill `size`. `shift_px` moves the box in output pixels."""
        scene = self._scene_small() if small else self._scene_rgb()
        width, height = scene.size
        zoom = max(1.0, zoom)
        per_pixel = min(width / size[0], height / size[1]) / zoom
        box = clamp_rect(
            focus[0] * width + shift_px[0] * per_pixel,
            focus[1] * height + shift_px[1] * per_pixel,
            zoom,
            width,
            height,
            size[0],
            size[1],
            max_zoom=zoom,
        )
        return scene.resize(size, RESAMPLE, box=(box.x, box.y, box.right, box.bottom))

    def _record(self, name: str, box: Rect, allowed: Rect) -> None:
        self.drawn.append(DrawnArt(name, box, allowed))

    # ----- screens -----

    def hook_frame(self, t: float, duration_s: float, pull_out: bool = False) -> Image.Image:
        """The whole stage filled by the scene. It pushes in slowly, or with `pull_out` (the
        closing screen) it starts close and pulls back to the whole scene."""
        art = self._settings
        track = (
            ramp(art.outro_zoom_start, 1.0, duration_s)
            if pull_out
            else ramp(1.0, art.hook_zoom_end, duration_s)
        )
        zoom = track.value_at(t)
        return self.scene_view((self._stage.width, self._stage.height), zoom, art.hook_focus)

    def paint_vignette(
        self,
        image: Image.Image,
        box: Rect,
        t: float,
        frame_color: tuple[int, int, int],
        hide_at_s: float | None,
        pulses: tuple[float, ...] = (),
    ) -> None:
        """A rounded window of the scene on the round's side panel. It fades in at the start and
        out before `hide_at_s`, when the panel needs the room for the clue. At each time in
        `pulses` (a found word) it zooms a little and its frame thickens and brightens."""
        art = self._settings
        opacity = fade_window(t, art.fade_s, hide_at_s, art.fade_s)
        if opacity <= 0:
            return
        cycle = 0.5 - 0.5 * math.cos(2 * math.pi * t / art.drift_period_s)
        pulse = pulse_amount(t, pulses, art.pulse_s)
        zoom = 1.0 + (art.vignette_zoom_end - 1.0) * cycle + art.pulse_zoom * pulse
        size = (round(box.w), round(box.h))
        view = self.scene_view(size, zoom, art.vignette_focus, small=True)
        bright = mix_color(frame_color, (255, 255, 255), 0.6 * pulse)
        # The frame grows inwards, so a pulse never leaves the window.
        ImageDraw.Draw(view).rounded_rectangle(
            (0, 0, size[0] - 1, size[1] - 1),
            art.vignette_radius,
            outline=bright,
            width=art.vignette_frame_px + round(art.pulse_frame_px * pulse),
        )
        mask = self._mask(size, art.vignette_radius)
        if opacity < 1:
            mask = mask.point(lambda value: round(value * opacity))
        image.paste(view, _int_box(box), mask)
        self._record("vignette", box, box)

    def paint_strip(self, image: Image.Image, box: Rect, t: float) -> None:
        """A wide slice of the scene slides in from the right inside `box`, then drifts. The
        window stays where it is, so the strip never leaves the safe zone."""
        art = self._settings
        size = (round(box.w), round(box.h))
        offset = ramp(1.0, 0.0, art.strip_slide_s).value_at(t) * size[0]
        drift = wave(t, art.strip_drift_px, art.drift_period_s)
        view = self.scene_view(
            size, art.strip_zoom, art.vignette_focus, (drift, 0.0), small=size[0] <= 1200
        )
        mask = self._mask(size, art.vignette_radius)
        window = image.crop((*_int_box(box), round(box.x) + size[0], round(box.y) + size[1]))
        # The rounded corners travel with the picture, and the window clips whatever leaves it.
        window.paste(view, (round(offset), 0), mask)
        image.paste(window, _int_box(box))
        self._record("strip", box, box)

    def thumb_size(self, height: int) -> tuple[int, int]:
        front = self._front_rgb()
        return round(height * front.width / front.height), height

    def paint_badge_cover(self, image: Image.Image, box: Rect, t: float) -> None:
        """The cover thumbnail at the left of the badge box, bobbing gently. Its travel stays
        inside the box (config.py checks badge_height + 2 x bob)."""
        art = self._settings
        width, height = self.thumb_size(art.badge_height)
        if self._thumb is None or self._thumb.size != (width, height):
            self._thumb = self._front_rgb().resize((width, height), RESAMPLE)
        thumb = self._thumb
        bob = wave(t, art.badge_bob_px, art.badge_bob_period_s)
        left = box.x + (box.h - height) / 2
        top = box.y + (box.h - height) / 2 + bob
        mask = self._mask((width, height), 6)
        if art.badge_opacity < 1:
            mask = mask.point(lambda value: round(value * art.badge_opacity))
        image.paste(thumb, (round(left), round(top)), mask)
        self._record("badge_cover", Rect(round(left), round(top), width, height), box)

    def paint_cover(self, image: Image.Image, box: Rect, t: float) -> None:
        """The large cover, centred in `box`, tilting slowly. `box` holds the largest tilt."""
        art = self._settings
        base = self._large_cover(art.cover_height)
        angle = wave(t, art.cover_tilt_deg, art.cover_tilt_period_s)
        turned = base.rotate(angle, resample=RESAMPLE, expand=True)
        left = box.x + (box.w - turned.width) / 2
        top = box.y + (box.h - turned.height) / 2
        image.paste(turned, (round(left), round(top)), turned)
        self._record("cover", Rect(round(left), round(top), turned.width, turned.height), box)

    def large_cover_size(self) -> tuple[int, int]:
        return self.thumb_size(self._settings.cover_height)

    def _large_cover(self, height: int) -> Image.Image:
        if height not in self._covers:
            size = self.thumb_size(height)
            cover = self._front_rgb().resize(size, RESAMPLE).convert("RGBA")
            cover.putalpha(self._mask(size, 14))
            self._covers[height] = cover
        return self._covers[height]
