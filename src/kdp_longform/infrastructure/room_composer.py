"""Puts posed figures into a case's colour room (ADR 0019).

The pack gives no figure positions, floor line or relative scale, so the caller passes them all.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from PIL import Image

from kdp_longform.domain.art import ArtImage, CharacterRig
from kdp_longform.domain.errors import PlanError
from kdp_longform.infrastructure.figure_composer import draw_figure


@dataclass(frozen=True)
class FigurePlacement:
    rig: CharacterRig
    pose: str
    expression: str | None  # None for the dog, which has no expressions
    height: int  # pixels for the whole viewbox, so a pose does not change the figure's scale
    centre_x: int  # of the viewbox, so the figure does not slide when an arm reaches out
    floor_y: int  # where the lowest drawn pixel stands


def compose_room(background: ArtImage, figures: Sequence[FigurePlacement]) -> Image.Image:
    """The room with the figures on it, later figures in front. A figure that would leave the
    picture raises `PlanError`: nothing is cut off silently."""
    with Image.open(background.path) as source:
        frame = source.convert("RGBA")
    for placement in figures:
        drawn = draw_figure(placement.rig, placement.pose, placement.expression, placement.height)
        box = drawn.getchannel("A").getbbox()
        if box is None:
            raise PlanError(f"{placement.rig.character.character_id}: the pose draws nothing")
        left = placement.centre_x - drawn.width // 2 + box[0]
        top = placement.floor_y - (box[3] - box[1])
        right, bottom = left + box[2] - box[0], placement.floor_y
        if left < 0 or top < 0 or right > frame.width or bottom > frame.height:
            raise PlanError(f"{placement.rig.character.character_id}: does not fit in the room")
        frame.alpha_composite(drawn.crop(box), (left, top))
    return frame.convert("RGB")
