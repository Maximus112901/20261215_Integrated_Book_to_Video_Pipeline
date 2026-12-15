"""Which look a case gets (ADR 0016): the palette library, the book themes, the case's
`theme.json` and the contrast rule. Nothing here names a book or a case: the config files do.
"""

import json
import re
from dataclasses import dataclass, replace

from kdp_longform.application.strict_json import ObjectReader, loads_strict
from kdp_longform.domain.book import Book, is_valid_slug
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.settings import CaseLookSettings, ThemeSkin
from kdp_longform.domain.story import Mystery

COLOUR = re.compile(r"#[0-9a-fA-F]{6}")
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")
FRAME_STYLES = ("curtain", "wood", "rope", "brass", "bunting")
CARD_COLOURS = ("board_paper", "grid_line", "letter", "highlight", "clue_highlight")
CARD_ALPHAS = ("highlight_alpha", "clue_highlight_alpha")


@dataclass(frozen=True)
class Palette:
    name: str
    base: str
    mid: str
    accent: str
    text: str


@dataclass(frozen=True)
class PaletteLibrary:
    palettes: dict[str, Palette]
    card: dict[str, str]  # the grid card never changes between cases
    alphas: dict[str, int]
    fonts: dict[str, str]
    low_time: str


@dataclass(frozen=True)
class Family:
    name: str
    motif: str
    mist: bool
    case_notes: bool
    settings: dict[str, str]  # setting type -> palette
    spare: tuple[str, ...]


@dataclass(frozen=True)
class BookTheme:
    family: Family
    case_prefix: str
    max_video_cases: int
    video_mysteries: tuple[int, ...]  # empty: not chosen yet, only the count is capped


@dataclass(frozen=True)
class SettingType:
    keywords: tuple[str, ...]
    frame: str
    props: tuple[str, ...]


@dataclass(frozen=True)
class BookThemes:
    books: dict[str, BookTheme]
    settings: dict[str, SettingType]
    default_setting: str
    prop_words: dict[str, str]
    role_words: dict[str, str]


@dataclass(frozen=True)
class CaseTheme:
    """`cases/<case_slug>/theme.json`. The owner may edit it before the render."""

    book_slug: str
    mystery: int
    setting_type: str
    palette: str
    frame_style: str
    motif: str
    opening_props: tuple[str, ...]
    puzzle_props: tuple[tuple[str, ...], ...]  # per video puzzle, in order
    suspect_props: dict[str, str]  # suspect name -> prop of the portrait


def _colour(reader: ObjectReader, key: str) -> str:
    return reader.text(key, pattern=COLOUR)


def _table(reader: ObjectReader, key: str) -> dict[str, str]:
    child = reader.object(key)
    found = {name: child.text(name) for name in child.names()}
    child.finish()
    return found


def parse_palettes(text: str) -> PaletteLibrary:
    reader = ObjectReader(loads_strict(text), "$")
    if reader.integer("format_version") != 1:
        raise PackError("$.format_version", "only format_version 1 is supported")
    card_reader = reader.object("card")
    card = {key: _colour(card_reader, key) for key in CARD_COLOURS}
    alphas = {key: card_reader.integer(key, minimum=0, maximum=255) for key in CARD_ALPHAS}
    card_reader.finish()
    fonts_reader = reader.object("fonts")
    fonts = {role: fonts_reader.text(role) for role in ("letter", "body", "heading")}
    fonts_reader.finish()
    low_time = _colour(reader, "low_time")
    listed = reader.object("palettes")
    palettes = {}
    for name in listed.names():
        item = listed.object(name)
        palettes[name] = Palette(
            name, *(_colour(item, key) for key in ("base", "mid", "accent", "text"))
        )
        item.finish()
    listed.finish()
    reader.finish()
    return PaletteLibrary(palettes, card, alphas, fonts, low_time)


