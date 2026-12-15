"""Where things go on the 1920x1080 stage, and the safe-zone check."""

from dataclasses import dataclass

from kdp_longform.domain.art_motion import tilted_bounds
from kdp_longform.domain.settings import Rect, VideoSettings


@dataclass(frozen=True)
class Layout:
    board: Rect
    header: Rect
    subheader: Rect
    word_bank: Rect
    timer_text: Rect
    timer_bar: Rect
    score: Rect
    badge: Rect
    # Case file rounds. They take the place of the word bank and timer text in later steps.
    callout: Rect
    clue: Rect
    note: Rect
    # The art vignette, right of the word list. None when the video draws no art.
    vignette: Rect | None = None

    def boxes(self) -> dict[str, Rect]:
        boxes = {
            "board": self.board,
            "header": self.header,
            "subheader": self.subheader,
            "word_bank": self.word_bank,
            "timer_text": self.timer_text,
            "timer_bar": self.timer_bar,
            "score": self.score,
            "badge": self.badge,
            "callout": self.callout,
            "clue": self.clue,
            "note": self.note,
        }
        if self.vignette is not None:
            boxes["vignette"] = self.vignette
        return boxes


BADGE_BOX_HEIGHT = 96
VIGNETTE_GAP = 32  # between the word list and the vignette
END_SLOT_GAP = 32
COVER_SLACK = 4


def _badge_box(x: float, safe: Rect) -> Rect:
    return Rect(x, safe.bottom - BADGE_BOX_HEIGHT, 480, BADGE_BOX_HEIGHT)


def build_layout(settings: VideoSettings, with_art: bool = False) -> Layout:
    """Board on the left, panel on the right. Sizes come from config. With art, the word list
    narrows and a vignette takes the space at its right."""
    safe = settings.safe_zone.area(settings.stage)
    board_size = settings.layout.board_size
    board = Rect(safe.x + 24, safe.y, board_size, board_size)
    panel_x = board.right + settings.layout.panel_gap
    panel_w = safe.right - panel_x
    top_right = settings.safe_zone.keep_clear(settings.stage)[1]
    header_w = min(panel_w, top_right.x - panel_x)
    bank = Rect(panel_x, safe.y + 140, panel_w, 380)
    vignette = None
    if with_art:
        art = settings.art
        bank = Rect(bank.x, bank.y, panel_w - art.vignette_w - VIGNETTE_GAP, bank.h)
        vignette = Rect(bank.right + VIGNETTE_GAP, bank.y, art.vignette_w, art.vignette_h)
    return Layout(
        board=board,
        header=Rect(panel_x, safe.y, header_w, 64),
        subheader=Rect(panel_x, safe.y + 72, panel_w, 40),
        word_bank=bank,
        timer_text=Rect(panel_x, safe.y + 532, panel_w, 104),
        timer_bar=Rect(panel_x, safe.y + 652, panel_w, 28),
        score=Rect(panel_x, safe.y + 712, panel_w, 40),
        badge=_badge_box(panel_x, safe),
        callout=Rect(panel_x, safe.y + 532, panel_w, 112),
        clue=Rect(panel_x, safe.y + 140, panel_w, 224),
        note=Rect(panel_x, safe.y + 380, panel_w, 256),
        vignette=vignette,
    )


@dataclass(frozen=True)
class ScreenLayout:
    """A full-width screen of a case file video: opening, board, hint, solution or outro."""

    header: Rect
    subheader: Rect
    body: Rect
    badge: Rect
    timer_bar: Rect
    # Book mention and end screen, only with a cleared cover. `cover` holds the largest tilt.
    cover: Rect | None = None
    slots: tuple[Rect, ...] = ()

    def boxes(self) -> dict[str, Rect]:
        boxes = {
            "header": self.header,
            "subheader": self.subheader,
            "body": self.body,
            "badge": self.badge,
            "timer_bar": self.timer_bar,
        }
        if self.cover is not None:
            boxes["cover"] = self.cover
        for i, slot in enumerate(self.slots):
            boxes[f"slot{i + 1}"] = slot
        return boxes


def build_screen_layout(settings: VideoSettings, with_cover: bool = False) -> ScreenLayout:
    safe = settings.safe_zone.area(settings.stage)
    bottom_right, top_right = settings.safe_zone.keep_clear(settings.stage)
    header_w = min(safe.w, top_right.x - safe.x)
    badge = _badge_box(safe.x, safe)
    bar_x = badge.right + 48
    bar_w = min(safe.right, bottom_right.x - 24) - bar_x
    body = Rect(safe.x, safe.y + 148, safe.w, badge.y - safe.y - 164)
    cover, slots = None, ()
    if with_cover:
        art = settings.art
        width = art.cover_height * art.cover_front_aspect
        reserved_w, reserved_h = tilted_bounds(width, art.cover_height, art.cover_tilt_deg)
        # A turned picture is rounded up to whole pixels, so the box has a few pixels of slack.
        reserved_w, reserved_h = reserved_w + COVER_SLACK, reserved_h + COVER_SLACK
        cover = Rect(body.x + 24, body.y + (body.h - reserved_h) / 2, reserved_w, reserved_h)
        right = safe.right
        slots = tuple(
            Rect(
                right - art.slot_w, body.y + i * (art.slot_h + END_SLOT_GAP), art.slot_w, art.slot_h
            )
            for i in range(2)
        )
    return ScreenLayout(
        header=Rect(safe.x, safe.y, header_w, 76),
        subheader=Rect(safe.x, safe.y + 84, header_w, 40),
        body=body,
        badge=badge,
        timer_bar=Rect(bar_x, safe.bottom - 62, bar_w, 28),
        cover=cover,
        slots=slots,
    )


def bumper_strip_box(settings: VideoSettings) -> Rect:
    """The art strip of an act bumper: centred below the title and line, in the safe area."""
    safe = settings.safe_zone.area(settings.stage)
    art = settings.art
    return Rect(
        safe.x + (safe.w - art.strip_w) / 2,
        safe.bottom - art.strip_h - 40,
        art.strip_w,
        art.strip_h,
    )


def safe_zone_violations(boxes: dict[str, Rect], settings: VideoSettings) -> list[str]:
    """Names of boxes that leave the safe area or touch a keep-clear box. Empty means all fit."""
    safe = settings.safe_zone.area(settings.stage)
    keep_clear = settings.safe_zone.keep_clear(settings.stage)
    problems = []
    for name, box in boxes.items():
        if box.w <= 0 or box.h <= 0:
            problems.append(f"{name} has no area")
        if not box.inside(safe):
            problems.append(f"{name} leaves the safe area")
        if any(box.intersects(zone) for zone in keep_clear):
            problems.append(f"{name} overlaps a keep-clear box")
    return problems
