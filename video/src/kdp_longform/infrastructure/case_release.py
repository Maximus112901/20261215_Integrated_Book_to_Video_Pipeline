"""What `release` adds for a themed case (ADR 0016): the variety checks, the look-alike sheet, the
"what's new" bullets and the look columns of the release log.
"""

import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from kdp_longform.application import case_variety as variety
from kdp_longform.application import packaging as pack
from kdp_longform.application.case_theme import (
    CaseTheme,
    case_skin,
    contrast_results,
    theme_for_book,
)
from kdp_longform.application.release_qa import PASS, WARN, Check
from kdp_longform.application.release_settings import ReviewSettings
from kdp_longform.domain.book import Book
from kdp_longform.domain.case_episode import CaseEpisodeSpec
from kdp_longform.domain.layout import build_layout
from kdp_longform.domain.settings import Rect, VideoSettings
from kdp_longform.infrastructure.case_files import (
    ThemeConfig,
    case_folder,
    has_theme,
    load_theme_config,
    read_theme,
)
from kdp_longform.infrastructure.media_probe import export_keyframe, measure_duration

POSITIONS = (0.05, 0.25, 0.50, 0.75, 0.95)  # where the look-alike frames are taken
THUMB = (384, 216)
SHEET_NAME = "lookalike-sheet.png"
EDGE_LEVEL = 40  # a pixel of the edge picture above this is a strong edge


@dataclass(frozen=True)
class ThemedCase:
    config: ThemeConfig
    theme: CaseTheme
    folder: Path
    settings: VideoSettings


def load_themed_case(
    root: Path, book: Book, spec: CaseEpisodeSpec, settings: VideoSettings
) -> ThemedCase | None:
    config = load_theme_config(root)
    if not has_theme(root, config, book, spec.mystery):
        return None
    folder = case_folder(root, config, book, spec.mystery)
    theme = read_theme(folder, config, book, spec.mystery)
    return ThemedCase(config, theme, folder, settings)


def case_checks(
    case: ThemedCase,
    book: Book,
    spec: CaseEpisodeSpec,
    history: list[dict[str, str]],
    said: list[str],
) -> list[Check]:
    book_theme = theme_for_book(case.config.themes.books[book.slug], book)
    look = case.settings.case_look
    skin = case_skin(case.config.library, case.theme.palette)
    results = contrast_results(skin, look)
    return [
        *variety.book_checks(book, spec, book_theme, history, said),
        variety.rotation_check(book.slug, history),
        variety.palette_check(case.theme.palette, history),
        variety.game_check(variety.games_of(spec), history),
        variety.contrast_check(results),
        _busy_check(case),
    ]


def edge_share(picture: Image.Image) -> float:
    """The share of a picture's pixels that sit on a strong edge."""
    small = picture.convert("L").resize((480, 270), Image.Resampling.BILINEAR)
    # The filter marks the border of any picture, so the outermost pixels do not count.
    edges = small.filter(ImageFilter.FIND_EDGES).crop((2, 2, 478, 268))
    strong = sum(edges.histogram()[EDGE_LEVEL:])
    return strong / (edges.width * edges.height)


def _busy_check(case: ThemedCase) -> Check:
    limit = case.settings.case_look.busy_edge_share
    busy, count = [], 0
    for path in sorted((case.folder / "art").glob("backdrop-*.png")):
        with Image.open(path) as picture:
            share = edge_share(picture)
        count += 1
        if share > limit:
            busy.append(f"{path.stem} ({share:.0%})")
    if not count:
        return Check("Busy backdrops", WARN, "no case art found: run `generate` first")
    if busy:
        return Check("Busy backdrops", WARN, f"look at the text over {', '.join(busy)}")
    return Check("Busy backdrops", PASS, f"{count} backdrops under {limit:.0%} strong edges")


def difference_hash(picture: Image.Image) -> int:
    """64 bits: whether each pixel of a 9 x 8 grey copy is darker than its right neighbour."""
    small = picture.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
    pixels = list(small.getdata())
    bits = 0
    for row in range(8):
        for col in range(8):
            at = row * 9 + col
            bits = (bits << 1) | (pixels[at] < pixels[at + 1])
    return bits


