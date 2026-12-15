"""Write the HyperFrames project for one clue scene (ADR 0024), replacing the Pillow composer.

The template in `templates/clue/` is the same for every clue scene. This module writes what
changes per scene: `clue-data.js` (the panel and text boxes with their fitted sizes, the badge
and the bar, and one state index per frame for the detective, each suspect card and the dog),
and the pictures themselves. The detective's states are drawn by the same rig code the Pillow
composer used (`figure_composer` through `CaseScenery.acting`), once per distinct state, and
every picture is in the page from the start, so showing a state is a display toggle on
`hf-seek` and never a load the capture could race. GSAP pushes the backdrop and brings the
panel's text and cards in; the rest is time-indexed, like the Pillow frames it replaces.
"""

import json
import shutil
from pathlib import Path

from PIL import Image, ImageOps

from kdp_longform.domain.acting import breath_lift, card_state, dog_state, face_picks, gesture_blend
from kdp_longform.domain.art_motion import wave
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.pose import Pose
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.clue_scene_composer import (
    CARD_H,
    CARD_W,
    COLUMN_W,
    MOTIF,
    PAD,
    PICTURE,
)
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.item_icons import ItemIcons
from kdp_longform.infrastructure.place_pin import place_pin
from kdp_longform.infrastructure.stage_text import LINE_SPACING, MIN_TEXT_SIZE, _rgb

TEMPLATE = Path(__file__).parent / "templates" / "clue"
STAGE = Path(__file__).parent / "templates" / "stage"


def _rgba(hex_color: str, alpha: int) -> str:
    red, green, blue = _rgb(hex_color)
    return f"rgba({red}, {green}, {blue}, {alpha / 255:.3f})"


def _fit_size(fonts: FontRegistry, font_id: str, text: str, start: int, max_width: float) -> int:
    """One line shrunk to its box, as `StagePainter._fit` does: by twos, never below 12."""
    size = start
    while size > 12:
        if fonts.load(font_id, size).getlength(text) <= max_width:
            return size
        size -= 2
    return 12


def _wrap_block(
    fonts: FontRegistry, font_id: str, text: str, start: int, box: Rect
) -> tuple[tuple[str, ...], int]:
    """The largest size at which the text fits `box`, as `StagePainter._wrap` with no label."""
    words = text.split() or [""]
    size = start
    while size >= MIN_TEXT_SIZE:
        font = fonts.load(font_id, size)
        lines = [words[0]]
        for word in words[1:]:
            trial = f"{lines[-1]} {word}"
            if font.getlength(trial) <= box.w:
                lines[-1] = trial
            else:
                lines.append(word)
        if len(lines) * size * LINE_SPACING <= box.h and all(
            font.getlength(line) <= box.w for line in lines
        ):
            return tuple(lines), size
        size -= 2
    raise PlanError(f"this text does not fit on screen: {text[:60]!r}")


def _badge_lines(
    fonts: FontRegistry, font_id: str, size: int, text: str, width: float
) -> list[str]:
    font = fonts.load(font_id, size)
    lines, current = [], ""
    for word in text.split(" "):
        trial = f"{current} {word}".strip()
        if font.getlength(trial) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def _detective_states(
    plan: CaseScreenPlan,
    scenery: CaseScenery,
    settings: VideoSettings,
    column: Rect,
    stage_height: int,
    frame_times: list[float],
    assets: Path,
) -> tuple[str, list[int]]:
    """The detective's pictures, one per distinct acting state, and the state of every frame."""
    pose = plan.pose
    assert pose is not None  # checked by the caller
    look = settings.case_look
    close = pose.crop == "close"
    height = round(stage_height * (look.close_height if close else look.figure_height))
    top = round(stage_height * (look.close_top if close else look.figure_top))
    outward = look.figure_outward_px
    left_side = pose.side == "left"
    rigged = scenery.look.detective is not None
    images: list[str] = []
    boxes: list[list[int]] = []
    by_key: dict[tuple, int] = {}
    frames: list[int] = []
    for seconds in frame_times:
        if rigged:
            blend = 1.0
            if pose.gesture != "stand":
                starts = plan.speaking[0] if plan.speaking else 0.0
                blend = gesture_blend(seconds, starts, look.gesture_s, look.motion_steps)
            talking = bool(plan.speaking) and plan.speaking[0] <= seconds < plan.speaking[1]
            picks = face_picks(seconds, talking, settings.character)
            key = (blend, tuple(sorted(picks.items())), breath_lift(seconds, settings.character))
        else:
            key = ()
            picks = {}
            blend = 1.0
        if key not in by_key:
            if rigged:
                figure = scenery.acting(
                    pose.expression,
                    pose.gesture,
                    height,
                    blend,
                    dict(picks),
                    key[2],
                )
            else:
                figure = scenery.figure(pose.expression, height)
            if pose.mirrored:
                figure = ImageOps.mirror(figure)
            x = column.x + (column.w - figure.width) / 2 + (-outward if left_side else outward)
            figure = figure.crop((0, 0, figure.width, stage_height - top))
            used = figure.getbbox()
            cropped = figure.crop(used)
            name = f"detective-{len(images)}.png"
            cropped.save(assets / name)
            images.append(name)
            boxes.append([round(x) + used[0], top + used[1], cropped.width, cropped.height])
            by_key[key] = len(images) - 1
        frames.append(by_key[key])
    html = "\n".join(
        _img(name, box, {"data-state": str(index)})
        for index, (name, box) in enumerate(zip(images, boxes, strict=True))
    )
    return html, frames


