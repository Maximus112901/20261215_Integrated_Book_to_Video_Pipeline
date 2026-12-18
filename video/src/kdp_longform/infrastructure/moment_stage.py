"""Turns a `moment` segment into frames (ADR 0011): licensed plates, the book's detective rig as
the actor, and the attribution badge that every screen carries."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.moment import Actor, Moment, MomentRules
from kdp_longform.domain.settings import ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.figure_composer import draw_figure
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.moment_render import (
    ActorDrawer,
    LicensedPlates,
    render_moment_frame,
    silhouette_actor,
)
from kdp_longform.infrastructure.placeholder_plates import PlaceholderPlates
from kdp_longform.infrastructure.stage_text import StagePainter


@dataclass(frozen=True)
class MomentStage:
    """What a moment needs beside the segment. Plain data, so a worker process can take it."""

    root: Path  # the repository root: plates are in assets/plates/
    rules: MomentRules
    approvals: frozenset[tuple[str, str]] = frozenset()
    placeholders: bool = False  # drafts only: code-drawn plates that name themselves


def rig_actor(rig: CharacterRig | None) -> ActorDrawer:
    """A detective actor is the book's cleared rig in the keyframe's pose and face."""

    def draw(actor: Actor, pose: str, expression: str, height_px: int) -> Image.Image:
        if actor.kind == "silhouette":
            return silhouette_actor(actor, pose, expression, height_px)
        if rig is None:
            raise PlanError("a detective actor needs the book's cleared character rig")
        return draw_figure(rig, pose, expression, height_px)

    return draw


def moment_frames(
    moment: Moment,
    stage: MomentStage,
    badge_text: str,
    settings: VideoSettings,
    theme: ThemeSkin,
    fonts: FontRegistry,
    layout,
    rig: CharacterRig | None,
    art: ArtPainter | None,
) -> Callable[[int], Image.Image]:
    """The moment's frames by index. Every plate and the detective are checked here, so a missing
    or unapproved plate stops the run before any worker starts."""
    plates = (
        PlaceholderPlates() if stage.placeholders else LicensedPlates(stage.root, stage.approvals)
    )
    for shot in moment.shots:
        plates.image(shot.plate)
    if rig is None and any(actor.kind == "detective" for actor in moment.actors):
        raise PlanError("a detective actor needs the book's cleared character rig")
    painter = StagePainter(badge_text, settings, theme, fonts, layout, art)
    badge = layout.badge
    size = (settings.stage.width, settings.stage.height)
    draw_actor = rig_actor(rig)

    def frame(index: int) -> Image.Image:
        t = index / settings.stage.fps
        picture = render_moment_frame(moment, t, size, plates, stage.rules, draw_actor)
        pen = ImageDraw.Draw(picture)
        # A plate is a busy picture, so the badge has a panel behind it.
        pen.rounded_rectangle(
            (badge.x, badge.y, badge.right, badge.bottom), radius=12, fill=painter.color("panel")
        )
        painter.paint_badge(pen)
        painter.paint_badge_cover(picture, t)
        return picture

    return frame
