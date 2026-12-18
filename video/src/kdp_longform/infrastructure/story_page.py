"""Write the HyperFrames project for one story screen (ADR 0028).

The screen's own composer draws every fact, so the page cannot show a different one. This module
takes its pictures at the moments when something new is on screen, keeps only the pixels that
changed as one layer each, and writes `story-data.js`: where each layer goes, when it comes in and
how. Stacked on the background, the layers are the composer's picture again. The template adds the
motion: entrances, snow, warm light and the draining bar.
"""

import json
import shutil
from pathlib import Path
from random import Random

from PIL import Image, ImageChops

from kdp_longform.domain.art_motion import wave
from kdp_longform.domain.case_screen import CaseScreenPlan, screen_state_at
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.settings import ThemeSkin, VideoSettings

TEMPLATE = Path(__file__).parent / "templates" / "story"
STAGE = Path(__file__).parent / "templates" / "stage"
BAND_GAP_PX = 24  # empty rows between two parts that come in one after the other
SETTLE_STEP_S = 0.001
FLAKES = 70


def screen_events(plan: CaseScreenPlan, sharpen_s: float = 0.0) -> list[tuple[float, float, str]]:
    """(when something comes in, when it has fully arrived, how), first to last."""
    events = [(0.0, 0.0, "rise")]
    count = plan.appearing
    if count and plan.build_s:
        step = plan.build_s / count
        draw = min(step, plan.appear_s) if plan.appear_s else step
        kind = "wipe" if plan.kind == "board" and plan.clues else "pop"
        events += [(i * step, i * step + draw, kind) for i in range(count)]
    # A board after a puzzle sharpens its new item card. A last picture holds it sharp.
    if plan.kind == "board" and plan.highlight_new and plan.item_tags:
        events.append((sharpen_s, sharpen_s, "tick"))
    countdown_end = 0.0
    if plan.kind == "hint":
        countdown_end = plan.duration_s
    elif plan.kind in ("odd_one_out", "game"):
        countdown_end = plan.answer_at_s
        events.append((plan.answer_at_s, plan.answer_at_s, "pop"))
    second = 1
    while countdown_end - second > 0:
        at = countdown_end - second + SETTLE_STEP_S
        events.append((at, at, "tick"))
        second += 1
    return sorted(events)


def _changed(before: Image.Image, after: Image.Image) -> Image.Image:
    """An `L` mask of the pixels that differ."""
    difference = ImageChops.difference(before, after)
    red, green, blue = difference.split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue).point(
        lambda value: 255 if value else 0
    )


def _bands(mask: Image.Image) -> list[tuple[int, int, int, int]]:
    """The boxes of the changed parts, split where a run of rows holds nothing."""
    outer = mask.getbbox()
    if outer is None:
        return []
    left, top, right, bottom = outer
    rows = mask.crop(outer).resize((1, bottom - top), Image.Resampling.BOX)
    # A row with one changed pixel averages above 0 only in floating point, so test each row.
    filled = [
        mask.crop((left, top + i, right, top + i + 1)).getbbox() is not None
        for i in range(rows.height)
    ]
    boxes, start, empty = [], None, 0
    for index, used in enumerate([*filled, False]):
        if used:
            if start is None:
                start = index
            empty = 0
        elif start is not None:
            empty += 1
            if empty > BAND_GAP_PX or index == len(filled):
                band = (left, top + start, right, top + index - empty + 1)
                inner = mask.crop(band).getbbox()
                boxes.append(
                    (band[0] + inner[0], band[1] + inner[1], band[0] + inner[2], band[1] + inner[3])
                )
                start, empty = None, 0
    return boxes


