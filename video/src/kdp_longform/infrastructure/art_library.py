"""Clears and rasterises the art of one imported book (ADR 0010).

Scenes and backgrounds must pass the licence gate: one that fails stops the render. A format 5
picture that the pack does not mark `video_use` is left out. A cover that fails, or has no licence
record, is left out, and the text badge stands alone (owner decision, 2026-12-06).
"""

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from kdp_longform.application.art_raster import ArtRasteriser
from kdp_longform.domain.art import ArtImage, ArtSet, CharacterRig
from kdp_longform.domain.book import AssetRef, Book
from kdp_longform.domain.character import Character
from kdp_longform.domain.connector import Connector
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import VideoSettings
from kdp_longform.infrastructure.art_licences import ArtLicenceError, ArtLicences

SCENE_ROLE = "case_art"
BACKGROUND_ROLE = "case_background["
BACKGROUND_PNG_ROLE = "case_background_png["
# The size the pack format states for a background PNG. It is the factory's, not a setting.
BACKGROUND_SIZE = (1920, 1080)


@dataclass(frozen=True)
class ArtBuild:
    art: ArtSet | None
    notes: tuple[str, ...]  # why something is not drawn, for the owner


def build_art(
    book: Book,
    book_folder: Path,
    settings: VideoSettings,
    rasteriser: ArtRasteriser,
    approvals: frozenset[tuple[str, str]] = frozenset(),
) -> ArtBuild:
    if not settings.art.enabled:
        return ArtBuild(None, ("art is off in config/video.toml",))
    licences = ArtLicences(book_folder, approvals)
    stage, art = settings.stage, settings.art
    scenes, mysteries, notes = [], [], []
    for asset in book.assets:
        if asset.role.startswith(SCENE_ROLE):
            if asset.video_use is False:
                notes.append(f"scene not drawn, the pack says video_use false: {asset.path}")
                continue
            # A scene without clearance stops the render.
            path = _scene_check(licences, book.format_version)(asset)
            width = round(stage.width * art.raster_scale)
            scenes.append(_image(rasteriser, path, asset, width))
            mysteries.append(asset.mystery)
    backgrounds = _backgrounds(book, licences, notes)
    cover = None
    cover_asset = next((item for item in book.assets if item.role == "cover_pdf"), None)
    if cover_asset is not None:
        cover_art = next((item for item in book.assets if item.role == "cover_art"), None)
        try:
            path = licences.check_cover(cover_asset, cover_art)
            cover = _image(rasteriser, path, cover_asset, art.cover_raster_width)
        except ArtLicenceError as error:
            notes.append(f"cover not drawn, text badge only: {error}")
    connectors = settings.neck_connectors
    rig = _figure(book.detective, book_folder, licences, notes, "character scenes", connectors)
    companion = _figure(book.companion, book_folder, licences, notes, "the dog", connectors)
    suspects = []
    for suspect in (item for item in book.characters if item.role == "suspect"):
        try:
            licences.check_character(suspect)
            suspects.append(CharacterRig(suspect, str(book_folder)))
        except ArtLicenceError as error:
            notes.append(f"suspect {suspect.name!r} of case {suspect.mystery} not drawn: {error}")
    if not scenes and not backgrounds and cover is None and rig is None and companion is None:
        return ArtBuild(None, tuple(notes))
    numbered = () if None in mysteries else tuple(mysteries)
    art_set = ArtSet(
        tuple(scenes), cover, rig, numbered, tuple(suspects), companion, tuple(backgrounds)
    )
    return ArtBuild(art_set, tuple(notes))


def _scene_check(licences: ArtLicences, format_version: int):
    if format_version >= 5:
        return licences.check_pack_video
    return licences.check_case_video if format_version == 4 else licences.check


def _backgrounds(book: Book, licences: ArtLicences, notes: list[str]) -> list[tuple[int, ArtImage]]:
    """The factory's PNG of each case room, after its SVG passed the gate."""
    pngs = {
        asset.mystery: asset for asset in book.assets if asset.role.startswith(BACKGROUND_PNG_ROLE)
    }
    found = []
    for source in book.assets:
        if not source.role.startswith(BACKGROUND_ROLE):
            continue
        if source.video_use is not True:
            notes.append(f"background not drawn, the pack says video_use false: {source.path}")
            continue
        licences.check_pack_video(source)
        png = pngs[source.mystery]
        path = licences.check_rendered(png)
        with Image.open(path) as picture:
            size, kind = picture.size, picture.format
        if kind != "PNG" or size != BACKGROUND_SIZE:
            raise ArtLicenceError(f"{png.path} is not a 1920x1080 PNG: {kind} {size}")
        found.append((source.mystery, ArtImage(str(path), *size, png.path)))
    return found


def _figure(
    character: Character | None,
    book_folder: Path,
    licences: ArtLicences,
    notes: list[str],
    what: str,
    connectors: dict[str, Connector],
) -> CharacterRig | None:
    if character is None:
        return None
    try:
        licences.check_character(character)
    except ArtLicenceError as error:
        notes.append(f"{what} not drawn: {error}")
        return None
    connector = connectors.get(character.character_id)
    if connector and connector.under not in {part.name for part in character.parts}:
        raise PlanError(f"neck connector: {character.character_id} has no part {connector.under!r}")
    return CharacterRig(character, str(book_folder), connector)


def _image(rasteriser: ArtRasteriser, path: Path, asset: AssetRef, width: int) -> ArtImage:
    result = rasteriser.raster(path, asset.sha256, width)
    return ArtImage(str(result.path), result.width, result.height, asset.path)