def _masked(picture: Image.Image, board: Rect, stage: tuple[int, int]) -> Image.Image:
    """The grid card never changes between videos, so it must not count as a likeness."""
    scale_x, scale_y = picture.width / stage[0], picture.height / stage[1]
    copy = picture.convert("RGB")
    ImageDraw.Draw(copy).rectangle(
        (board.x * scale_x, board.y * scale_y, board.right * scale_x, board.bottom * scale_y),
        fill=(128, 128, 128),
    )
    return copy


def _frames(video: Path, folder: Path, review: ReviewSettings) -> list[Image.Image]:
    duration_s = measure_duration(video)
    found = []
    for number, share in enumerate(POSITIONS):
        out = folder / f"{number}.jpg"
        export_keyframe(video, duration_s * share, out, review)
        with Image.open(out) as picture:
            found.append(picture.convert("RGB"))
    return found


def previous_video(root: Path, history: list[dict[str, str]]) -> Path | None:
    if not history:
        return None
    video = root / "output" / history[-1]["slug"] / history[-1]["episode"] / "video.mp4"
    return video if video.is_file() else None


def lookalike_sheet(
    case: ThemedCase,
    root: Path,
    video: Path,
    history: list[dict[str, str]],
    review: ReviewSettings,
    out: Path,
    work: Path,
) -> Check:
    """Frames of this video above frames of the previous one, and how far their hashes are."""
    previous = previous_video(root, history)
    if previous is None:
        return Check("Look-alike", WARN, "no previous video on this computer to compare with")
    shutil.rmtree(work, ignore_errors=True)
    rows = [_frames(video, work / "this", review), _frames(previous, work / "previous", review)]
    shutil.rmtree(work, ignore_errors=True)
    sheet = Image.new("RGB", (THUMB[0] * len(POSITIONS), THUMB[1] * 2 + 8), (128, 128, 128))
    for line, frames in enumerate(rows):
        for number, frame in enumerate(frames):
            at = (number * THUMB[0], line * (THUMB[1] + 8))
            sheet.paste(frame.resize(THUMB, Image.Resampling.LANCZOS), at)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    stage = (case.settings.stage.width, case.settings.stage.height)
    board = build_layout(case.settings).board
    distances = [
        bin(
            difference_hash(_masked(ours, board, stage))
            ^ difference_hash(_masked(theirs, board, stage))
        ).count("1")
        for ours, theirs in zip(*rows, strict=True)
    ]
    mean = sum(distances) / len(distances)
    detail = f"hash distance {mean:.0f} of 64 (frame by frame: {distances}), see {SHEET_NAME}"
    near = mean <= case.settings.case_look.lookalike_distance
    return Check("Look-alike", WARN if near else PASS, detail)


def pose_labels(rounds: list[dict]) -> list[str]:
    return [entry["pose"] for entry in rounds if entry.get("type") == "clue_scene"]


def log_fields(
    case: ThemedCase, book: Book, spec: CaseEpisodeSpec, rounds: list[dict]
) -> dict[str, str]:
    values = (
        case.config.themes.books[book.slug].case_prefix,
        str(spec.mystery),
        case.theme.palette,
        case.theme.setting_type,
        ";".join(variety.games_of(spec)),
        ";".join(pose_labels(rounds)),
    )
    return dict(zip(pack.LOOK_COLUMNS, values, strict=True))


def whats_new(
    case: ThemedCase, book: Book, spec: CaseEpisodeSpec, history: list[dict[str, str]]
) -> list[str]:
    """Bullets for the reviewer. The first one is always a difference the viewer can see."""
    last = history[-1] if history else {}
    before = last.get("palette") or "no earlier look"
    mystery = book.story.mystery(spec.mystery)
    return [
        f"A new look: {case.theme.setting_type} backdrops in {case.theme.palette} "
        f"(previous video: {before}), with {case.theme.frame_style} edges and new portraits.",
        f"A new case: {mystery.port}.",
        f"Mini games: {', '.join(variety.games_of(spec))}.",
    ]
