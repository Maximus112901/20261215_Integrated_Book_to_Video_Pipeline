"""The pictures of one themed case, ready for a composer (ADR 0016).

A composer with no scenery draws as it did before the case had a theme.
"""

from pathlib import Path

from PIL import Image, ImageDraw

from kdp_longform.domain.case_look import CaseLook
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import CaseLookSettings, Rect, ThemeSkin
from kdp_longform.infrastructure import figure_composer
from kdp_longform.infrastructure.case_art import dim_blurred
from kdp_longform.infrastructure.character_page import SceneLook
from kdp_longform.infrastructure.fonts import FontRegistry

RESAMPLE = Image.Resampling.LANCZOS


def scene_look(
    look: CaseLook | None,
    number: int,
    card: str,
    theme: ThemeSkin,
    fonts: FontRegistry,
    settings: CaseLookSettings,
) -> SceneLook | None:
    """What a themed case adds to a character scene. The title card shows in the opening only."""
    if look is None:
        return None
    return SceneLook(
        look.backdrop(number),
        card,
        str(fonts.path(theme.fonts["heading"])) if card else "",
        theme.colors["panel"],
        theme.colors["text"],
        theme.colors["accent"],
        look.motif if card else "",
        look.dog_states if card else {},
        settings.wag_period_s,
        settings.motion_steps,
        settings.figure_height,
        settings.figure_top,
    )


class CaseScenery:
    def __init__(self, look: CaseLook, number: int, settings: CaseLookSettings) -> None:
        self.look = look
        self.number = number  # the video puzzle whose backdrop shows, 0 for the opening one
        self.settings = settings
        self._files: dict[tuple, Image.Image] = {}

    def _picture(self, path: str, mode: str) -> Image.Image:
        key = (path, mode)
        if key not in self._files:
            if not Path(path).is_file():
                raise PlanError(f"case art is missing: {Path(path).name}. Run `theme` again")
            with Image.open(path) as picture:
                self._files[key] = picture.convert(mode)
        return self._files[key]

    def backdrop(self, size: tuple[int, int]) -> Image.Image:
        picture = self._picture(self.look.backdrop(self.number), "RGB")
        return picture if picture.size == size else picture.resize(size, RESAMPLE)

    def soft_backdrop(self, size: tuple[int, int]) -> Image.Image:
        """Blurred and dark, behind a puzzle."""
        settings = self.settings
        return dim_blurred(self.backdrop(size), settings.round_dim, settings.round_blur_px)

    def dark_backdrop(self, size: tuple[int, int], story: bool = False) -> Image.Image:
        """Dark behind a board or a game. The story of the opening keeps more of the scene."""
        dim = self.settings.story_dim if story else self.settings.screen_dim
        return dim_blurred(self.backdrop(size), dim, 0)

    def panel(self, image: Image.Image, box: Rect, color, radius: int = 18) -> None:
        """A see-through panel, so the text on it stays readable over a backdrop."""
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle(
            (box.x, box.y, box.right, box.bottom),
            radius=radius,
            fill=(*color, self.settings.panel_alpha),
        )
        image.paste(Image.alpha_composite(image.convert("RGBA"), layer).convert("RGB"))

    def portrait(self, name: str, side: int, state: str = "") -> Image.Image:
        """The suspect's card picture, in an `acting.card_key` state when the case has them."""
        path = self.look.card_states.get(name, {}).get(state) or self.look.portraits.get(name)
        if path is None:
            raise PlanError(f"no portrait for {name!r}. Run `theme` again")
        return self._sized(path, side, side)

    def suspect_figure(self, name: str, width: int, height: int, state: str) -> Image.Image:
        """The suspect's whole figure, as large as fits in `width` x `height`."""
        path = self.look.body_states[name][state]
        picture = self._picture(path, "RGBA")
        scale = min(width / picture.width, height / picture.height)
        return self._sized(path, round(picture.width * scale), round(picture.height * scale))

    def figure(self, expression: str, height: int) -> Image.Image:
        path = self.look.figures.get(expression) or self.look.figures.get("neutral")
        if path is None:
            raise PlanError("a clue scene needs the detective's figure")
        picture = self._picture(path, "RGBA")
        return self._sized(path, round(picture.width * height / picture.height), height)

    def motif(self, side: int, state: str = "") -> Image.Image | None:
        path = self.look.dog_states.get(state) or self.look.motif
        return self._sized(path, side, side) if path else None

    def acting(
        self, face: str, gesture: str, height: int, blend: float, picks: dict, lift: float
    ) -> Image.Image:
        """The detective drawn from the rig in one state."""
        return figure_composer.draw_figure(
            self.look.detective,
            gesture,
            self.look.face_names.get(face, face),
            height,
            blend=blend,
            picks=picks,
            lift=lift,
        )

    def _sized(self, path: str, width: int, height: int) -> Image.Image:
        key = (path, width, height)
        if key not in self._files:
            self._files[key] = self._picture(path, "RGBA").resize((width, height), RESAMPLE)
        return self._files[key]
