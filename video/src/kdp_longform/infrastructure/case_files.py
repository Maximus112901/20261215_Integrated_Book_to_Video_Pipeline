"""The files of `cases/<case_slug>/` (ADR 0016): the theme, the case notes, the guesses and the art.

`theme.json` is the source. The art is drawn from it again whenever it or the drawing code changes,
so the owner may edit the file and render.
"""

import hashlib
import itertools
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from kdp_longform.application import packaging as pack
from kdp_longform.application.case_theme import (
    BookThemes,
    CaseTheme,
    PaletteLibrary,
    case_notes_template,
    case_skin,
    case_slug,
    choose_theme,
    filled_notes,
    missing_inputs_text,
    parse_book_themes,
    parse_palettes,
    parse_theme,
    theme_text,
)
from kdp_longform.application.release_settings import Expression
from kdp_longform.domain import figure
from kdp_longform.domain.acting import card_key, dog_key
from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.book import Book
from kdp_longform.domain.case_look import CaseLook, with_room
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.pose import motif_puzzles
from kdp_longform.domain.settings import ThemeSkin
from kdp_longform.domain.story import Mystery
from kdp_longform.infrastructure import case_art, figure_composer, portraits, prop_shapes
from kdp_longform.infrastructure.licensed_files import LicensedFolder
from kdp_longform.infrastructure.thumbnail_detective import build_figure

FIGURE_HEIGHT = 1400  # tall enough for the close crop of a clue scene
DOG_HEIGHT = 600  # drawn larger than any screen shows it, then scaled down
RELEASE_LOG = "release-log.csv"


@dataclass(frozen=True)
class ThemeConfig:
    library: PaletteLibrary
    themes: BookThemes


@dataclass(frozen=True)
class RigFace:
    """How the thumbnail settings draw the detective's face."""

    expressions: dict[str, Expression]
    brow_box: tuple[float, ...]
    pupil_fill: str


def load_theme_config(root: Path) -> ThemeConfig:
    library = parse_palettes((root / "config" / "palettes.json").read_text(encoding="utf-8"))
    text = (root / "config" / "book-themes.json").read_text(encoding="utf-8")
    return ThemeConfig(library, parse_book_themes(text, library))


def release_rows(root: Path) -> list[dict[str, str]]:
    log = root / "output" / RELEASE_LOG
    if not log.is_file():
        return []
    return pack.parse_release_log(log.read_text(encoding="utf-8"))


def find_mystery_of(book: Book, number: int) -> Mystery:
    mystery = book.story.mystery(number) if book.story else None
    if mystery is None:
        raise PlanError(f"{book.slug} has no mystery {number}")
    return mystery


def case_folder(root: Path, config: ThemeConfig, book: Book, number: int) -> Path | None:
    """The folder of one case, or None for a book with no entry in `book-themes.json`."""
    book_theme = config.themes.books.get(book.slug)
    if book_theme is None:
        return None
    mystery = find_mystery_of(book, number)
    return root / "cases" / case_slug(book_theme.case_prefix, number, mystery.port)


def has_theme(root: Path, config: ThemeConfig, book: Book, number: int) -> bool:
    folder = case_folder(root, config, book, number)
    return folder is not None and (folder / "theme.json").is_file()


def _puzzle_titles(book: Book, number: int) -> list[str]:
    return [p.subtheme for p in book.puzzles if p.case and p.case.mystery == number]


def write_notes_templates(root: Path, config: ThemeConfig, book: Book) -> list[Path]:
    """A blank `case-notes.md` for each case of a book whose family asks for one. A file that is
    already there stays as it is."""
    book_theme = config.themes.books.get(book.slug)
    if book_theme is None or book.story is None or not book_theme.family.case_notes:
        return []
    written = []
    for mystery in book.story.mysteries:
        folder = case_folder(root, config, book, mystery.number)
        notes = folder / "case-notes.md"
        if notes.is_file():
            continue
        folder.mkdir(parents=True, exist_ok=True)
        historical = book_theme.family.name == "historical"
        notes.write_text(case_notes_template(mystery, historical=historical), encoding="utf-8")
        written.append(notes)
    return written