def theme_for_book(book_theme: BookTheme | None, book: Book) -> BookTheme | None:
    """For a book that came as case packs, the factory's marks say which cases are filmed
    (ADR 0017). A config entry that disagrees with them is an error, never overruled."""
    if book_theme is None or not book.filmed:
        return book_theme
    where = f"book-themes.json: $.books.{book.slug}"
    if book_theme.video_mysteries and set(book_theme.video_mysteries) != set(book.filmed):
        raise PackError(
            f"{where}.video_mysteries",
            f"differs from the cases the factory marked video {list(book.filmed)}: make it []",
        )
    if len(book.filmed) > book_theme.max_video_cases:
        raise PackError(
            f"{where}.max_video_cases",
            f"the factory marked {len(book.filmed)} cases video, "
            f"the cap is {book_theme.max_video_cases}",
        )
    return replace(book_theme, video_mysteries=book.filmed)


def parse_book_themes(text: str, library: PaletteLibrary) -> BookThemes:
    reader = ObjectReader(loads_strict(text), "$")
    if reader.integer("format_version") != 1:
        raise PackError("$.format_version", "only format_version 1 is supported")
    families_reader = reader.object("families")
    families = {}
    for name in families_reader.names():
        item = families_reader.object(name)
        family = Family(
            name,
            item.text("motif", allow_empty=True),
            item.boolean("mist"),
            item.boolean("case_notes"),
            _table(item, "settings"),
            tuple(item.texts("spare")),
        )
        item.finish()
        used = set(family.settings.values()) | set(family.spare)
        unknown = sorted(used - set(library.palettes))
        if unknown:
            raise PackError(item.path, f"unknown palettes {unknown}")
        families[name] = family
    families_reader.finish()
    books_reader = reader.object("books")
    books = {}
    for slug in books_reader.names():
        item = books_reader.object(slug)
        family_name = item.text("family")
        if family_name not in families:
            raise PackError(f"{item.path}.family", f"unknown family {family_name!r}")
        theme = BookTheme(
            families[family_name],
            item.text("case_prefix", pattern=SLUG),
            item.integer("max_video_cases", minimum=1),
            tuple(item.integers("video_mysteries", minimum=1)),
        )
        item.finish()
        if len(set(theme.video_mysteries)) > theme.max_video_cases:
            raise PackError(f"{item.path}.video_mysteries", "more cases than max_video_cases")
        books[slug] = theme
    books_reader.finish()
    settings_reader = reader.object("settings")
    settings = {}
    for name in settings_reader.names():
        item = settings_reader.object(name)
        settings[name] = SettingType(
            tuple(item.texts("keywords")),
            item.choice("frame", FRAME_STYLES),
            tuple(item.texts("props")),
        )
        item.finish()
    settings_reader.finish()
    default = reader.text("default_setting")
    if default not in settings:
        raise PackError("$.default_setting", f"unknown setting {default!r}")
    themes = BookThemes(
        books, settings, default, _table(reader, "prop_words"), _table(reader, "role_words")
    )
    reader.finish()
    return themes


def parse_theme(text: str, library: PaletteLibrary, themes: BookThemes) -> CaseTheme:
    reader = ObjectReader(loads_strict(text), "$")
    if reader.integer("format_version") != 1:
        raise PackError("$.format_version", "only format_version 1 is supported")
    book_slug = reader.text("book_slug")
    if not is_valid_slug(book_slug):
        raise PackError("$.book_slug", "is not a slug")
    mystery = reader.integer("mystery", minimum=1)
    setting_type = reader.choice("setting_type", tuple(themes.settings))
    palette = reader.choice("palette", tuple(library.palettes))
    frame_style = reader.choice("frame_style", FRAME_STYLES)
    # The motif names a file, so only a motif that a family declares is accepted.
    motifs = sorted({"", *(book.family.motif for book in themes.books.values())})
    motif = reader.text("motif", allow_empty=True)
    if motif not in motifs:
        raise PackError("$.motif", f"must be one of {motifs}")
    opening = tuple(reader.texts("opening_props"))
    puzzles = reader.array_of_text_lists("puzzle_props")
    suspects = _table(reader, "suspect_props")
    reader.finish()
    return CaseTheme(
        book_slug,
        mystery,
        setting_type,
        palette,
        frame_style,
        motif,
        opening,
        puzzles,
        suspects,
    )


