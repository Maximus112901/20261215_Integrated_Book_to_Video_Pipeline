"""Write the HyperFrames project for one moment (ADR 0028).

The template in `templates/moment/` is the same for every moment. This module writes what changes:
`moment-data.js` (for every frame: the camera of each shot, the parts of each actor in draw order
with their matrices, and the light) and the pictures. Python computes every value, so the page
only plays data.
"""

import json
import shutil
from pathlib import Path
from random import Random

from PIL import Image, ImageDraw

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.figure import figure_parts
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.moment import Actor, Moment, camera_view, shot_at
from kdp_longform.domain.moment_motion import actor_frame, reaction_at
from kdp_longform.domain.settings import ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.figure_composer import draw_figure
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.moment_render import (
    LicensedPlates,
    silhouette_actor,
)
from kdp_longform.infrastructure.moment_stage import MomentStage
from kdp_longform.infrastructure.placeholder_plates import PlaceholderPlates
from kdp_longform.infrastructure.stage_text import StagePainter

TEMPLATE = Path(__file__).parent / "templates" / "moment"
STAGE = Path(__file__).parent / "templates" / "stage"
PARTICLE_COUNTS = {"dust": 60, "snow": 150, "rain": 110, "smoke": 9}
CUT_IN_S = 1.3


def _particles(moment: Moment) -> list[dict]:
    """The moving specks of the effects, seeded by the moment, so renders repeat."""
    found = []
    for number, effect in enumerate(moment.effects):
        count = PARTICLE_COUNTS.get(effect.name)
        if count is None:
            continue
        rng = Random(f"{moment.moment_id}-{number}")
        for _ in range(round(count * effect.intensity)):
            found.append(
                {
                    "kind": effect.name,
                    "x": round(rng.random(), 4),
                    "y": round(rng.random(), 4),
                    "r": round(1.5 + rng.random() * 2.5, 2),
                    "speed": rng.choice((1, 2)),
                    "phase": round(rng.random() * 6.283, 3),
                }
            )
    return found


def _matrix(matrix, view_x: float, view_y: float) -> list[float]:
    """A viewbox matrix as one for a picture whose corner is at the viewbox origin."""
    a, b, c, d, e, f = matrix
    return [
        round(value, 5)
        for value in (
            a,
            b,
            c,
            d,
            a * view_x + c * view_y + e - view_x,
            b * view_x + d * view_y + f - view_y,
        )  # fmt: skip
    ]


class _RigLayers:
    """The part pictures of one actor. A part is written once, on its first frame."""

    def __init__(self, rig: CharacterRig, assets: Path, prefix: str) -> None:
        self.rig, self.assets, self.prefix = rig, assets, prefix
        self.files: list[str] = []
        self._index: dict[str, int] = {}

    def layer(self, name: str, source: bytes) -> int:
        if name not in self._index:
            file = f"{self.prefix}-{name}.svg"
            (self.assets / file).write_bytes(source)
            self._index[name] = len(self.files)
            self.files.append(file)
        return self._index[name]

    def parts(self, **pose) -> list[list]:
        """[layer, matrix] of every part, lowest first."""
        character, connector = self.rig.character, self.rig.connector
        view_x, view_y, view_w, view_h = character.viewbox
        drawn = []
        for item in figure_parts(character, pose.pop("pose"), pose.pop("expression"), **pose):
            matrix = _matrix(item.matrix, view_x, view_y)
            if connector and item.part.name == connector.under:
                shape = (
                    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_x:g} {view_y:g} '
                    f'{view_w:g} {view_h:g}"><path d="{connector.path_data()}" '
                    f'fill="{connector.fill}"/></svg>'
                )
                drawn.append([self.layer("neck-connector", shape.encode()), matrix])
            source = (Path(self.rig.book_folder) / item.part.path).read_bytes()
            drawn.append([self.layer(item.part.name, source), matrix])
        return drawn


def _actor_data(
    actor: Actor, number: int, rig: CharacterRig | None, assets: Path, times, settings, rules
) -> dict:
    height = settings.stage.height * rules.actor_height * actor.scale
    if actor.kind == "silhouette":
        picture = silhouette_actor(actor, "flat", "flat", round(height))
        picture.save(assets / f"actor{number}.png")
        view_w, view_h = picture.size
        layers, sources = None, [f"actor{number}.png"]
    else:
        if rig is None:
            raise PlanError("a detective actor needs the book's cleared character rig")
        _x, _y, view_w, view_h = rig.character.viewbox
        layers = _RigLayers(rig, assets, f"actor{number}")
    frames = []
    for t in times:
        state = actor_frame(actor, t)
        if state is None:
            frames.append(None)
            continue
        if layers is None:
            parts = [[0, [1, 0, 0, 1, 0, 0]]]
        else:
            parts = layers.parts(
                pose=state.pose,
                expression=state.expression,
                from_pose=state.from_pose,
                blend=state.blend,
                picks={"eyes": "eyes_closed"} if state.blink else None,
                lift=state.lift,
                extra_turns={"leg_upper_left": state.legs, "leg_upper_right": -state.legs}
                if state.legs
                else None,
            )
        frames.append(
            {
                "x": round(state.x * settings.stage.width, 2),
                "y": round(state.y * settings.stage.height - state.bob_px, 2),
                "ground": round(state.y * settings.stage.height, 2),
                "o": round(state.opacity, 3),
                "p": parts,
            }
        )
    return {
        "sources": layers.files if layers else sources,
        "width": view_w,
        "height": view_h,
        "scale": round(height / view_h, 6),
        "mirror": actor.facing == "left",
        "frames": frames,
    }


