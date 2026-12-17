"""A book's cover design folder: designs/<slug>/ (ADR 0020).

The folder holds design.toml (template, palette, font), the art SVG, LICENCES.toml and, for
model-traced art, the reference images (ADR 0023). Loading it is the commercial-use gate: a font
that is not in the bundled catalogue, or art with no allowed licence entry, stops the build. The
check proves a licence is recorded and allows commercial print; it cannot prove the licence is
true, so each entry names its source.
"""

import hashlib
import re
import tomllib
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

from puzzlebook.core.cover_pdf import PALETTES, Palette
from puzzlebook.core.paths import book_assets
from puzzlebook.core.pdf import FONT_DIR
from puzzlebook.core.scene.svg_art import SVG_NAMESPACE, fill_seams
from puzzlebook.design.flat_style import (
    FlatStyleError,
    check_art_colours,
    check_flat_art,
    check_text_contrast,
    ray_colour,
)

DESIGN_FILE = "design.toml"
LICENCES_FILE = "LICENCES.toml"
FONT_CATALOGUE_FILE = FONT_DIR / "fonts.toml"
# Licences that allow commercial print with the file embedded in a PDF. "claude-drawn" is art
# Claude Code wrote for the book; "owner-original" is the owner's own work; "model-traced" is art
# holding objects a local image model drew and a tracer turned into vectors (ADR 0023). Art only.
MODEL_TRACED = "model-traced"
ALLOWED_LICENCES = frozenset(
    {"OFL-1.1", "CC0-1.0", "public-domain", "claude-drawn", "owner-original", MODEL_TRACED}
)
# Licences of the model weights whose output may be traced into a cover (ADR 0023).
ALLOWED_MODEL_LICENCES = frozenset({"Apache-2.0"})
REFERENCE_FOLDER = "reference"  # inside the design folder: the model images that were traced
# Keys only the "full" template reads, and "pop" keys it has no use for (ADR 0028).
FULL_ONLY_KEYS = ("title_zone", "badge", "author_ground")
NOT_ON_FULL_KEYS = ("layout", "title_tilt", "title_extrude", "badges")
# A part's scope when the model drew the whole cover layout, not one object (ADR 0028).
COMPOSITION = "composition"
# A part's scope when the model drew a whole case scene; interior art only (ADR 0029).
SCENE = "scene"
# designs/<slug>/interior/ holds a book's interior art (ADR 0024), which is no part of its cover.
INTERIOR_FOLDER = "interior"
# designs/<slug>/companion/ holds a book's companion (ADR 0032), which is no part of its cover.
COMPANION_FOLDER = "companion"
CASE_NOTES_FOLDER = "case_notes"
# designs/<slug>/video/ holds approvals and backgrounds for the video pack only (ADR 0042).
VIDEO_FOLDER = "video"
# designs/<slug>/cold_open/ holds the cold open fact sheets of video cases (ADR 0043).
COLD_OPEN_FOLDER = "cold_open"
# The six steps of the interior-palette skill; tools/image_art/greys.py traces to the same ones.
GREYS = ("#000000", "#595959", "#949494", "#C7C7C7", "#E5E5E5", "#FFFFFF")
# Files Windows and macOS drop into a folder by themselves; compared without case.
OS_FILES = frozenset({"desktop.ini", "thumbs.db", ".ds_store"})
HEX_COLOUR = re.compile(r"^#[0-9A-Fa-f]{6}$")
# Any scheme, protocol-relative URL, @import, or url(...) that is not a #fragment of this file.
OUTSIDE_REFERENCE = re.compile(
    r"javascript:|[a-z]+://|//|@import|url\(\s*(?!['\"]?#)", re.IGNORECASE
)
FORBIDDEN_TAGS = frozenset({"script", "image", "foreignObject", "iframe", "audio", "video"})


class DesignError(ValueError):
    """The design folder is missing, malformed or fails the licence gate."""