def write_theme(
    root: Path, config: ThemeConfig, book: Book, number: int, *, episode: str = "", force=False
) -> tuple[Path, CaseTheme, list[str]]:
    """Choose the theme of a case and write `theme.json` and `missing-inputs.md`."""
    mystery = find_mystery_of(book, number)
    folder = case_folder(root, config, book, number)
    if folder is None:
        raise PlanError(f"add {book.slug} to config/book-themes.json first")
    target = folder / "theme.json"
    if target.is_file() and not force:
        raise PlanError(f"{target} exists. Pass --force to choose the theme again")
    notes_file = folder / "case-notes.md"
    notes = ""
    if notes_file.is_file():
        notes = filled_notes(notes_file.read_text(encoding="utf-8"), mystery)
    theme, guesses = choose_theme(
        book,
        mystery,
        _puzzle_titles(book, number),
        config.themes,
        notes,
        previous_palette(root, book.slug, episode),
    )
    folder.mkdir(parents=True, exist_ok=True)
    target.write_text(theme_text(theme), encoding="utf-8")
    missing = folder / "missing-inputs.md"
    missing.write_text(missing_inputs_text(folder.name, guesses), encoding="utf-8")
    return folder, theme, guesses


def previous_palette(root: Path, book_slug: str, episode: str) -> str:
    rows = pack.earlier_rows(release_rows(root), book_slug, episode)
    return rows[-1].get("palette", "") if rows else ""


def read_theme(folder: Path, config: ThemeConfig, book: Book, number: int) -> CaseTheme:
    theme = parse_theme(
        (folder / "theme.json").read_text(encoding="utf-8"), config.library, config.themes
    )
    mystery = find_mystery_of(book, number)
    problems = []
    if (theme.book_slug, theme.mystery) != (book.slug, number):
        problems.append("it names another book or mystery")
    if set(theme.suspect_props) != set(mystery.suspects):
        problems.append("suspect_props does not name exactly the suspects")
    if len(theme.puzzle_props) != len(_puzzle_titles(book, number)):
        problems.append("puzzle_props needs one list for each puzzle")
    if problems:
        raise PlanError(f"{folder.name}/theme.json: {', '.join(problems)}")
    return theme


def load_case_look(
    root: Path,
    config: ThemeConfig,
    book: Book,
    number: int,
    *,
    episode: str,
    seed: int,
    stage_size: tuple[int, int],
    rig: CharacterRig | None,
    face: RigFace,
    date: str,
    suspects: Sequence[CharacterRig] = (),
    portrait_window: tuple[float, float] = (0.0, 1.0),
    room: str = "",
    room_behind_puzzles: bool = True,
    companion: CharacterRig | None = None,
    dog_pose: str = "",
    motion_steps: int = 1,
    breathe_px: float = 0.0,
    culprit_expression: str = "neutral",
) -> tuple[CaseLook, ThemeSkin] | None:
    """The look of a case, or None when the case has no `theme.json`."""
    if not has_theme(root, config, book, number):
        return None
    folder = case_folder(root, config, book, number)
    theme = read_theme(folder, config, book, number)
    if theme.palette == previous_palette(root, book.slug, episode):
        raise PlanError(
            f"{folder.name}: palette {theme.palette!r} is the palette of the previous video. "
            "Change it in theme.json"
        )
    if rig is None:
        raise PlanError("a themed case needs the detective drawing. Do not pass --no-art")
    mystery = find_mystery_of(book, number)
    # From format 4 the book brings its own suspect figures, and this tool draws neither
    # portraits nor a dog of its own (ADR 0018). A format 5 book also brings the dog and a room.
    own_figures = book.format_version >= 4
    art = _draw_case_art(
        root, folder, theme, config, mystery, stage_size, date, own_figures=own_figures
    )
    puzzle_count = len(theme.puzzle_props)
    motif = art.get("motif", "")
    card_states: dict[str, dict[str, str]] = {}
    body_states: dict[str, dict[str, str]] = {}
    if own_figures:
        body_states = _suspect_figures(root, mystery, suspects, culprit_expression, breathe_px)
        palette = config.library.palettes[theme.palette]
        card_states = _suspect_cards(root, palette, mystery, suspects, portrait_window, breathe_px)
        still = card_key(False, False, False)
        faces = {name: states[still] for name, states in card_states.items()}
    else:
        faces = {name: art[f"portrait-{i}"] for i, name in enumerate(mystery.suspects)}
    drawn = tuple(art[f"backdrop-{i}"] for i in range(puzzle_count + 1))
    dog_states: dict[str, str] = {}
    if companion is not None:
        dog_states = _dog_states(root, companion, dog_pose, motion_steps)
        motif = dog_states[dog_key(0, False)]
    look = CaseLook(
        folder.name,
        theme.palette,
        theme.setting_type,
        theme.frame_style,
        backdrops=with_room(drawn, room, room_behind_puzzles),
        portraits=faces,
        motif=motif,
        motif_puzzles=motif_puzzles(puzzle_count, seed) if motif else (),
        figures=_detective_figures(root, rig, face),
        detective=rig if rig.character.poses and rig.character.expressions else None,
        face_names={
            name: item.pack_expression
            for name, item in face.expressions.items()
            if item.pack_expression
        },
        dog_states=dog_states,
        card_states=card_states,
        body_states=body_states,
        suspect_props=dict(theme.suspect_props),
    )
    return look, case_skin(config.library, theme.palette)


