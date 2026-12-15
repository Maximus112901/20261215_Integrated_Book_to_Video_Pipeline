"""Book art that is cleared and rasterised, as data a render worker can carry (ADR 0010)."""

from dataclasses import dataclass

from kdp_longform.domain.character import Character
from kdp_longform.domain.connector import Connector


@dataclass(frozen=True)
class ArtImage:
    path: str  # the cached PNG
    width: int
    height: int
    source: str  # the pack path it came from, for the render report


@dataclass(frozen=True)
class CharacterRig:
    """A rig that passed the licence gate (ADR 0011). Its part paths start at `book_folder`."""

    character: Character
    book_folder: str
    connector: Connector | None = None  # from config, not from the pack


@dataclass(frozen=True)
class ArtSet:
    """What a render may draw. `cover` is None when the book has no cleared cover, and `rig`
    when it has no cleared character."""

    scenes: tuple[ArtImage, ...]
    cover: ArtImage | None = None
    rig: CharacterRig | None = None
    scene_mysteries: tuple[int, ...] = ()  # the case of each scene, when the pack says
    suspects: tuple[CharacterRig, ...] = ()  # cleared suspect figures of a format 4 book
    companion: CharacterRig | None = None  # the cleared dog of a format 5 book
    backgrounds: tuple[tuple[int, ArtImage], ...] = ()  # (case, colour room with no figures)

    def background(self, mystery: int) -> ArtImage | None:
        """The room of one case. A case with none gets None, never the room of another case."""
        return dict(self.backgrounds).get(mystery)

    def scene(self, index: int) -> ArtImage | None:
        """The scene of a mystery or act. Scenes repeat when there are fewer than asked for."""
        if not self.scenes:
            return None
        # `index` is the mystery number less 1, and a book may hold cases 1, 2 and 5.
        if index + 1 in self.scene_mysteries:
            return self.scenes[self.scene_mysteries.index(index + 1)]
        return self.scenes[index % len(self.scenes)]

    def files(self) -> tuple[str, ...]:
        used = [image.source for image in self.scenes]
        if self.cover is not None:
            used.append(self.cover.source)
        if self.rig is not None:
            used.append(self.rig.character.full_path)
        if self.companion is not None:
            used.append(self.companion.character.full_path)
        used += [image.source for _case, image in self.backgrounds]
        return tuple(used)