class Colours(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    background: str
    accent: str
    text: str
    on_accent: str

    @model_validator(mode="after")
    def _hex(self):
        for name, value in self.model_dump().items():
            if not HEX_COLOUR.match(value):
                raise ValueError(f"colour {name} must look like #RRGGBB, got {value!r}")
        return self


class DesignSettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    template: str
    palette: str | None = None  # a name from PALETTES, or give colours
    colours: Colours | None = None
    title_font: str = "atkinson-bold"
    subtitle: str | None = None
    art: str | None = None  # file name inside the design folder
    glow: bool = True
    dots: bool = True
    grain: bool = True
    grid: bool = True
    rays: bool = True  # the sunburst of pop and full; the four switches above are the story's
    stacked_title: bool = True  # pop only; False gives every title line one size
    # Pop only, as are the three title switches. The defaults keep the first pop look.
    layout: Literal["stack", "card-top"] = "stack"  # card-top: ribbon, art card, title below
    title_accent: bool = False  # the largest title line takes the accent colour
    title_tilt: float = Field(default=0.0, ge=-6, le=6)  # degrees; negative rises to the right
    title_extrude: bool = False  # a solid stepped shadow behind the title
    # "tight": little letter-spacing on the ribbon, author and title lines.
    type_tracking: Literal["wide", "tight"] = "wide"
    # Whole words of the book title to set on their own line, larger than the rest.
    title_emphasis: str | None = Field(default=None, min_length=1)
    # Pop and full (ADR 0023). "flat": no outlines, shadows, gradient or art card, and the build
    # checks the colours and the art. art_palette lists the art's fills, its main colour first;
    # art_clue is the one of them kept for the story clue.
    style: Literal["outlined", "flat"] = "outlined"
    art_palette: list[str] = []
    art_clue: str | None = None
    # Full only (ADR 0028). title_zone is the share of the front's height, from the top, that the
    # art leaves in the field colour.
    title_zone: float = Field(default=0.42, ge=0.30, le=0.50)
    badge: Literal["right", "left", "none"] = "right"
    # Pop only (Run D, B3): extra stickers beside the count badge. Their words come from the built
    # book: the puzzle type's name, "Solutions Included" (every built book has solution pages), and
    # "Large Print", which the build refuses on a book that is not large print (ADR 0035).
    badges: list[Literal["large-print", "format", "solutions"]] = []
    author_ground: bool = False  # a field-colour strip under the author line, over the art

    @model_validator(mode="after")
    def _style(self):
        for colour in [*self.art_palette, *([self.art_clue] if self.art_clue else [])]:
            if not HEX_COLOUR.match(colour):
                raise ValueError(f"art colour must look like #RRGGBB, got {colour!r}")
        flat_capable = self.template in ("pop", "full")
        if not flat_capable and (self.title_emphasis or self.type_tracking != "wide"):
            raise ValueError('title_emphasis and type_tracking need template = "pop" or "full"')
        self._template_keys()
        if self.style != "flat":
            return self
        if not flat_capable:
            raise ValueError('style = "flat" needs template = "pop" or "full"')
        if self.title_extrude:
            raise ValueError('style = "flat" has no shadows, so title_extrude must be false')
        if self.art is not None and not self.art_palette:
            raise ValueError('style = "flat" with art needs art_palette, the main colour first')
        return self

    def _template_keys(self) -> None:
        """Refuse keys the template would silently ignore, and a full design without its needs."""
        if self.badges and self.template != "pop":
            raise ValueError('badges need template = "pop"')
        if self.template != "full":
            extra = [key for key in FULL_ONLY_KEYS if key in self.model_fields_set]
            if extra:
                raise ValueError(f'{", ".join(extra)} need template = "full"')
            return
        extra = [key for key in NOT_ON_FULL_KEYS if key in self.model_fields_set]
        if extra:
            raise ValueError(f'template = "full" has no {", ".join(extra)}')
        if self.style != "flat" or self.art is None:
            raise ValueError('template = "full" needs style = "flat" and art (ADR 0028)')


class FontEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    file: str
    weight: int
    licence: str
    licence_file: str
    commercial_use: bool
    copyright: str
    source: str
    accessed: str


class Polish(BaseModel):
    """A polish of the local model's draft in an outside tool, which the owner ran by hand (Run D).
    The app never calls the tool. The polished picture is then traced to vectors, so the cover
    stays vector art. A cover or a thumbnail may carry one. A case scene, the series character
    and a companion may not, because their likeness records name the traced art itself."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    tool: str = Field(min_length=1)  # for example "Gemini (Nano Banana)"
    run_by: Literal["owner"]  # the owner runs the tool and returns the image
    image: str  # the polished picture, a file inside reference/
    prompt: str = Field(min_length=1)
    terms_url: str = Field(min_length=1)  # the tool's own terms page, opened before use
    terms_accessed: date

    @field_validator("terms_url")
    @classmethod
    def _https(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("terms_url must be an https address")
        return value


class ArtPart(BaseModel):
    """One thing in the art that a local image model drew: an object, or a whole composition."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(min_length=1)
    model: str
    model_licence: str
    seed: int
    prompt: str = Field(min_length=1)
    reference: str  # file name inside the design folder's reference/
    tracer: str = Field(min_length=1)  # for a redraw, who drew over the reference
    # The defaults describe every record written before ADR 0028, so those still load.
    scope: Literal["object", "composition", "scene"] = "object"
    method: Literal["trace", "redraw"] = "trace"
    character: str | None = None  # the series character the part shows (ADR 0029)
    companion: str | None = None  # the book's companion the part shows (ADR 0032)
    polish: Polish | None = None

    def made_by(self) -> str:
        how = [self.name + ":", f"{self.model},", f"{self.model_licence},", f"seed {self.seed}"]
        if self.polish:
            how[-1] += f", polished in {self.polish.tool}"
        if self.scope != "object":
            how[-1] += f", {self.scope}"
        if self.method != "trace":
            how[-1] += f", {self.method} by {self.tracer}"
        return " ".join(how)

    @field_validator("model")
    @classmethod
    def _one_line(cls, value: str) -> str:
        # The name goes into the provenance log; refused here, before a build records anything.
        if not value.strip() or value.splitlines() != [value]:
            raise ValueError("model must be a name on one line")
        return value


class Likeness(BaseModel):
    """The signed word that a composition cover (ADR 0028), a series character or a case scene
    (ADR 0029) reads like no other. Only the owner signs the first two; Claude may sign a scene
    after its own check (ADR 0030)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    checked_on: date
    checked_by: Literal["owner", "claude"]  # "claude" counts for a case scene only
    compared_with: str = Field(min_length=1)
    result: Literal["unlike"]  # a cover that reads like another is changed, not recorded

    @field_validator("compared_with")
    @classmethod
    def _says_what(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("compared_with must say what the picture was compared with")
        return value


class AssetEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str
    source: str
    licence: str
    commercial_use: bool
    part: list[ArtPart] = []  # needed for, and only for, "model-traced"
    likeness: Likeness | None = None  # needed for a composition part

    def licence_line(self) -> str:
        """The build report's line for this art file."""
        made_by = "; ".join(part.made_by() for part in self.part)
        traced = f" ({made_by})" if made_by else ""
        checked = (
            f"; likeness checked by {self.likeness.checked_by} on {self.likeness.checked_on}"
            if self.likeness
            else ""
        )
        return f"art {self.file}: {self.licence}{traced} ({self.source}){checked}"


@dataclass(frozen=True)
class CoverDesign:
    folder: Path
    settings: DesignSettings
    palette: Palette
    font: FontEntry
    art_svg: str | None
    licences: list[str]  # one human-readable line per font and art asset, for the build report
    design_hash: str  # sha256 of design.toml, LICENCES.toml, art, references and font file


def font_catalogue() -> dict[str, FontEntry]:
    data = tomllib.loads(FONT_CATALOGUE_FILE.read_text(encoding="utf-8"))
    return {entry["id"]: FontEntry.model_validate(entry) for entry in data["font"]}


def read_toml(path: Path) -> tuple[dict, bytes]:
    if not path.is_file():
        raise DesignError(f"Missing {path}")
    raw = path.read_bytes()
    try:
        return tomllib.loads(raw.decode("utf-8")), raw
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise DesignError(f"{path} is not valid TOML: {error}") from error


def read_licences(folder: Path) -> tuple[list[AssetEntry], bytes]:
    """The asset entries of a folder's LICENCES.toml, and the file's bytes for hashing."""
    path = folder / LICENCES_FILE
    data, raw = read_toml(path)
    assets = data.get("asset", [])
    # Errors give the full path: a book and its story pack each have a licence file.
    if not isinstance(assets, list):
        raise DesignError(f"{path}: asset must be a list of [[asset]] tables")
    try:
        return [AssetEntry.model_validate(item) for item in assets], raw
    except ValidationError as error:
        raise DesignError(f"{path}: {error}") from error


def find_asset(folder: Path, assets: list[AssetEntry], file_name: str) -> AssetEntry:
    """The entry for an art file, from the licence list read from `folder`."""
    entry = next((asset for asset in assets if asset.file == file_name), None)
    if entry is None:
        path = folder / LICENCES_FILE
        raise DesignError(f"{path} has no entry for the art file {file_name!r}")
    return entry


def read_view_box(root: ElementTree.Element, file_name: str) -> tuple[float, ...]:
    values = re.findall(r"-?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", root.attrib.get("viewBox", ""))
    if len(values) != 4:
        raise DesignError(f"{file_name}: the <svg> needs a viewBox of four numbers")
    return tuple(float(value) for value in values)


def check_svg(text: str) -> str:
    """Return the SVG ready to inline in HTML, or raise DesignError.

    The art is inlined into a page Edge prints with every network name unreachable, but a
    script, an outside link or a raster inside it would still break the "no outside files, vector
    only" promise, so all of them are refused rather than stripped.
    """
    text = re.sub(r"^\s*<\?xml[^>]*\?>", "", text)
    if re.search(r"<!(DOCTYPE|ENTITY)", text, re.IGNORECASE):
        raise DesignError("The art SVG may not declare a DOCTYPE or an ENTITY")
    try:
        root = ElementTree.fromstring(text)
    except ElementTree.ParseError as error:
        raise DesignError(f"The art SVG is not valid XML: {error}") from error
    for element in root.iter():
        if not isinstance(element.tag, str):
            continue
        namespace, _, name = element.tag.removeprefix("{").partition("}")
        if namespace != SVG_NAMESPACE:
            raise DesignError(f"The art SVG holds a non-SVG element {element.tag!r}")
        if name in FORBIDDEN_TAGS:
            raise DesignError(f"The art SVG may not hold <{name}> (vector shapes only)")
        for attribute, value in element.attrib.items():
            local = attribute.rpartition("}")[2].lower()
            if local.startswith("on"):
                raise DesignError(f"The art SVG has an event attribute {local!r}")
            if local == "href" and not value.startswith("#"):
                raise DesignError("The art SVG links outside itself; only #id links are allowed")
            if OUTSIDE_REFERENCE.search(value):
                raise DesignError(f"The art SVG attribute {local!r} points outside the file")
        if name == "style" and OUTSIDE_REFERENCE.search(element.text or ""):
            raise DesignError("The art SVG <style> points outside the file")
    if root.tag != f"{{{SVG_NAMESPACE}}}svg":
        raise DesignError("The art file must have <svg> as its root element")
    return text


def check_parts(folder: Path, entry: AssetEntry, require_likeness: bool = True) -> list[bytes]:
    """The model-art gate: return the reference images' bytes, or raise DesignError. Only staging,
    which runs before the owner has checked anything, leaves the likeness record out."""
    if entry.licence != MODEL_TRACED:
        if entry.part:
            raise DesignError(
                f"Art {entry.file!r} lists model parts, so its licence must be {MODEL_TRACED!r}, "
                f"not {entry.licence!r}"
            )
        return []
    if not entry.part:
        raise DesignError(
            f"Art {entry.file!r} is {MODEL_TRACED!r} and needs one [[asset.part]] per traced object"
        )
    references = []
    for part in entry.part:
        if part.model_licence not in ALLOWED_MODEL_LICENCES:
            raise DesignError(
                f"Part {part.name!r}: model licence {part.model_licence!r} is not allowed; "
                f"allowed: {', '.join(sorted(ALLOWED_MODEL_LICENCES))}"
            )
        path = folder / REFERENCE_FOLDER / part.reference
        # A plain file name only, as for the art.
        if Path(part.reference).name != part.reference or not path.is_file():
            raise DesignError(
                f"Part {part.name!r}: reference must be the name of a file inside "
                f"{folder / REFERENCE_FOLDER}: {part.reference!r}"
            )
        references.append(path.read_bytes())
        if part.polish is not None:
            references.append(_polished_image(folder, part))
    whole = {part.scope for part in entry.part} & {COMPOSITION, SCENE}
    if require_likeness and entry.likeness is None and whole:
        record = "ADR 0028" if COMPOSITION in whole else "ADR 0029, ADR 0030"
        raise DesignError(
            f"Art {entry.file!r} holds a model {' and '.join(sorted(whole))} and needs a "
            f"signed [asset.likeness] record ({record})"
        )
    if COMPOSITION in whole and entry.likeness and entry.likeness.checked_by != "owner":
        raise DesignError(
            f"Art {entry.file!r} holds a model composition, so only the owner may sign its "
            "[asset.likeness] record (ADR 0028)"
        )
    return references


def _polished_image(folder: Path, part: ArtPart) -> bytes:
    """The polished picture of a part, kept with its reference so the design hash covers it."""
    assert part.polish is not None
    if part.scope == SCENE or part.character or part.companion:
        raise DesignError(
            f"Part {part.name!r}: a polish is allowed on a cover or a thumbnail only, not on a "
            "case scene, the series character or a companion"
        )
    path = folder / REFERENCE_FOLDER / part.polish.image
    if Path(part.polish.image).name != part.polish.image or not path.is_file():
        raise DesignError(
            f"Part {part.name!r}: polish image must be the name of a file inside "
            f"{folder / REFERENCE_FOLDER}: {part.polish.image!r}"
        )
    return path.read_bytes()


def has_cover_design(folder: Path) -> bool:
    """True for a design folder, unless all it holds is the book's interior art (ADR 0024), its
    companion (ADR 0032), its case notes (ADR 0038), its video art (ADR 0042) and its cold open
    sheets (ADR 0043)."""
    if not folder.is_dir():
        return False
    names = {path.name for path in folder.iterdir() if path.name.casefold() not in OS_FILES}
    other = {INTERIOR_FOLDER, COMPANION_FOLDER, CASE_NOTES_FOLDER, VIDEO_FOLDER, COLD_OPEN_FOLDER}
    return not names or bool(names - other)


def resolve_design(
    design_arg: Path | None, template_arg: str | None, root: Path, slug: str
) -> CoverDesign | None:
    """The design folder to use, or None for a plain template.

    An explicit folder always wins. Otherwise designs/<slug> is used when it exists and no template
    was named, so naming a template is how a book opts out of its design folder.
    """
    folder = design_arg or book_assets(root, slug)
    if design_arg is not None or (template_arg is None and has_cover_design(folder)):
        return load_design(folder)
    if template_arg is None:
        raise DesignError("give --template, or a design folder at designs/<slug> (ADR 0020)")
    return None


def load_design(folder: Path) -> CoverDesign:
    folder = Path(folder)
    if not folder.is_dir():
        raise DesignError(f"Design folder not found: {folder}")
    raw_settings, design_bytes = read_toml(folder / DESIGN_FILE)
    try:
        settings = DesignSettings.model_validate(raw_settings)
    except ValidationError as error:
        raise DesignError(f"{DESIGN_FILE}: {error}") from error

    if settings.colours is not None:
        palette = Palette(**settings.colours.model_dump())
    elif settings.palette in PALETTES:
        palette = PALETTES[settings.palette]
    else:
        raise DesignError(
            f"{DESIGN_FILE} needs a palette from {', '.join(PALETTES)} or a [colours] table"
        )

    fonts = font_catalogue()
    font = fonts.get(settings.title_font)
    if font is None:
        raise DesignError(
            f"Font {settings.title_font!r} is not a bundled, licensed font; choose from "
            f"{', '.join(sorted(fonts))}"
        )
    if not (font.commercial_use and font.licence in ALLOWED_LICENCES - {MODEL_TRACED}):
        raise DesignError(f"Font {font.id!r} is not cleared for commercial print")
    font_path = FONT_DIR / font.file
    if not font_path.is_file() or not (FONT_DIR / font.licence_file).is_file():
        raise DesignError(f"Font {font.id!r} is missing its file or licence text in assets/fonts")
    lines = [f"font {font.id}: {font.licence}, {font.copyright} ({font.source})"]

    if settings.style == "flat":
        try:
            check_text_contrast(palette, settings.title_accent)
            if settings.template == "full" and settings.rays:
                # Words stand on the wedges too, and the pixel check sees only the art.
                wedge = replace(palette, background=ray_colour(palette.background))
                check_text_contrast(wedge, settings.title_accent)
            if settings.art_palette:
                check_art_colours(palette, settings.art_palette, settings.art_clue)
        except FlatStyleError as error:
            raise DesignError(str(error)) from error

    art_svg = None
    licence_bytes = b""
    parts = [design_bytes, font_path.read_bytes()]
    if settings.art is not None:
        art_path = folder / settings.art
        # A plain file name only, so a design cannot read a file from outside its folder.
        if Path(settings.art).name != settings.art or not art_path.is_file():
            raise DesignError(f"art must be the name of a file inside {folder}: {settings.art!r}")
        assets, licence_bytes = read_licences(folder)
        entry = find_asset(folder, assets, settings.art)
        if entry.licence not in ALLOWED_LICENCES or not entry.commercial_use:
            raise DesignError(
                f"Art {entry.file!r} is not cleared for commercial print "
                f"(licence {entry.licence!r}); allowed: {', '.join(sorted(ALLOWED_LICENCES))}"
            )
        if any(part.scope == SCENE for part in entry.part):
            raise DesignError(f"Cover art {entry.file!r} may not hold a case {SCENE} (ADR 0029)")
        reference_bytes = check_parts(folder, entry)
        art_bytes = art_path.read_bytes()
        art_svg = check_svg(art_bytes.decode("utf-8"))
        if settings.style == "flat":
            try:
                check_flat_art(art_svg, settings.art_palette)
            except FlatStyleError as error:
                raise DesignError(str(error)) from error
        # After the checks, which judge the file as it is on disk.
        art_svg = fill_seams(art_svg)
        parts += [licence_bytes, art_bytes, *reference_bytes]
        lines.append(entry.licence_line())
    digest = hashlib.sha256(b"\0".join(parts)).hexdigest()
    return CoverDesign(folder, settings, palette, font, art_svg, lines, digest)