def _cut_in(moment: Moment, rig: CharacterRig | None, assets: Path) -> dict | None:
    """The close-up of the detective's face when the discovery surprises them."""
    if moment.beat != "discovery" or rig is None:
        return None
    actor = next((item for item in moment.actors if item.kind == "detective"), None)
    at = reaction_at(actor) if actor else None
    if actor is None or at is None:
        return None
    face = next(frame.expression for frame in actor.keyframes if frame.at == at)
    figure = draw_figure(rig, "stand", face, 2600)
    figure = figure.crop(figure.getbbox())
    head_h = round(figure.height * 0.2)
    middle = figure.width // 2
    half = round(head_h * 1.32)
    figure.crop((middle - half, 0, middle + half, head_h)).save(assets / "cut-in.png")
    return {"at": round(at, 3), "seconds": CUT_IN_S}


def _badge(
    moment: Moment, badge_text: str, settings, theme, fonts, layout: ScreenLayout, art, assets
) -> None:
    """The badge as the Pillow screens draw it: the same text, box and panel."""
    size = (settings.stage.width, settings.stage.height)
    picture = Image.new("RGBA", size)
    painter = StagePainter(badge_text, settings, theme, fonts, layout, art)
    pen = ImageDraw.Draw(picture)
    box = layout.badge
    pen.rounded_rectangle(
        (box.x, box.y, box.right, box.bottom), radius=12, fill=painter.color("panel")
    )
    painter.paint_badge(pen)
    painter.paint_badge_cover(picture, 0.0)
    picture.save(assets / "badge.png")


def write_moment_project(
    project: Path,
    moment: Moment,
    *,
    frames: int,
    first_frame: int = 0,
    stage: MomentStage,
    badge_text: str,
    settings: VideoSettings,
    theme: ThemeSkin,
    fonts: FontRegistry,
    layout: ScreenLayout,
    rig: CharacterRig | None,
    art: ArtPainter | None,
    gsap: Path,
    accent: str,
) -> None:
    """`index.html`, `moment-data.js` and the assets. A missing or unapproved plate stops here."""
    if not Path(gsap).is_file():
        raise FileNotFoundError(f"GSAP is not installed: {gsap} is missing")
    assets = project / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    plates = (
        PlaceholderPlates() if stage.placeholders else LicensedPlates(stage.root, stage.approvals)
    )
    names = [shot.plate for shot in moment.shots]
    for name in set(names):
        plates.image(name).save(assets / f"{name}.png")
    rules = stage.rules
    fps = settings.stage.fps
    times = [(first_frame + i) / fps for i in range(frames)]
    reactions = [at for actor in moment.actors if (at := reaction_at(actor)) is not None]
    shots = []
    for t in times:
        index, progress = shot_at(moment, t)
        shot = moment.shots[index]
        following, share = None, 0.0
        if index + 1 < len(moment.shots) and shot.transition in ("dissolve", "flash"):
            length = rules.dissolve_s if shot.transition == "dissolve" else rules.flash_s
            end = sum(item.seconds for item in moment.shots[: index + 1])
            if t > end - length:
                following, share = index + 1, (t - (end - length)) / length
        views = []
        for number, at_progress in ((index, progress), (following, 0.0)):
            if number is None:
                continue
            zoom, cx, cy = camera_view(
                moment.shots[number].camera,
                at_progress,
                t,
                max_zoom=rules.max_zoom,
                zoom_travel=rules.zoom_travel,
                pan_travel=rules.pan_travel,
                drift_amplitude=rules.drift_amplitude,
                shake_amplitude=rules.shake_amplitude,
                shake_hz=rules.shake_hz,
                loop_s=moment.seconds if moment.loop else None,
            )
            # A reaction punches the camera in and lets go within half a second.
            punch = max((1 - (t - at) / 0.5 for at in reactions if 0 <= t - at < 0.5), default=0.0)
            views.append([number, round(zoom * (1 + 0.05 * punch**2), 5), round(cx, 5),
                          round(cy, 5)])  # fmt: skip
        shots.append({"views": views, "mix": round(share, 4)})
    actors = [
        _actor_data(actor, number, rig, assets, times, settings, rules)
        for number, actor in enumerate(moment.actors)
    ]
    _badge(moment, badge_text, settings, theme, fonts, layout, art, assets)
    badge = layout.badge
    safe = settings.safe_zone.area(settings.stage)
    data = {
        "fps": fps,
        "total": round(frames / fps, 6),
        "start": round(first_frame / fps, 6),
        "seconds": round(moment.seconds, 4),
        "width": settings.stage.width,
        "height": settings.stage.height,
        "plates": [f"{name}.png" for name in names],
        "transitions": [shot.transition for shot in moment.shots],
        "shots": shots,
        "actors": actors,
        "effects": {effect.name: effect.intensity for effect in moment.effects},
        "particles": _particles(moment),
        "reactions": [round(at, 3) for at in reactions],
        "cutIn": _cut_in(moment, rig, assets),
        "safe": [safe.x, safe.y, safe.w, safe.h],
        "badge": [badge.x, badge.y, badge.w, badge.h],
        "accent": accent,
    }
    (project / "moment-data.js").write_text(
        "window.MOMENT_DATA = " + json.dumps(data, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    text = (TEMPLATE / "index.html").read_text(encoding="utf-8")
    text = text.replace("{{WIDTH}}", str(settings.stage.width))
    text = text.replace("{{HEIGHT}}", str(settings.stage.height))
    text = text.replace("{{DURATION}}", f"{round(frames / fps, 6):g}")
    (project / "index.html").write_text(text, encoding="utf-8")
    shutil.copyfile(TEMPLATE / "moment.js", project / "moment.js")
    shutil.copyfile(STAGE / "shared.js", project / "shared.js")
    shutil.copyfile(STAGE / "base.css", project / "base.css")
    shutil.copyfile(gsap, project / "gsap.min.js")