def theme_text(theme: CaseTheme) -> str:
    document = {
        "format_version": 1,
        "book_slug": theme.book_slug,
        "mystery": theme.mystery,
        "setting_type": theme.setting_type,
        "palette": theme.palette,
        "frame_style": theme.frame_style,
        "motif": theme.motif,
        "opening_props": list(theme.opening_props),
        "puzzle_props": [list(props) for props in theme.puzzle_props],
        "suspect_props": theme.suspect_props,
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def case_slug(prefix: str, mystery: int, port: str) -> str:
    place = re.sub(r"[^a-z0-9]+", "-", port.casefold()).strip("-")
    place = place.removeprefix("the-")
    return f"{prefix}-{mystery}-{place}"[:60].strip("-")


def _has(text: str, word: str) -> bool:
    """`word` at the start of a word of `text`, so "stair" matches "stairs" and "inn" does not
    match "beginning"."""
    return re.search(rf"(?<![a-z]){re.escape(word.strip())}", text) is not None


def _matches(text: str, words: dict[str, str]) -> list[str]:
    folded = text.casefold()
    found = []
    # Longer phrases first. A match is used up, so "ghost light" does not also count as "light".
    for key in sorted(words, key=len, reverse=True):
        if _has(folded, key):
            found.append(words[key])
            folded = folded.replace(key.strip(), " ")
    return list(dict.fromkeys(found))


def setting_of(themes: BookThemes, texts: list[str]) -> tuple[str, bool]:
    """The setting type whose keywords the texts say most, and False when none matched. The
    first text (the place of the case) counts three times."""
    weighted = [texts[0]] * 3 + texts[1:] if texts else []
    scores = {
        name: sum(_has(text.casefold(), word) for text in weighted for word in item.keywords)
        for name, item in themes.settings.items()
    }
    best = max(scores, key=scores.__getitem__)
    return (best, True) if scores[best] else (themes.default_setting, False)


def pick_palette(family: Family, setting_type: str, previous: str) -> str:
    """The family's palette for the setting, never the palette of the previous video."""
    wanted = [family.settings.get(setting_type, ""), *family.spare, *family.settings.values()]
    for name in wanted:
        if name and name != previous:
            return name
    raise PackError("palette", f"family {family.name!r} has no palette but {previous!r}")


def choose_theme(
    book: Book,
    mystery: Mystery,
    puzzle_titles: list[str],
    themes: BookThemes,
    notes: str,
    previous_palette: str,
) -> tuple[CaseTheme, list[str]]:
    """The theme of a case from the data it already has, and what had to be guessed.
    `notes` is the text of `case-notes.md`, or "". It is only a source of more keywords.
    The case notes of the pack come first: what they state is not guessed."""
    book_theme = themes.books.get(book.slug)
    if book_theme is None:
        raise PackError("book", f"add {book.slug} to config/book-themes.json first")
    guesses: list[str] = []
    place = f"{mystery.port} {mystery.notes.setting}" if mystery.notes else mystery.port
    setting_type, matched = setting_of(themes, [place, notes, *puzzle_titles])
    how = "keywords in the place, notes and puzzle titles" if matched else "no keyword matched"
    guesses.append(f"Setting type `{setting_type}` ({how}).")
    setting = themes.settings[setting_type]
    puzzle_props = []
    for number, title in enumerate(puzzle_titles, start=1):
        found = _matches(title, themes.prop_words)
        if not found:
            guesses.append(f"Puzzle {number} `{title}`: no prop word matched. Setting props used.")
        spare = [prop for prop in setting.props if prop not in found]
        turn = number % max(1, len(spare))
        puzzle_props.append(tuple((found + spare[turn:] + spare[:turn])[:3]))
    suspect_props = {}
    for suspect in mystery.suspects:
        found = _matches(suspect, themes.role_words)
        suspect_props[suspect] = found[0] if found else "none"
        looks = "no prop (unknown role)" if not found else f"prop `{found[0]}`"
        # A format 4 book draws its suspects from the pack, so nothing about them is invented.
        if book.format_version < 4:
            guesses.append(f"Suspect `{suspect}`: {looks}. Hair and clothes colour are invented.")
    guesses.append("Room looks are invented from the puzzle titles.")
    theme = CaseTheme(
        book.slug,
        mystery.number,
        setting_type,
        pick_palette(book_theme.family, setting_type, previous_palette),
        setting.frame,
        book_theme.family.motif,
        setting.props[:3],
        tuple(puzzle_props),
        suspect_props,
    )
    return theme, guesses


def missing_inputs_text(slug: str, guesses: list[str]) -> str:
    lines = [
        f"# Missing inputs: {slug}",
        "",
        "The tool guessed these. Correct them in `theme.json` or `case-notes.md`.",
        "",
        *(f"- {guess}" for guess in guesses),
    ]
    return "\n".join(lines) + "\n"


def case_notes_template(mystery: Mystery, *, historical: bool) -> str:
    era = " and the year or era" if historical else ""
    rooms = "\n".join(f"- {place}: " for place in mystery.places)
    outfit = " (period clothing)" if historical else ""
    suspects = "\n".join(f"- {name}: " for name in mystery.suspects)
    return (
        f"# Case notes: {mystery.port}\n\n"
        f"## Setting\n\nThe location in 1 or 2 lines, plus the mood, the time of day{era}.\n\n"
        f"## Rooms/places\n\nOne visual line each.\n\n{rooms}\n\n"
        f"## Suspects\n\nRole, one visual trait, one prop{outfit}.\n\n{suspects}\n\n"
        "## Victim\n\nWho they were, in one line.\n\n"
        "## Recurring character moment\n\nOnly if the book has one.\n"
    )


def filled_notes(notes: str, mystery: Mystery) -> str:
    """The notes the owner wrote: the lines that differ from the blank template."""
    blank = set(case_notes_template(mystery, historical=True).splitlines())
    blank |= set(case_notes_template(mystery, historical=False).splitlines())
    return "\n".join(line for line in notes.splitlines() if line not in blank)


# ----- colours -------------------------------------------------------------------------------


def _rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def _hex(rgb) -> str:
    return "#" + "".join(f"{round(channel):02x}" for channel in rgb)


def mix(first: str, second: str, share: float) -> str:
    """`share` of the way from `first` to `second`."""
    return _hex(a + (b - a) * share for a, b in zip(_rgb(first), _rgb(second), strict=True))


def luminance(colour: str) -> float:
    """WCAG 2.2 relative luminance."""

    def linear(channel: int) -> float:
        value = channel / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in _rgb(colour))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def case_skin(library: PaletteLibrary, name: str) -> ThemeSkin:
    """The theme the composers draw with. The grid card keys are the same for every palette."""
    palette = library.palettes[name]
    panel = mix(palette.base, "#000000", 0.2)
    colors = {
        **library.card,
        "background_top": palette.mid,
        "background_bottom": palette.base,
        "panel": panel,
        "text": palette.text,
        "text_dim": mix(palette.text, panel, 0.16),
        "accent": palette.accent,
        "bar_back": mix(palette.base, "#000000", 0.6),
        "bar_fill": palette.accent,
        "bar_low": library.low_time,
    }
    return ThemeSkin(name, colors, dict(library.alphas), dict(library.fonts))


@dataclass(frozen=True)
class ContrastResult:
    pair: str
    ratio: float
    needed: float

    @property
    def passes(self) -> bool:
        return self.ratio >= self.needed


def contrast_results(skin: ThemeSkin, look: CaseLookSettings) -> list[ContrastResult]:
    """Every text colour on its panel, at the worst case: a white spot of the backdrop, darkened
    as far as the config dims it, showing through the panel."""
    behind = _hex([255 * max(look.round_dim, look.screen_dim)] * 3)
    ground = mix(behind, skin.colors["panel"], look.panel_alpha / 255)
    pairs = (
        ("word list", "text", look.puzzle_contrast),
        ("found words", "text_dim", look.puzzle_contrast),
        ("timer", "text", look.puzzle_contrast),
        ("low timer", "bar_low", look.puzzle_contrast),
        ("headings", "accent", look.text_contrast),
        ("small print", "text_dim", look.text_contrast),
    )
    return [
        ContrastResult(label, contrast(skin.colors[colour], ground), needed)
        for label, colour, needed in pairs
    ]