def _stamp(theme: CaseTheme, config: ThemeConfig, stage_size, motif_file: Path | None) -> str:
    """Changes when anything the art is drawn from changes."""
    digest = hashlib.sha256()
    digest.update(theme_text(theme).encode())
    mist = config.themes.books[theme.book_slug].family.mist
    digest.update(repr((stage_size, config.library.palettes[theme.palette], mist)).encode())
    for module in (case_art, portraits, prop_shapes):
        digest.update(Path(module.__file__).read_bytes())
    if motif_file:
        digest.update(motif_file.read_bytes())
    return digest.hexdigest()


def _owner_motif(root: Path, motif: str) -> Path | None:
    """A drawing the owner supplied for the recurring character. It passes the licence gate."""
    folder = root / "input" / "art" / "motifs"
    if not motif or not (folder / f"{motif}.png").is_file():
        return None
    return LicensedFolder(folder).path(f"{motif}.png")


def _draw_case_art(
    root: Path,
    folder: Path,
    theme: CaseTheme,
    config: ThemeConfig,
    mystery: Mystery,
    stage_size: tuple[int, int],
    date: str,
    *,
    own_figures: bool = False,
) -> dict[str, str]:
    """Draw the case's backdrops, portraits and recurring character into `art/`, once. With
    `own_figures` the book supplies the figures, so only the backdrops are drawn."""
    art = folder / "art"
    motif = "" if own_figures else theme.motif
    portrait_count = 0 if own_figures else len(mystery.suspects)
    owner_motif = _owner_motif(root, motif)
    names = [f"backdrop-{i}" for i in range(len(theme.puzzle_props) + 1)]
    names += [f"portrait-{i}" for i in range(portrait_count)]
    if motif and not owner_motif:
        names.append("motif")
    stamp_file = art / "stamp.txt"
    stamp = _stamp(theme, config, stage_size, owner_motif)
    current = stamp_file.is_file() and stamp_file.read_text(encoding="utf-8") == stamp
    if not current or not all((art / f"{name}.png").is_file() for name in names):
        art.mkdir(parents=True, exist_ok=True)
        palette = config.library.palettes[theme.palette]
        mist = config.themes.books[theme.book_slug].family.mist
        for number, props in enumerate((theme.opening_props, *theme.puzzle_props)):
            picture = case_art.backdrop(
                stage_size, palette, props, f"{folder.name}-{number}", mist=mist
            )
            picture.save(art / f"backdrop-{number}.png")
        for slot, suspect in enumerate(mystery.suspects[:portrait_count]):
            picture = portraits.portrait(palette, slot, theme.suspect_props[suspect])
            picture.save(art / f"portrait-{slot}.png")
        if "motif" in names:
            case_art.ghost_dog().save(art / "motif.png")
        _write_licences(art, names, date)
        stamp_file.write_text(stamp, encoding="utf-8")
    cleared = LicensedFolder(art)
    paths = {name: str(cleared.path(f"{name}.png")) for name in names}
    if owner_motif:
        paths["motif"] = str(owner_motif)
    return paths


