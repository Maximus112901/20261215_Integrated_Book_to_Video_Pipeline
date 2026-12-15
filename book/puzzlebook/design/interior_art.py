"""Traced grey art for a story book's interior (ADR 0024): the pack's tag objects, the book's
case pictures and, for a pack with a series character, its case scenes (ADR 0029).

A book opts in with designs/<slug>/interior/LICENCES.toml; without that file nothing here changes
the build. The pack's art lives in assets/interior_art/<pack id>/<tag>.svg with its own
LICENCES.toml and reference/; a book's picture for mystery n is case-<n>.svg beside the book's
own licence file, with reference/ there too. A scene for mystery n is scene-<n>.svg in the same
folder, 4:3, with a part of scope "scene" that names the pack's character and a likeness record.
The gate is the cover's (ADR 0023): a model-traced entry per file, the SVG check and the flat
check, here against six greys. Like the cover gate it proves a licence is recorded, not that it
is true.
"""

import hashlib
import re
import shutil
from collections.abc import Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from puzzlebook.core.paths import ASSETS_DIR, book_assets
from puzzlebook.core.scene import TAG_PROPS, Prop
from puzzlebook.core.scene.svg_art import SvgArtError, VectorArt, parse_art
from puzzlebook.design.character import load_character
from puzzlebook.design.companion import companion_folder, load_companion
from puzzlebook.design.design_folder import (
    COMPOSITION,
    GREYS,
    INTERIOR_FOLDER,
    LICENCES_FILE,
    MODEL_TRACED,
    OS_FILES,
    REFERENCE_FOLDER,
    SCENE,
    AssetEntry,
    DesignError,
    check_parts,
    check_svg,
    find_asset,
    read_licences,
)
from puzzlebook.design.flat_style import FlatStyleError, check_flat_art
from puzzlebook.story import load_pack

INTERIOR_ART_DIR = ASSETS_DIR / "interior_art"
_PICTURE_FILE = re.compile(r"(case|scene)-([1-9][0-9]*)\.svg")
SCENE_ASPECT = 4 / 3
_ASPECT_SLACK = 0.01  # a traced draft is 4:3 to the pixel; this only forgives rounding


@dataclass(frozen=True)
class InteriorArt:
    """What one book's build takes from the interior art folders."""

    pack: str
    folder: str  # the book's designs/<folder>; a name, never a path
    art_hash: str  # sha256 of both licence files and the art and references of what is used
    props: dict[str, Prop]  # tag -> traced art, only for tags the book's clues call for
    missing: tuple[str, ...]  # tags the book calls for that keep the code drawing
    licences: tuple[str, ...]  # one line per art file used
    writer: str  # the image models, for the images disclosure
    cases: dict[int, VectorArt]  # mystery number -> its picture
    missing_cases: tuple[int, ...]  # mysteries with an opening page and no picture
    scenes: dict[int, VectorArt]  # mystery number -> its scene

    @property
    def record(self) -> dict | None:
        """The book.json entry; None when no art is used."""
        if not (self.props or self.cases or self.scenes):
            return None
        return {"pack": self.pack, "folder": self.folder, "hash": self.art_hash}

    def report(self) -> list[str]:
        """What the build says about the art, line by line."""
        lines = [
            f"Interior art: {len(self.props)} tag object(s) from pack {self.pack}, "
            f"{len(self.cases)} case picture(s)"
            + (f", {len(self.scenes)} case scene(s)" if self.scenes else "")
        ]
        lines += [f"Licence: {line}" for line in self.licences]
        if self.missing:
            lines.append(f"Drawn in code, no art for: {', '.join(self.missing)}")
        if self.missing_cases:
            numbers = ", ".join(str(number) for number in self.missing_cases)
            lines.append(f"No picture on the opening of mystery: {numbers}")
        return lines


@dataclass(frozen=True)
class _TracedArt:
    art: VectorArt
    contents: tuple[bytes, ...]  # the art file, then its references
    licence_line: str
    models: tuple[str, ...]


def _check_scope(entry: AssetEntry, character: str | None, companion: str | None) -> None:
    """`character` is the series character a scene must show; None for any other interior art.
    `companion` is the one a scene of a companion pack must also show (ADR 0032)."""
    # ADR 0028 allows a whole model composition on covers only.
    if any(part.scope == COMPOSITION for part in entry.part):
        raise DesignError(f"Interior art {entry.file!r} may not hold a model {COMPOSITION}")
    scenes = [part for part in entry.part if part.scope == SCENE]
    if character is None:
        if scenes:
            raise DesignError(
                f"Interior art {entry.file!r} holds a case {SCENE}: only scene-<n>.svg may "
                "(ADR 0029)"
            )
        if any(part.companion for part in entry.part):
            raise DesignError(f"Interior art {entry.file!r}: only a case scene shows a companion")
        return
    if not scenes:
        raise DesignError(f'Case scene {entry.file!r} needs a part with scope = "{SCENE}"')
    for part in entry.part:
        if (part.scope == SCENE or part.character) and part.character != character:
            raise DesignError(
                f"Case scene {entry.file!r}: part {part.name!r} must say "
                f'character = "{character}", the character of the story pack'
            )
        if (part.scope == SCENE or part.companion) and part.companion != companion:
            wanted = f'companion = "{companion}"' if companion else "no companion"
            raise DesignError(
                f"Case scene {entry.file!r}: part {part.name!r} must say {wanted}, as the "
                "story pack does"
            )