def _img(src: str, box: list[int], extra: dict[str, str] | None = None) -> str:
    attrs = "".join(f' {key}="{value}"' for key, value in (extra or {}).items())
    style = f"left:{box[0]}px;top:{box[1]}px;width:{box[2]}px;height:{box[3]}px"
    return f'<img{attrs} src="assets/{src}" alt="" style="{style}">'


def write_clue_project(
    project: Path,
    plan: CaseScreenPlan,
    *,
    frames: int,
    first_frame: int,
    settings: VideoSettings,
    theme: ThemeSkin,
    fonts: FontRegistry,
    scenery: CaseScenery,
    layout: ScreenLayout,
    badge_text: str,
    gsap: Path | None,
    cover: Path | None = None,
) -> None:
    """Write `index.html`, `clue-data.js` and the assets for frames `first_frame` onward."""
    if gsap is None or not Path(gsap).is_file():
        raise FileNotFoundError(
            f"GSAP is not installed: {gsap} is missing. Run the setup step in "
            "docs/ARCHITECTURE.md section 2.5 (HyperFrames setup)."
        )
    if plan.pose is None:
        raise PlanError("a clue scene needs the detective's pose")
    pose: Pose = plan.pose
    stage = settings.stage
    assets = project / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    scenery.backdrop((stage.width, stage.height)).save(assets / "backdrop.png")
    shutil.copyfile(fonts.path(theme.fonts["heading"]), assets / "heading.ttf")
    shutil.copyfile(fonts.path(theme.fonts["body"]), assets / "body.ttf")
    font_face = (
        '@font-face { font-family: HeadingFont; src: url("assets/heading.ttf"); }\n'
        '@font-face { font-family: BodyFont; src: url("assets/body.ttf"); }'
    )

    # The stage geometry of `ClueSceneComposer`: a detective column and the panel beside it.
    safe = settings.safe_zone.area(stage)
    floor = layout.badge.y - 12
    left_side = pose.side == "left"
    column_x = safe.x if left_side else safe.right - COLUMN_W
    column = Rect(column_x, safe.y, COLUMN_W, floor - safe.y)
    panel_x = column.right + 24 if left_side else safe.x
    panel_w = (safe.right - panel_x) if left_side else (column.x - 24 - panel_x)
    panel = Rect(panel_x, safe.y, panel_w, floor - safe.y)
    inside = Rect(panel.x + PAD, panel.y + 28, panel.w - 2 * PAD, panel.h - 56)

    heading_font = theme.fonts["heading"]
    body_font = theme.fonts["body"]
    lead_box = Rect(inside.x, inside.y + 128, inside.w, 180)
    lead_lines, lead_size = _wrap_block(fonts, heading_font, plan.lead, 54, lead_box)
    note_top = lead_box.y + len(lead_lines) * lead_size * LINE_SPACING + 36
    note_box = Rect(inside.x, note_top, inside.w, inside.bottom - CARD_H - 24 - note_top)
    note_lines, note_size = _wrap_block(fonts, body_font, plan.text, 36, note_box)
    title_box = Rect(inside.x, inside.y, inside.w, 60)
    subtitle_box = Rect(inside.x, inside.y + 66, inside.w, 36)

    frame_times = [(first_frame + index) / stage.fps for index in range(frames)]
    total_s = frames / stage.fps
    first_s = first_frame / stage.fps

    # The subjects: one card per name of the clue, as the Pillow composer draws them.
    icons = ItemIcons()
    tags = iter(plan.item_tags)
    card_top = inside.bottom - CARD_H
    subjects: list[dict] = []
    subject_html: list[str] = []
    for index, (slot, name) in enumerate(plan.subjects):
        x = inside.x + index * (CARD_W + 24)
        picture_box = [round(x + (CARD_W - PICTURE) / 2), round(card_top), PICTURE, PICTURE]
        label_size = _fit_size(fonts, heading_font, name, 34, CARD_W)
        entry: dict = {
            "box": [round(x), round(card_top), CARD_W, CARD_H],
            "label": {
                "box": [round(x), round(card_top + PICTURE + 12), CARD_W, 44],
                "size": label_size,
                "color": theme.colors["text"],
                "text": name,
            },
        }
        if slot == "suspect":
            by_state: dict[str, str] = {}
            state_frames: list[str] = []
            for seconds in frame_times:
                state = card_state(
                    seconds, index, settings.case_look.card_stagger_s, False, settings.character
                )
                if state not in by_state:
                    filename = f"portrait-{index}-{state}.png"
                    scenery.portrait(name, PICTURE, state).save(assets / filename)
                    by_state[state] = filename
                state_frames.append(state)
            entry["frames"] = state_frames
            pictures = "\n".join(
                _img(filename, picture_box, {"class": "subject-picture", "data-state": state})
                for state, filename in sorted(by_state.items())
            )
        else:
            mask = (
                icons.mask(next(tags, "plain"), PICTURE) if slot == "item" else place_pin(PICTURE)
            )
            filename = f"subject-{index}.png"
            tinted = Image.new("RGBA", (PICTURE, PICTURE), (*_rgb(theme.colors["accent"]), 255))
            tinted.putalpha(mask)
            tinted.save(assets / filename)
            pictures = _img(filename, picture_box, {"class": "subject-picture", "data-state": ""})
        label = entry["label"]
        label_box = label["box"]
        label_html = (
            f'<div class="subject-label heading" style="left:{label_box[0]}px;top:{label_box[1]}px;'
            f'width:{label_box[2]}px;font-size:{label_size}px;color:{label["color"]}">{name}</div>'
        )
        subject_html.append(
            f'<div class="subject" data-subject="{index}">\n{pictures}\n{label_html}\n</div>'
        )
        subjects.append(entry)

    detective_html, detective_frames = _detective_states(
        plan, scenery, settings, column, stage.height, frame_times, assets
    )

    dog: dict = {"frames": None}
    dog_html = ""
    if plan.motif:
        dog_box = [round(panel.right - PAD - MOTIF), round(panel.bottom - MOTIF - 12), MOTIF, MOTIF]
        by_state = {}
        dog_frames = []
        for seconds in frame_times:
            state = dog_state(
                seconds,
                settings.case_look.wag_period_s,
                settings.case_look.motion_steps,
                settings.character,
            )
            if state not in by_state:
                picture = scenery.motif(MOTIF, state)
                if picture is not None:
                    filename = f"dog-{state}.png"
                    picture.save(assets / filename)
                    by_state[state] = filename
            dog_frames.append(state)
        if by_state:
            dog = {"frames": dog_frames}
            dog_html = "\n".join(
                _img(filename, dog_box, {"data-state": state})
                for state, filename in sorted(by_state.items())
            )

    # The badge, as `StagePainter._draw_badge` fits it, with the bobbing cover when there is one.
    badge_box = layout.badge
    cover_data = None
    text_left = badge_box.x + 16
    if cover is not None and Path(cover).is_file():
        shutil.copyfile(cover, assets / "cover.png")
        with Image.open(cover) as cover_image:
            thumb_w = round(settings.art.badge_height * cover_image.width / cover_image.height)
        thumb_h = settings.art.badge_height
        thumb_x = round(badge_box.x + (badge_box.h - thumb_h) / 2)
        thumb_y = round(badge_box.y + (badge_box.h - thumb_h) / 2)
        text_left = thumb_x + thumb_w + 16
        cover_data = {
            "box": [thumb_x, thumb_y, thumb_w, thumb_h],
            "opacity": settings.art.badge_opacity,
            "wave": [
                round(wave(seconds, settings.art.badge_bob_px, settings.art.badge_bob_period_s), 2)
                for seconds in frame_times
            ],
        }
    badge_width = badge_box.right - 16 - text_left
    badge_size = 26
    while True:
        badge_lines = _badge_lines(fonts, body_font, badge_size, badge_text, badge_width)
        if len(badge_lines) * (badge_size + 6) <= badge_box.h or badge_size <= 16:
            break
        badge_size -= 2
    badge_step = badge_size + 6
    badge_top = round(badge_box.y + (badge_box.h - badge_step * len(badge_lines)) / 2)
    badge = {
        "box": [round(badge_box.x), round(badge_box.y), round(badge_box.w), round(badge_box.h)],
        "background": _rgba(theme.colors["panel"], settings.case_look.panel_alpha),
        "edge": theme.colors["accent"],
        "text": "\n".join(badge_lines),
        "textBox": [round(text_left), badge_top, round(badge_width), badge_step * len(badge_lines)],
        "size": badge_size,
        "lineHeight": round(badge_step / badge_size, 4),
        "color": theme.colors["text_dim"],
        "cover": cover_data,
    }

    def zoom_at(seconds: float) -> float:
        progress = min(1.0, max(0.0, seconds / plan.duration_s)) if plan.duration_s > 0 else 1.0
        return 1.0 + settings.case_look.scene_zoom * progress

    camera: dict = {
        "push": False,
        "start": 0.0,
        "end": 0.0,
        "zoomFrom": 1.0,
        "zoomTo": 1.0,
        "staticScale": 0.0,
        "ease": "none",
    }
    if frames == 1:
        camera["staticScale"] = round(zoom_at(first_s), 6)
    elif total_s > 0:
        end_local = min(total_s, max(0.0, plan.duration_s - first_s))
        camera.update(
            push=True,
            start=0.0,
            end=round(end_local, 6),
            zoomFrom=round(zoom_at(first_s), 6),
            zoomTo=round(zoom_at(first_s + end_local), 6),
        )
    bar = layout.timer_bar
    shares = [
        round(max(0.0, plan.duration_s - seconds) / plan.duration_s, 6)
        if plan.duration_s > 0
        else 0.0
        for seconds in frame_times
    ]
    data = {
        "fps": stage.fps,
        "frames": frames,
        "total": round(total_s, 6),
        "enter": first_frame == 0 and frames > 1,
        "camera": camera,
        "panel": {
            "box": [round(panel.x), round(panel.y), round(panel.w), round(panel.h)],
            "background": _rgba(theme.colors["panel"], settings.case_look.panel_alpha),
        },
        "title": {
            "box": [round(title_box.x), round(title_box.y), round(title_box.w), round(title_box.h)],
            "text": plan.title,
            "size": _fit_size(fonts, heading_font, plan.title, 52, title_box.w),
            "lineHeight": LINE_SPACING,
            "color": theme.colors["accent"],
        },
        "subtitle": {
            "box": [
                round(subtitle_box.x),
                round(subtitle_box.y),
                round(subtitle_box.w),
                round(subtitle_box.h),
            ],
            "text": plan.subtitle,
            "size": _fit_size(fonts, body_font, plan.subtitle, 28, subtitle_box.w),
            "lineHeight": LINE_SPACING,
            "color": theme.colors["text_dim"],
        },
        "lead": {
            "box": [round(lead_box.x), round(lead_box.y), round(lead_box.w), round(lead_box.h)],
            "text": "\n".join(lead_lines),
            "size": lead_size,
            "lineHeight": LINE_SPACING,
            "color": theme.colors["text"],
        },
        "note": {
            "box": [round(note_box.x), round(note_box.y), round(note_box.w), round(note_box.h)],
            "text": "\n".join(note_lines),
            "size": note_size,
            "lineHeight": LINE_SPACING,
            "color": theme.colors["text_dim"],
        },
        "subjects": subjects,
        "detective": {"frames": detective_frames},
        "dog": dog,
        "badge": badge,
        "bar": {
            "box": [round(bar.x), round(bar.y), round(bar.w), round(bar.h)],
            "back": theme.colors["bar_back"],
            "fill": theme.colors["bar_fill"],
            "shares": shares,
        },
    }
    (project / "clue-data.js").write_text(
        "window.CLUE_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8"
    )
    text = (TEMPLATE / "index.html").read_text(encoding="utf-8")
    text = text.replace("{{WIDTH}}", str(stage.width))
    text = text.replace("{{HEIGHT}}", str(stage.height))
    text = text.replace("{{DURATION}}", f"{round(total_s, 6):g}")
    text = text.replace("{{FONTS}}", font_face)
    text = text.replace("{{SUBJECTS}}", "\n".join(subject_html))
    text = text.replace("{{DETECTIVE_IMGS}}", detective_html)
    text = text.replace("{{DOG_IMGS}}", dog_html)
    (project / "index.html").write_text(text, encoding="utf-8")
    shutil.copyfile(TEMPLATE / "clue.js", project / "clue.js")
    shutil.copyfile(STAGE / "shared.js", project / "shared.js")
    shutil.copyfile(STAGE / "base.css", project / "base.css")
    shutil.copyfile(gsap, project / "gsap.min.js")