def _write_licences(art: Path, names: Sequence[str], date: str) -> None:
    entries = [
        "[[file]]\n"
        f"path = {json.dumps(name + '.png')}\n"
        'licence = "Own work, drawn by this tool\'s code"\n'
        'source = "kdp_longform theme art"\n'
        "commercial_use = true\n"
        f"accessed = {json.dumps(date)}\n"
        for name in names
    ]
    (art / "LICENCES.toml").write_text("\n".join(entries), encoding="utf-8")


def _digest(values: tuple, rig: CharacterRig, modules: tuple) -> str:
    """Changes when the drawing code, the rig or a value it is drawn from changes."""
    digest = hashlib.sha256(repr((rig.character, rig.connector, values)).encode())
    for module in modules:
        digest.update(Path(module.__file__).read_bytes())
    for part in rig.character.parts:
        digest.update((Path(rig.book_folder) / part.path).read_bytes())
    return digest.hexdigest()[:16]


def _suspect_cards(
    root: Path,
    palette,
    mystery: Mystery,
    suspects: Sequence[CharacterRig],
    window: tuple[float, float],
    breathe_px: float,
) -> dict[str, dict[str, str]]:
    """The card pictures of each suspect, one per `acting.card_key`, kept in `cache/`. Every
    suspect gets the same pose, faces and window, and nothing here receives the solution."""
    rigs = {rig.character.name: rig for rig in suspects if rig.character.mystery == mystery.number}
    missing = [name for name in mystery.suspects if name not in rigs]
    if missing:
        raise PlanError(f"no cleared figure for the suspects: {', '.join(missing)}")
    cards: dict[str, dict[str, str]] = {}
    for name in mystery.suspects:
        rig = rigs[name]
        digest = _digest((palette, window, breathe_px), rig, (portraits, figure_composer, figure))
        folder = root / "cache" / "case_look" / f"suspect-{digest}"
        folder.mkdir(parents=True, exist_ok=True)
        states = {}
        for relieved, blink, raised in itertools.product((False, True), repeat=3):
            key = card_key(relieved, blink, raised)
            target = folder / f"{key}.png"
            if not target.is_file():
                posed = figure_composer.draw_figure(
                    rig,
                    "stand",
                    "happy" if relieved else "neutral",
                    FIGURE_HEIGHT,
                    picks={"eyes": "eyes_closed"} if blink else {},
                    lift=-breathe_px if raised else 0.0,
                )
                portraits.figure_portrait(palette, posed, *window).save(target)
            states[key] = str(target)
        cards[name] = states
    return cards


def _suspect_figures(
    root: Path,
    mystery: Mystery,
    suspects: Sequence[CharacterRig],
    expression: str,
    breathe_px: float,
) -> dict[str, dict[str, str]]:
    """The full-body pictures of each suspect, one per `acting.card_key`, kept in `cache/`. All
    suspects are drawn alike, and nothing here receives the solution: the closing screen picks."""
    rigs = {rig.character.name: rig for rig in suspects if rig.character.mystery == mystery.number}
    states = {
        card_key(False, blink, raised): (blink, raised)
        for blink, raised in itertools.product((False, True), repeat=2)
    }
    figures = {}
    for name in mystery.suspects:
        rig = rigs[name]
        digest = _digest((expression, breathe_px, FIGURE_HEIGHT), rig, (figure_composer, figure))
        folder = root / "cache" / "case_look" / f"body-{digest}"
        paths = {key: folder / f"{key}.png" for key in states}
        if not all(path.is_file() for path in paths.values()):
            folder.mkdir(parents=True, exist_ok=True)
            drawn = {
                key: figure_composer.draw_figure(
                    rig,
                    "stand",
                    expression,
                    FIGURE_HEIGHT,
                    picks={"eyes": "eyes_closed"} if blink else {},
                    lift=-breathe_px if raised else 0.0,
                )
                for key, (blink, raised) in states.items()
            }
            # One crop for every state, or the figure would shift as it breathes.
            boxes = [picture.getchannel("A").getbbox() for picture in drawn.values()]
            crop = (
                min(box[0] for box in boxes),
                min(box[1] for box in boxes),
                max(box[2] for box in boxes),
                max(box[3] for box in boxes),
            )
            for key, picture in drawn.items():
                picture.crop(crop).save(paths[key])
        figures[name] = {key: str(path) for key, path in paths.items()}
    return figures


