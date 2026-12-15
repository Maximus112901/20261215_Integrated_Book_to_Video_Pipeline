"""A clue scene of a themed case (ADR 0016): the puzzle's backdrop full and sharp, the detective,
what the clue names, and the case note. The backdrop zooms slowly and the characters act with
their feet still, so the picture never stands still (ADR 0008 and 0020).
"""

from PIL import Image, ImageDraw, ImageOps

from kdp_longform.domain.acting import (
    breath_lift,
    card_state,
    dog_state,
    face_picks,
    gesture_blend,
)
from kdp_longform.domain.case_screen import CaseScreenPlan, screen_state_at
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.item_icons import ItemIcons
from kdp_longform.infrastructure.place_pin import place_pin
from kdp_longform.infrastructure.stage_text import LINE_SPACING, StagePainter

COLUMN_W = 560  # the detective's side of the stage
PAD = 40
CARD_W = 270
CARD_H = 250
PICTURE = 160
MOTIF = 230
NO_SHIFT = (0, 0)


class ClueSceneComposer(StagePainter):
    def __init__(
        self,
        plan: CaseScreenPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: ScreenLayout,
        art: ArtPainter | None = None,
        *,
        scenery: CaseScenery,
    ) -> None:
        super().__init__(book_title_badge, settings, theme, fonts, layout, art)
        self.plan = plan
        self.scenery = scenery
        stage = settings.stage
        self._size = (stage.width, stage.height)
        safe = settings.safe_zone.area(stage)
        self._floor = layout.badge.y - 12  # only the badge and the bar sit lower
        self._left = plan.pose.side == "left"
        column_x = safe.x if self._left else safe.right - COLUMN_W
        self.column = Rect(column_x, safe.y, COLUMN_W, self._floor - safe.y)
        panel_x = self.column.right + 24 if self._left else safe.x
        panel_w = safe.right - panel_x if self._left else self.column.x - 24 - panel_x
        self.panel_box = Rect(panel_x, safe.y, panel_w, self._floor - safe.y)
        self._backdrop = scenery.backdrop(self._size)
        self._faces: list[tuple[int, str, tuple[int, int]]] = []
        self._overlay = self._draw_overlay()
        # Its own layer: a close-up figure runs under the badge.
        self._badge = Image.new("RGBA", self._size)
        badge_draw = ImageDraw.Draw(self._badge)
        box = layout.badge
        # A solid ground, because the badge text lies over the detective's coat.
        badge_draw.rounded_rectangle(
            (box.x, box.y, box.right, box.bottom),
            radius=14,
            fill=(*self.color("panel"), scenery.settings.panel_alpha),
        )
        self._draw_badge(badge_draw)
        # Cut to its own box: a stage-sized layer would be blended again on every frame.
        used = self._badge.getbbox()
        self._badge, self._badge_at = self._badge.crop(used), used[:2]
        look = settings.case_look
        close = plan.pose.crop == "close"
        self._figure_height = round(
            self._size[1] * (look.close_height if close else look.figure_height)
        )
        self._figure_top = round(self._size[1] * (look.close_top if close else look.figure_top))
        self._figures: dict[tuple, tuple[Image.Image, tuple[int, int]]] = {}

    def _draw_overlay(self) -> Image.Image:
        plan, box = self.plan, self.panel_box
        layer = Image.new("RGBA", self._size)
        draw = ImageDraw.Draw(layer)
        panel = (*self.color("panel"), self.scenery.settings.panel_alpha)
        draw.rounded_rectangle((box.x, box.y, box.right, box.bottom), radius=22, fill=panel)
        inside = Rect(box.x + PAD, box.y + 28, box.w - 2 * PAD, box.h - 56)
        title = Rect(inside.x, inside.y, inside.w, 60)
        self._draw_line(draw, NO_SHIFT, "header", plan.title, "heading", 52, title, "accent")
        sub = Rect(inside.x, inside.y + 66, inside.w, 36)
        self._draw_line(draw, NO_SHIFT, "subheader", plan.subtitle, "body", 28, sub, "text_dim")
        clue_box = Rect(inside.x, inside.y + 128, inside.w, 180)
        clue = self._wrap(plan.lead, "heading", 54, clue_box, 0)
        self._draw_wrapped(draw, NO_SHIFT, "clue", clue_box, "heading", clue, clue.lines)
        top = clue_box.y + len(clue.lines) * clue.size * LINE_SPACING + 36
        note_box = Rect(inside.x, top, inside.w, inside.bottom - CARD_H - 24 - top)
        note = self._wrap(plan.text, "body", 36, note_box, 0)
        self._draw_wrapped(
            draw, NO_SHIFT, "note", note_box, "body", note, note.lines, color="text_dim"
        )
        self._draw_subjects(layer, draw, inside)
        return layer

    def _draw_subjects(self, layer: Image.Image, draw: ImageDraw.ImageDraw, inside: Rect) -> None:
        """One card per name of the clue. Every suspect's portrait has the same size."""
        icons = ItemIcons()
        tags = iter(self.plan.item_tags)
        top = inside.bottom - CARD_H
        for index, (slot, name) in enumerate(self.plan.subjects):
            x = inside.x + index * (CARD_W + 24)
            at = (round(x + (CARD_W - PICTURE) / 2), round(top))
            if slot == "suspect":
                self._faces.append((index, name, at))  # pasted per frame, so they can move
            else:
                mask = (
                    icons.mask(next(tags, "plain"), PICTURE)
                    if slot == "item"
                    else place_pin(PICTURE)
                )
                layer.paste((*self.color("accent"), 255), at, mask)
            label = Rect(x, top + PICTURE + 12, CARD_W, 44)
            font = self._fit(name, "heading", 34, label.w)
            where = (x + (CARD_W - font.getlength(name)) / 2, label.y)
            self.drawn_text.append(
                self._record("subject", draw, where, name, font, label, fill=self.color("text"))
            )

    def _state(self, t: float) -> tuple[float, tuple[tuple[str, str], ...], float]:
        """Blend of the gesture, swapped eyes and mouth, and the breath at time `t`."""
        character, look = self.settings.character, self.settings.case_look
        speaking = self.plan.speaking
        blend = 1.0
        if self.plan.pose.gesture != "stand":
            starts = speaking[0] if speaking else 0.0
            blend = gesture_blend(t, starts, look.gesture_s, look.motion_steps)
        talking = bool(speaking) and speaking[0] <= t < speaking[1]
        picks = face_picks(t, talking, character)
        return blend, tuple(sorted(picks.items())), breath_lift(t, character)

    def _detective(self, t: float) -> tuple[Image.Image, tuple[int, int]]:
        """The detective and where it goes: in the foreground of the column, with the legs cut
        by the bottom of the stage. Each state is drawn once."""
        pose, column = self.plan.pose, self.column
        key = self._state(t) if self.scenery.look.detective is not None else ()
        if key in self._figures:
            return self._figures[key]
        if key:
            blend, picks, lift = key
            figure = self.scenery.acting(
                pose.expression, pose.gesture, self._figure_height, blend, dict(picks), lift
            )
        else:
            figure = self.scenery.figure(pose.expression, self._figure_height)
        if pose.mirrored:
            figure = ImageOps.mirror(figure)
        outward = self.settings.case_look.figure_outward_px
        x = column.x + (column.w - figure.width) / 2 + (-outward if self._left else outward)
        # Keep only what shows: the empty margins and the legs below the stage cost memory.
        figure = figure.crop((0, 0, figure.width, self._size[1] - self._figure_top))
        used = figure.getbbox()
        at = (round(x) + used[0], self._figure_top + used[1])
        self._figures[key] = (figure.crop(used), at)
        return self._figures[key]

    def frame(self, t: float) -> Image.Image:
        state = screen_state_at(self.plan, t)
        width, height = self._size
        zoom = 1.0 + self.scenery.settings.scene_zoom * min(1.0, t / self.plan.duration_s)
        crop_w, crop_h = width / zoom, height / zoom
        left, top = (width - crop_w) / 2, (height - crop_h) / 2
        image = self._backdrop.resize(
            self._size,
            Image.Resampling.BILINEAR,
            box=(left, top, left + crop_w, top + crop_h),
        )
        image.paste(self._overlay, (0, 0), self._overlay)
        character, look = self.settings.character, self.settings.case_look
        for place, name, at in self._faces:
            card = card_state(t, place, look.card_stagger_s, False, character)
            face = self.scenery.portrait(name, PICTURE, card)
            image.paste(face, at, face)
        figure, at = self._detective(t)
        image.paste(figure, at, figure)
        wag = dog_state(t, look.wag_period_s, look.motion_steps, character)
        dog = self.scenery.motif(MOTIF, wag) if self.plan.motif else None
        if dog is not None:
            # In the free corner of the panel, past the last card. It never sits by a name.
            x = self.panel_box.right - PAD - MOTIF
            y = self.panel_box.bottom - MOTIF - 12
            image.paste(dog, (round(x), round(y)), dog)
        image.paste(self._badge, self._badge_at, self._badge)
        draw = ImageDraw.Draw(image)
        share = state.remaining_s / self.plan.duration_s
        self._draw_bar(draw, 0, share, "bar_fill", min_width=0)
        self.paint_badge_cover(image, t)
        return image