def check_scene_shape(art: VectorArt) -> None:
    if abs(art.width / art.height - SCENE_ASPECT) > _ASPECT_SLACK:
        raise DesignError(f"a scene is 4:3; this one is {art.width:g} x {art.height:g}")


def _load_art(
    folder: Path,
    path: Path,
    assets: list[AssetEntry],
    character: str | None = None,
    companion: str | None = None,
) -> _TracedArt:
    entry = find_asset(folder, assets, path.name)
    if entry.licence != MODEL_TRACED or not entry.commercial_use:
        raise DesignError(
            f"Interior art {entry.file!r} needs licence {MODEL_TRACED!r} "
            f"with commercial_use = true "
            f"(it says {entry.licence!r}, commercial_use = {str(entry.commercial_use).lower()})"
        )
    _check_scope(entry, character, companion)
    references = check_parts(folder, entry)
    art_bytes = path.read_bytes()
    try:
        svg = check_svg(art_bytes.decode("utf-8"))
        check_flat_art(svg, list(GREYS))
        art = parse_art(svg)
        if character:
            check_scene_shape(art)
    except (DesignError, FlatStyleError, SvgArtError, UnicodeDecodeError) as error:
        raise DesignError(f"{path.name}: {error}") from error
    return _TracedArt(
        art,
        (art_bytes, *references),
        entry.licence_line(),
        tuple(part.model for part in entry.part),
    )


def _tag_prop(tag: str, art: VectorArt) -> Prop:
    """The traced art in place of the code drawing, no longer on its longest side than that was."""
    drawn = TAG_PROPS[tag]
    factor = max(1.0, 1 / drawn.aspect) * min(1.0, art.aspect)
    sizes = (drawn.sizes[0] * factor, drawn.sizes[1] * factor)
    return replace(drawn, draw=art.draw, aspect=art.aspect, sizes=sizes)


def pack_art_folder(pack_id: str, art_root: Path | None = None) -> Path:
    return (art_root or INTERIOR_ART_DIR) / pack_id


def _book_folder(root: Path, slug: str) -> Path:
    return book_assets(root, slug) / INTERIOR_FOLDER


def _opted_in(root: Path, slug: str) -> bool:
    return (_book_folder(root, slug) / LICENCES_FILE).is_file()


def check_case_art_folder(folder: Path) -> None:
    """A folder offered in place of a book's interior folder must opt a book in; without the
    licence file its pictures would be left out without a word."""
    if not (folder / LICENCES_FILE).is_file():
        raise DesignError(f"{folder} needs a {LICENCES_FILE}, like a book's {INTERIOR_FOLDER}/")


def write_opted_in_root(scratch: Path, root: Path, slug: str, case_art: Path | None = None) -> None:
    """Make the book opted in under `scratch`: a copy of `case_art`, else of its own interior folder
    under `root`, else the empty licence file that opts it in. For a preview; nothing but
    `scratch` is written."""
    folder = _book_folder(scratch, slug)
    if case_art:
        shutil.copytree(case_art, folder)
    elif _opted_in(root, slug):
        shutil.copytree(_book_folder(root, slug), folder)
    else:
        folder.mkdir(parents=True)
        (folder / LICENCES_FILE).touch()
    # Scenes of a companion pack are read against the book's companion folder (ADR 0032).
    companion = companion_folder(root, slug)
    if companion.is_dir():
        shutil.copytree(companion, companion_folder(scratch, slug))


def unused_pack_art(root: Path, slug: str, pack_id: str, book_tags: Iterable[str]) -> list[str]:
    """The called-for tags the pack has an art file for, when the book has not opted in.

    Only the file names are looked at: whether the art loads matters once the book opts in.
    """
    if _opted_in(root, slug):
        return []
    folder = pack_art_folder(pack_id)
    wanted = set(book_tags) & set(TAG_PROPS)
    return sorted(tag for tag in wanted if (folder / f"{tag}.svg").is_file())


def _picture_name(path: Path) -> tuple[str, int] | None:
    """("case" or "scene", mystery number) for a picture file of a book's interior folder."""
    match = _PICTURE_FILE.fullmatch(path.name)
    return (match.group(1), int(match.group(2))) if match and path.is_file() else None