def screen_layers(
    composer, plan: CaseScreenPlan, start_s: float, end_s: float
) -> tuple[Image.Image, list[dict]]:
    """The background and the layers that show between `start_s` and `end_s`. Each layer holds
    its picture, its corner, its time and its entrance."""
    background = composer._background.convert("RGB")
    shown = background
    layers: list[dict] = []
    for at, settled, entrance in screen_events(plan, composer.settings.art.card_sharpen_s):
        if at > end_s:
            break
        picture = composer.frame(settled, moving=False).convert("RGB")
        mask = _changed(shown, picture)
        if entrance == "rise" or entrance == "pop":
            boxes = _bands(mask)
        else:
            boxes = [box] if (box := mask.getbbox()) else []
        for order, box in enumerate(boxes):
            sprite = picture.crop(box).convert("RGBA")
            sprite.putalpha(mask.crop(box))
            delay = 0.12 * order if at == 0.0 else 0.0
            layers.append(
                {
                    "image": sprite,
                    "x": box[0],
                    "y": box[1],
                    "at": round(at + delay, 4),
                    "enter": entrance if at >= start_s else "none",
                }
            )
        shown = picture
    return background, layers


def write_story_project(
    project: Path,
    composer,
    plan: CaseScreenPlan,
    *,
    frames: int,
    first_frame: int = 0,
    settings: VideoSettings,
    theme: ThemeSkin,
    layout: ScreenLayout,
    gsap: Path,
    seed: int,
) -> None:
    """`index.html`, `story-data.js` and the layers. `composer` is the screen's Pillow composer."""
    if not Path(gsap).is_file():
        raise FileNotFoundError(f"GSAP is not installed: {gsap} is missing")
    assets = project / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    fps = settings.stage.fps
    start_s, total_s = first_frame / fps, frames / fps
    background, layers = screen_layers(composer, plan, start_s, start_s + total_s)
    background.save(assets / "background.png")
    for number, layer in enumerate(layers):
        layer.pop("image").save(assets / f"layer{number}.png")
        layer["file"] = f"layer{number}.png"

    times = [(first_frame + i) / fps for i in range(frames)]
    remaining = [screen_state_at(plan, t).remaining_s for t in times]
    low_s = settings.timer.low_time_s
    bar = layout.timer_bar
    badge_cover = None
    art = composer.art
    if art is not None and art.has_cover:
        art.drawn.clear()
        cover = Image.new("RGBA", background.size)
        art.paint_badge_cover(cover, layout.badge, 0.0)
        box = cover.getbbox()
        cover.crop(box).save(assets / "badge-cover.png")
        badge_cover = {
            "box": [box[0], box[1], box[2] - box[0], box[3] - box[1]],
            "bob": [
                round(wave(t, settings.art.badge_bob_px, settings.art.badge_bob_period_s), 3)
                for t in times
            ],
        }
    rng = Random(f"{seed}-{plan.kind}-{plan.subtitle}")
    flakes = [
        [
            round(rng.random(), 4),
            round(rng.random(), 4),
            round(1 + rng.random() * 2, 2),
            rng.choice((1, 2)),
        ]  # fmt: skip
        for _ in range(FLAKES)
    ]
    data = {
        "fps": fps,
        "total": round(total_s, 6),
        "start": round(start_s, 6),
        "screen": round(plan.duration_s, 6),  # the whole screen, of which this page is a part
        "layers": layers,
        "bar": {
            "box": [bar.x, bar.y, bar.w, bar.h],
            "back": theme.colors["bar_back"],
            "fill": theme.colors["bar_fill"],
            "low": theme.colors["bar_low"],
            "shares": [round(value / plan.duration_s, 5) for value in remaining],
            "lows": [plan.kind == "hint" and value <= low_s for value in remaining],
        },
        "badgeCover": badge_cover,
        "flakes": flakes,
        "flourish": plan.flourish,
        "accent": theme.colors["accent"],
    }
    (project / "story-data.js").write_text(
        "window.STORY_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8"
    )
    text = (TEMPLATE / "index.html").read_text(encoding="utf-8")
    text = text.replace("{{WIDTH}}", str(settings.stage.width))
    text = text.replace("{{HEIGHT}}", str(settings.stage.height))
    text = text.replace("{{DURATION}}", f"{round(total_s, 6):g}")
    (project / "index.html").write_text(text, encoding="utf-8")
    shutil.copyfile(TEMPLATE / "story.js", project / "story.js")
    shutil.copyfile(STAGE / "shared.js", project / "shared.js")
    shutil.copyfile(STAGE / "base.css", project / "base.css")
    shutil.copyfile(gsap, project / "gsap.min.js")
