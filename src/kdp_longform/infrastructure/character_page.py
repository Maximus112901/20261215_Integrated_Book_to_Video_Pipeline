"""Write the HyperFrames project for one character scene on the cold open engine (ADR 0024).

The template in `templates/scene/` is the same for every scene. This module writes what changes
per scene: `scene-data.js` (the pose of every rig part per frame, the walk offset, the dog's
states, the card and motif boxes, and the camera, light, dust and flash values), the part files,
and copies of the shared stage library and of `gsap.min.js` from the pinned install. Python
computes every pose (`domain/character_scene.py`); GSAP moves the camera, the light, the dust
and the card, and the pose is played on `hf-seek`, as before (ADR 0011).
"""

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import ImageFont

from kdp_longform.domain.acting import dog_state
from kdp_longform.domain.character import Character
from kdp_longform.domain.character_scene import (
    CharacterScenePlan,
    entrance_offset,
    foreground_placement,
    scene_frame,
    scene_placement,
)
from kdp_longform.domain.connector import Connector
from kdp_longform.domain.settings import CharacterSettings, Rect, StageSettings

TEMPLATE = Path(__file__).parent / "templates" / "scene"
STAGE = Path(__file__).parent / "templates" / "stage"
CARD_FONT_PX = 72  # the title card's size, as built for ADR 0011
CARD_PAD_X = 44  # padding each side of the card, in the template's CSS
CARD_PAD_Y = 36  # padding above and below the card text


@dataclass(frozen=True)
class SceneLook:
    """What a themed case adds to a character scene: its backdrop and, in the opening, a title."""

    backdrop: str = ""  # a PNG
    title: str = ""
    font: str = ""  # the font file of the title
    card_back: str = ""
    card_ink: str = ""
    card_edge: str = ""
    motif: str = ""  # PNG of the case's recurring character, beside the title card
    dog_states: dict[str, str] = field(default_factory=dict)  # `acting.dog_key` -> PNG
    wag_period_s: float = 1.0
    motion_steps: int = 1
    # Shares of the stage height. 0 keeps the whole figure inside the safe area.
    figure_height: float = 0.0
    figure_top: float = 0.0


def _zoom_at(seconds: float, plan: CharacterScenePlan, zoom_end: float) -> float:
    """The camera scale at `seconds` into the scene: a GSAP `power1.inOut` push over the plan."""
    if plan.duration_s <= 0:
        return 1.0
    progress = min(1.0, max(0.0, seconds / plan.duration_s))
    eased = 2 * progress * progress if progress < 0.5 else 1 - ((-2 * progress + 2) ** 2) / 2
    return 1.0 + (zoom_end - 1.0) * eased


def _quad_out(progress: float) -> float:
    """GSAP `power1.out`, replicated so a still page can stand where the video stands."""
    return 1 - (1 - progress) ** 2


def _cubic_out(progress: float) -> float:
    """GSAP `power2.out`."""
    return 1 - (1 - progress) ** 3


def _cubic_in(progress: float) -> float:
    """GSAP `power2.in`."""
    return progress**3


def _light_opacity(seconds: float, start: float, end: float) -> float:
    """The light pool's opacity at `seconds`: in over 0.2 s, out over the last 0.5 s (shared.js)."""
    if seconds < start or seconds > end:
        return 0.0
    if seconds < start + 0.2:
        return _cubic_out((seconds - start) / 0.2)
    if seconds > end - 0.5:
        return 1 - _cubic_in((seconds - (end - 0.5)) / 0.5)
    return 1.0


def _mote_windows(rng: np.random.Generator, window_s: float, area: Rect) -> list[dict]:
    """Dust motes over `window_s` seconds, from the seeded generator: same seed, same motes."""
    motes = []
    inset = 120.0
    for _ in range(18):
        start = round(0.25 + float(rng.uniform(0, 0.3)), 4)
        duration = round(min(window_s - start - 0.5, window_s * float(rng.uniform(0.5, 0.9))), 4)
        if duration <= 0.6:
            continue
        motes.append(
            {
                "x": round(float(rng.uniform(area.x + inset, area.right - inset)), 1),
                "y": round(float(rng.uniform(area.y + inset, area.bottom - inset)), 1),
                "size": round(float(rng.uniform(2.5, 6.5)), 1),
                "dx": round(float(rng.uniform(-40, 40)), 1),
                "dy": round(float(rng.uniform(-14, 22)), 1),
                "start": start,
                "duration": duration,
            }
        )
    return motes


def _mote_at(mote: dict, seconds: float) -> dict | None:
    """Where a mote stands at `seconds`, with the opacity its fades (scene.js) give it there."""
    start, duration = mote["start"], mote["duration"]
    if seconds < start or seconds > start + duration:
        return None
    fade = min(0.5, duration / 3)
    eased = _quad_out((seconds - start) / duration)
    if seconds < start + fade:
        opacity = 0.8 * _quad_out((seconds - start) / fade)
    elif seconds > start + duration - fade:
        opacity = 0.8 * (1 - _cubic_in((seconds - (start + duration - fade)) / fade))
    else:
        opacity = 0.8
    return {
        "x": round(mote["x"] + mote["dx"] * eased, 1),
        "y": round(mote["y"] + mote["dy"] * eased, 1),
        "size": mote["size"],
        "opacity": round(opacity, 4),
    }