def _picture_files(folder: Path) -> tuple[dict[int, Path], dict[int, Path]]:
    """The case pictures and the case scenes in a book's interior folder, by mystery number.
    Anything else there is a mistake, so it stops the build rather than being left out of the book
    without a word. So does a mystery with both."""
    cases: dict[int, Path] = {}
    scenes: dict[int, Path] = {}
    for path in sorted(folder.iterdir()):
        name = path.name
        if name == LICENCES_FILE or name.casefold() in OS_FILES:
            continue
        if name == REFERENCE_FOLDER and path.is_dir():
            continue
        picture = _picture_name(path)
        if picture is None:
            raise DesignError(
                f"{path} does not belong in a book's interior folder: only {LICENCES_FILE}, "
                f"case-<n>.svg, scene-<n>.svg and {REFERENCE_FOLDER}/"
            )
        kind, number = picture
        (scenes if kind == SCENE else cases)[number] = path
    both = sorted(set(cases) & set(scenes))
    if both:
        raise DesignError(
            f"Mystery {both[0]} has both case-{both[0]}.svg and scene-{both[0]}.svg in {folder}; "
            "keep one"
        )
    return cases, scenes


def drawn_pictures(root: Path, slug: str) -> tuple[set[int], set[int]]:
    """The mystery numbers with a case picture file and with a scene file in an opted-in book;
    whether the art loads is the build's check."""
    cases: set[int] = set()
    scenes: set[int] = set()
    if _opted_in(root, slug):
        for path in _book_folder(root, slug).iterdir():
            picture = _picture_name(path)
            if picture:
                (scenes if picture[0] == SCENE else cases).add(picture[1])
    return cases, scenes


def load_interior_art(
    root: Path,
    slug: str,
    pack_id: str | None,
    book_tags: Iterable[str],
    art_root: Path | None = None,
    case_numbers: Iterable[int] = (),
) -> InteriorArt | None:
    """None when the book has not opted in. Everything is checked here, before any file is written.

    `book_tags` are the prop tags the book's clues call for; `case_numbers` the mysteries that
    have an opening page.
    """
    if not _opted_in(root, slug):
        return None
    book_folder = _book_folder(root, slug)
    book_assets, book_licences = read_licences(book_folder)
    if not pack_id:
        raise DesignError("Interior art needs a story book")
    openings = set(case_numbers)
    case_files, scene_files = _picture_files(book_folder)
    for number, path in sorted({**case_files, **scene_files}.items()):
        if number not in openings:
            raise DesignError(
                f"{path.name}: this book has no opening page for mystery {number}; it has "
                f"{', '.join(map(str, sorted(openings))) or 'none'}"
            )
    pack = load_pack(pack_id).pack
    cases = {
        number: _load_art(book_folder, path, book_assets)
        for number, path in sorted(case_files.items())
    }
    scenes: dict[int, _TracedArt] = {}
    character_hash = companion_hash = ""
    if scene_files:
        if pack.character is None:
            raise DesignError(
                f"Story pack {pack_id} names no series character, so its books take no case "
                "scenes (ADR 0029)"
            )
        character_hash = load_character(pack.character).folder_hash
        companion = pack.companion.id if pack.companion else None
        if companion:
            companion_hash = load_companion(companion_folder(root, slug), companion).folder_hash
        scenes = {
            number: _load_art(book_folder, path, book_assets, pack.character, companion)
            for number, path in sorted(scene_files.items())
        }

    narrative = pack.narrative
    pack_tags = (
        {*narrative.place_tags, *narrative.item_tags} & set(TAG_PROPS) if narrative else set()
    )
    folder = pack_art_folder(pack_id, art_root)
    found: dict[str, _TracedArt] = {}
    pack_licences = b""
    files = sorted(folder.glob("*.svg"))
    if files:
        assets, pack_licences = read_licences(folder)
        for path in files:
            if path.stem not in pack_tags:
                raise DesignError(
                    f"{path.name} is not named after a prop tag of {pack_id}: "
                    f"{', '.join(sorted(pack_tags)) or 'it has none'}"
                )
            found[path.stem] = _load_art(folder, path, assets)

    wanted = sorted(set(book_tags) & pack_tags)
    used = [tag for tag in wanted if tag in found]
    parts = [pack_id.encode(), book_licences, pack_licences]
    for tag in used:
        parts += [tag.encode(), *found[tag].contents]
    # Added only when there are case pictures, so a book without them keeps the hash it had.
    for number, picture in cases.items():
        parts += [f"case-{number}".encode(), *picture.contents]
    # Likewise for scenes, which also carry the character they were drawn from (ADR 0029).
    if scenes:
        parts += [b"character", character_hash.encode()]
    if companion_hash:
        parts += [b"companion", companion_hash.encode()]
    for number, picture in scenes.items():
        parts += [f"scene-{number}".encode(), *picture.contents]
    drawn = [*(found[tag] for tag in used), *cases.values(), *scenes.values()]
    return InteriorArt(
        pack=pack_id,
        folder=slug,
        art_hash=hashlib.sha256(b"\0".join(parts)).hexdigest(),
        props={tag: _tag_prop(tag, found[tag].art) for tag in used},
        missing=tuple(tag for tag in wanted if tag not in found),
        licences=tuple(item.licence_line for item in drawn),
        writer=", ".join(sorted({model for item in drawn for model in item.models})),
        cases={number: picture.art for number, picture in cases.items()},
        missing_cases=tuple(sorted(openings - set(cases) - set(scenes))),
        scenes={number: picture.art for number, picture in scenes.items()},
    )