def _dog_states(root: Path, rig: CharacterRig, pose: str, steps: int) -> dict[str, str]:
    """The pack's dog on a square, standing on its bottom edge, one picture per `acting.dog_key`:
    the tail between `pose` and the wag pose, with open and closed eyes. Kept in `cache/`."""
    digest = _digest((pose, steps, DOG_HEIGHT), rig, (figure_composer, figure))
    folder = root / "cache" / "case_look" / f"dog-{digest}"
    states = {
        dog_key(step, blink): (step, blink) for step in range(steps + 1) for blink in (False, True)
    }
    paths = {key: folder / f"{key}.png" for key in states}
    if not all(path.is_file() for path in paths.values()):
        folder.mkdir(parents=True, exist_ok=True)
        # The tail alone wags, so a sitting dog stays sitting.
        wags = {item.name: dict(item.turns) for item in rig.character.poses}.get("tail_wag", {})
        wag = wags.get("tail", 0.0)
        drawn = {
            key: figure_composer.draw_figure(
                rig,
                pose,
                None,
                DOG_HEIGHT,
                picks={"eyes": "eyes_closed"} if blink else {},
                extra_turns={"tail": wag * step / steps} if wag else {},
            )
            for key, (step, blink) in states.items()
        }
        # One crop for every state, or the dog would shift as the tail moves.
        boxes = [picture.getchannel("A").getbbox() for picture in drawn.values()]
        crop = (
            min(box[0] for box in boxes),
            min(box[1] for box in boxes),
            max(box[2] for box in boxes),
            max(box[3] for box in boxes),
        )
        side = max(crop[2] - crop[0], crop[3] - crop[1])
        for key, picture in drawn.items():
            cut = picture.crop(crop)
            square = Image.new("RGBA", (side, side))
            square.paste(cut, ((side - cut.width) // 2, side - cut.height))
            square.save(paths[key])
    return {key: str(path) for key, path in paths.items()}


def _detective_figures(root: Path, rig: CharacterRig, face: RigFace) -> dict[str, str]:
    """One picture per expression, kept in `cache/`. "neutral" is the rig's own face."""
    mouths = [p.name for p in rig.character.parts if p.name.startswith("mouth") and p.rest]
    if not mouths:
        raise PlanError("the rig has no mouth at rest")
    neutral = Expression(mouths[0], 1.0, 1.0, 0, 0, 0, "neutral")
    expressions = {"neutral": neutral, **face.expressions}
    drawn_from = (expressions, face.brow_box, face.pupil_fill, rig.character, rig.connector)
    digest = hashlib.sha256(repr(drawn_from).encode())
    for part in rig.character.parts:
        digest.update((Path(rig.book_folder) / part.path).read_bytes())
    folder = root / "cache" / "case_look" / digest.hexdigest()[:16]
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, expression in expressions.items():
        target = folder / f"{name}.png"
        if not target.is_file():
            figure: Image.Image = build_figure(
                rig,
                expression,
                height_px=FIGURE_HEIGHT,
                brow_box=face.brow_box,
                pupil_fill=face.pupil_fill,
            )
            figure.save(target)
        paths[name] = str(target)
    return paths