def _card_height(title: str, font_path: str, width: int) -> int:
    """The card's height in pixels: its padding plus the title's wrapped lines at 72 px."""
    lines = 1
    if font_path and Path(font_path).is_file():
        font = ImageFont.truetype(font_path, CARD_FONT_PX)
        words = title.split()
        used = 0.0
        for word in words:
            word_w = font.getlength(word)
            extra = word_w if used == 0 else font.getlength(" ") + word_w
            if used + extra > width - 2 * CARD_PAD_X and used > 0:
                lines += 1
                used = word_w
            else:
                used += extra
    return round(2 * CARD_PAD_Y + lines * CARD_FONT_PX * 1.2)


def write_scene_project(
    project: Path,
    character: Character,
    parts_root: Path,
    settings: CharacterSettings,
    stage: StageSettings,
    safe_area: Rect,
    background: str,
    plan: CharacterScenePlan,
    frame_count: int,
    first_frame: int = 0,
    look: SceneLook | None = None,
    connector: Connector | None = None,
    gsap: Path | None = None,
) -> None:
    """Write `index.html`, `scene-data.js` and the assets. `frame_count` is the page's frame count.

    `first_frame` starts the page later in the scene. A one-frame still uses it to draw one pose,
    pushed in as the video shows it at that moment. `gsap` is `gsap.min.js` of the pinned install.
    """
    if gsap is None or not Path(gsap).is_file():
        raise FileNotFoundError(
            f"GSAP is not installed: {gsap} is missing. Run the setup step in "
            "docs/ARCHITECTURE.md section 2.5 (HyperFrames setup)."
        )
    parts = sorted(character.parts, key=lambda part: (part.z, part.name))
    assets = project / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for part in parts:
        shutil.copyfile(parts_root / part.path, assets / f"{part.name}.svg")
    # (picture, the part it moves with). The connector lies just below its part.
    layers = [(part.name, part.name) for part in parts]
    view_x, view_y, view_w, view_h = character.viewbox
    if connector:
        shape = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_x:g} {view_y:g} '
            f'{view_w:g} {view_h:g}"><path d="{connector.path_data()}" '
            f'fill="{connector.fill}"/></svg>'
        )
        (assets / "neck-connector.svg").write_text(shape, encoding="utf-8")
        at = [name for name, _moves_with in layers].index(connector.under)
        layers.insert(at, ("neck-connector", connector.under))
    area = safe_area
    if plan.side:  # the detective stands in one half of the stage
        half = safe_area.w / 2
        x = safe_area.x if plan.side == "left" else safe_area.x + half
        area = Rect(x, safe_area.y, half, safe_area.h)
    if look is not None and look.figure_height:
        scale, left, top = foreground_placement(
            character.viewbox,
            area,
            stage.height * look.figure_height,
            stage.height * look.figure_top,
        )
    else:
        scale, left, top = scene_placement(character.viewbox, area, settings.safe_area_share)
    card_font = ""
    if look is not None:
        if look.backdrop:
            shutil.copyfile(look.backdrop, assets / "backdrop.png")
            background = 'url("assets/backdrop.png") center / cover'
        if look.title and look.font:
            shutil.copyfile(look.font, assets / "card.ttf")
            card_font = '@font-face { font-family: CardFont; src: url("assets/card.ttf"); }'
        if look.motif:
            shutil.copyfile(look.motif, assets / "motif.png")
        for state, picture in look.dog_states.items():
            shutil.copyfile(picture, assets / f"dog-{state}.png")
    frames = []
    for index in range(frame_count):
        seconds = (first_frame + index) / stage.fps
        is_speaking = plan.speaking is not None and plan.speaking[0] <= seconds < plan.speaking[1]
        frame = scene_frame(character, seconds, is_speaking, settings)
        frames.append(
            {
                "s": [i for i, (_name, part) in enumerate(layers) if part in frame.shown],
                "m": [
                    [round(value, 5) for value in frame.transforms[part]] for _name, part in layers
                ],
            }
        )
    walk = [
        round(entrance_offset(plan, (first_frame + i) / stage.fps, stage.width), 2)
        for i in range(frame_count)
    ]
    dog_frames = []
    if look is not None and look.dog_states:
        dog_frames = [
            dog_state((first_frame + i) / stage.fps, look.wag_period_s, look.motion_steps, settings)
            for i in range(frame_count)
        ]
    titled = look is not None and look.title != ""
    card_w = round(safe_area.w * 0.44)
    # The card stands on the side the detective does not.
    card_x = stage.width - safe_area.x - card_w if plan.side == "left" else round(safe_area.x)
    card = {
        "text": look.title if titled else "",
        "box": [
            card_x,
            round(safe_area.y + safe_area.h * 0.3),
            card_w,
            _card_height(look.title, look.font, card_w) if titled else 0,
        ]
        if titled
        else None,
        "background": look.card_back if titled else "",
        "color": look.card_ink if titled else "",
        "edge": look.card_edge if titled else "",
    }
    motif_shown = look is not None and (look.motif != "" or len(look.dog_states) > 0)
    motif_x = stage.width - safe_area.x - 260 if plan.side == "left" else round(safe_area.x)
    motif = {
        "box": [motif_x, round(stage.height - safe_area.x - 260), 260, 260]
        if motif_shown
        else None,
    }
    # Every dog state is in the page from the start, so showing one is a display toggle and
    # never a load the capture could race. With no dog states, the still motif shows.
    if look is not None and look.dog_states:
        motif_images = "\n".join(
            f'<img data-state="{state}" src="assets/dog-{state}.png" alt="">'
            for state in sorted(look.dog_states)
        )
    elif look is not None and look.motif:
        motif_images = '<img data-state="" src="assets/motif.png" alt="">'
    else:
        motif_images = ""
    total_s = frame_count / stage.fps
    first_s = first_frame / stage.fps
    camera: dict = {
        "push": False,
        "start": 0.0,
        "end": 0.0,
        "zoomFrom": 1.0,
        "zoomTo": 1.0,
        "staticScale": 0.0,
        "ease": "power1.inOut",
    }
    if frame_count == 1:
        camera["staticScale"] = round(_zoom_at(first_s, plan, settings.camera_zoom), 6)
    elif total_s > 0:
        end_local = min(total_s, max(0.0, plan.duration_s - first_s))
        camera.update(
            push=True,
            start=0.0,
            end=round(end_local, 6),
            zoomFrom=round(_zoom_at(first_s, plan, settings.camera_zoom), 6),
            zoomTo=round(_zoom_at(first_s + end_local, plan, settings.camera_zoom), 6),
        )
    lights: list[dict] = []
    dust: list[dict] = []
    flash = 0.0
    centre_x = left + (view_x + view_w / 2) * scale
    centre_y = top + (view_y + view_h / 2) * scale
    if frame_count == 1:
        # A still shows what the video shows at its moment: the light and the dust stand there.
        if plan.duration_s >= 1.0:
            start_s, end_s = 0.3, plan.duration_s - 0.25
            opacity = _light_opacity(first_s, start_s, end_s)
            if opacity > 0:
                lights = [
                    {
                        "x": round(centre_x, 1),
                        "y": round(centre_y, 1),
                        "radius": round(view_h * scale * 0.42, 1),
                        "intensity": 0.22,
                        "at": round(opacity, 4),
                    }
                ]
            rng = np.random.default_rng(settings.seed)
            for mote in _mote_windows(rng, plan.duration_s, safe_area):
                standing = _mote_at(mote, first_s)
                if standing is not None:
                    dust.append(standing)
    elif total_s >= 1.0:
        lights = [
            {
                "x": round(centre_x, 1),
                "y": round(centre_y, 1),
                "radius": round(view_h * scale * 0.42, 1),
                "start": 0.3 if first_frame == 0 else 0.05,
                "end": round(total_s - 0.25, 6),
                "intensity": 0.22,
            }
        ]
        rng = np.random.default_rng(settings.seed)
        dust = _mote_windows(rng, total_s, safe_area)
    if total_s >= 2.0:
        flash = 0.35
    data = {
        "fps": stage.fps,
        "total": round(total_s, 6),
        "frames": frames,
        "walk": walk,
        "dogFrames": dog_frames if dog_frames else None,
        "character": {
            "left": round(left, 3),
            "top": round(top, 3),
            "scale": round(scale, 6),
            "viewWidth": round(view_w),
            "viewHeight": round(view_h),
        },
        "card": card,
        "motif": motif,
        "background": background,
        "camera": camera,
        "lights": lights,
        "dust": dust,
        "flash": flash,
    }
    (project / "scene-data.js").write_text(
        "window.SCENE_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n", encoding="utf-8"
    )
    text = (TEMPLATE / "index.html").read_text(encoding="utf-8")
    text = text.replace("{{WIDTH}}", str(stage.width))
    text = text.replace("{{HEIGHT}}", str(stage.height))
    text = text.replace("{{DURATION}}", f"{round(total_s, 6):g}")
    text = text.replace("{{CARD_FONT}}", card_font)
    images = "\n".join(f'<img src="assets/{name}.svg" alt="">' for name, _part in layers)
    text = text.replace("{{PARTS}}", images)
    text = text.replace("{{MOTIF_IMGS}}", motif_images)
    (project / "index.html").write_text(text, encoding="utf-8")
    shutil.copyfile(TEMPLATE / "scene.js", project / "scene.js")
    shutil.copyfile(STAGE / "shared.js", project / "shared.js")
    shutil.copyfile(STAGE / "base.css", project / "base.css")
    shutil.copyfile(gsap, project / "gsap.min.js")
