"""The `release` command: checks a finished video and writes the release folder.

Everything goes to `output/<slug>/<episode>/release/` (CLAUDE.md: finished files only under
`output/`). The two logs hold one row for each video of the channel, so they sit in `output/`.
The tool never uploads. A FAIL in the QA report stops it before any other file is written.
"""

import json
import re
import shutil
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path

from pack_contract.book import Book
from pack_contract.errors import PackError
from PIL import Image

from kdp_longform.application import case_variety as variety
from kdp_longform.application import outliers
from kdp_longform.application import packaging as pack
from kdp_longform.application import release_qa as qa
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.cold_open_check import CHECKLIST_LINE as COLD_OPEN_CHECKLIST
from kdp_longform.application.cold_open_check import cold_open_checks, scene_entry
from kdp_longform.application.cold_open_notes import fair_play_lines_from_round
from kdp_longform.application.fair_play_report import fair_play_checks, fair_play_text
from kdp_longform.application.opening_check import opening_checks
from kdp_longform.application.release_settings import (
    LAYOUTS,
    SETTING_CUES,
    ReleaseSettings,
)
from kdp_longform.application.release_text import (
    ReleaseFacts,
    packaging_text,
    review_readme,
    upload_text,
)
from kdp_longform.application.still_round import find_puzzle, find_video_grid
from kdp_longform.application.thumbnail_grid import (
    crop_around,
    find_placement,
    letters_only,
    words_shown,
)
from kdp_longform.application.upload_text import (
    UploadSettings,
    pinned_comment_text,
    with_book_link,
)
from kdp_longform.domain.art import ArtSet
from kdp_longform.domain.case_episode import CaseEpisodeSpec
from kdp_longform.domain.cold_open_plan import COLD_OPEN_TYPE
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import ChapterSettings, PovColdOpenSettings
from kdp_longform.infrastructure.case_files import release_rows
from kdp_longform.infrastructure.case_release import (
    SHEET_NAME,
    ThemedCase,
    case_checks,
    log_fields,
    lookalike_sheet,
    whats_new,
)
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.media_probe import export_keyframe, measure
from kdp_longform.infrastructure.shared_assets import fonts_dir
from kdp_longform.infrastructure.thumbnail_composer import (
    ThumbnailComposer,
    ThumbnailLook,
    save_png,
    side_by_side,
)
from kdp_longform.infrastructure.thumbnail_detective import build_figure

NEEDED = (
    "video.mp4",
    "chapters.txt",
    "description.md",
    "tags.txt",
    "rounds.json",
    "captions.en.srt",
)
PACKAGING_LOG = "packaging-log.csv"
SWIPE_FILE = ("metadata", "outlier-swipe.csv")
RELEASE_LOG = "release-log.csv"


@dataclass(frozen=True)
class ReleaseInputs:
    root: Path
    book: Book
    spec: CaseEpisodeSpec
    settings: ReleaseSettings
    chapter_rules: ChapterSettings
    upload: UploadSettings
    art: ArtSet | None
    date: str  # ISO date for the log rows
    review_anyway: bool = False  # write the review folder even when a check FAILs
    case: ThemedCase | None = None  # a case with its own theme gets the variety checks
    cold_open: PovColdOpenSettings | None = None  # from config/video.toml, for a POV spec
    voice_engine: str = "kokoro"  # [voice] engine of config/audio.toml


@dataclass(frozen=True)
class ReleaseResult:
    folder: Path
    checks: tuple[qa.Check, ...]
    passed: bool


def _read(folder: Path, name: str) -> str:
    return (folder / name).read_text(encoding="utf-8")


def release_episode(inputs: ReleaseInputs) -> ReleaseResult:
    root, book, spec, rules = inputs.root, inputs.book, inputs.spec, inputs.settings
    source = root / "output" / book.slug / spec.episode_id
    missing = [name for name in NEEDED if not (source / name).is_file()]
    if missing:
        raise PlanError(
            f"{source} lacks {', '.join(missing)}: run `generate` on the approved spec first"
        )
    packaging_file = root / "input" / "episodes" / book.slug / f"{spec.episode_id}.packaging.json"
    if not packaging_file.is_file():
        raise PlanError(f"write {packaging_file.name} in input/episodes/{book.slug}/ first")
    packaging = pack.parse_packaging(packaging_file.read_text(encoding="utf-8"))

    rounds = json.loads(_read(source, "rounds.json"))
    measured = measure(source / "video.mp4", rules.qa)
    mystery, puzzles = find_mystery(book, spec.mystery)
    solution = mystery.solution
    puzzle_count = sum(1 for entry in rounds if entry.get("type") == "puzzle")
    link = inputs.upload.link_for(book.slug, book.amazon_url)
    description = with_book_link(_read(source, "description.md"), link)
    captions = _read(source, "captions.en.srt")
    # The owner's own comment in the packaging file wins over the generated one.
    comment = packaging.pinned_comment or pinned_comment_text(
        inputs.upload, link, spec.audience, cold_open=spec.pov_cold_open is not None
    )

    checks = [
        qa.runtime_check(measured.duration_s, rules.qa),
        qa.loudness_check(measured.integrated_lufs, rules.qa),
        qa.true_peak_check(measured.true_peak_dbfs, rules.qa),
        qa.silence_check(measured.silences, rounds, rules.qa),
        qa.reveal_check(rounds, rules.qa),
        qa.chapters_check(_read(source, "chapters.txt"), measured.duration_s, inputs.chapter_rules),
        qa.captions_check(captions),
        qa.caption_names_check(captions, list(mystery.suspects), rules.qa),
        qa.board_check(rounds),
        qa.book_link_check(description, link),
    ]
    # An acts spec has its own hook lines, which the script lint checked before approval.
    if spec.acts is None:
        checks += opening_checks(
            spec.lines,
            spec.all_lines(),
            rounds,
            games=len(spec.breaks),
            suspects=len(mystery.suspects),
            mystery_nouns=rules.title.mystery_nouns,
            rules=rules.qa,
            cold_open=spec.pov_cold_open is not None,
        )
    extra_checklist: tuple[str, ...] = ()
    if spec.pov_cold_open is not None:
        if inputs.cold_open is None:
            raise PlanError(
                "a POV cold open spec needs the [pov_cold_open] settings of config/video.toml"
            )
        checks += cold_open_checks(
            spec.pov_cold_open,
            rounds,
            len(mystery.suspects),
            inputs.cold_open,
            rules.qa.first_puzzle_deadline_s,
        )
        extra_checklist = (COLD_OPEN_CHECKLIST,)
    fair = fair_play_checks(mystery, rounds, rules.qa)
    checks += fair
    facts = pack.TitleFacts(
        measured.duration_s, puzzle_count, len(mystery.suspects), solution.culprit, solution.item
    )
    for title in packaging.titles:
        checks += pack.title_checks(title, rules.title, facts)
    answers = (solution.culprit, solution.item, solution.place)
    checks += pack.thumbnail_checks(packaging, rules.thumbnail, answers)
    checks.append(_comment_check(packaging, spec))
    log_file = root / "output" / PACKAGING_LOG
    earlier = pack.earlier_rows(
        pack.parse_log(log_file.read_text(encoding="utf-8") if log_file.is_file() else None),
        book.slug,
        spec.episode_id,
    )
    checks += pack.variety_checks(packaging, earlier, rules.title)
    checks.append(pack.elite_check(packaging, earlier, rules.title))
    swipe_file = root.joinpath(*SWIPE_FILE)
    swipe = outliers.read_swipe(swipe_file.read_bytes()) if swipe_file.is_file() else ()
    rows = [item.row for item in packaging.borrowed_from]
    checks.append(outliers.borrow_check(rows, swipe, rules.outliers))
    marked = outliers.winners(release_rows(root), rules.outliers)
    checks.append(outliers.remix_check(packaging.remix, marked, earlier, rules.outliers))
    crop_check, crop, grid_size = _crop(book, spec, packaging, rules, rounds)
    checks.append(crop_check)
    checks.append(variety.leap_check(book, spec))

    release = source / "release"
    release.mkdir(parents=True, exist_ok=True)
    sentences = [puzzle.case.clue for puzzle in puzzles]
    scene = scene_entry(rounds)
    cold_lines = fair_play_lines_from_round(scene) if scene else []
    fair_text = fair_play_text(mystery, sentences, rounds, fair, cold_lines)
    (release / "fair-play.md").write_text(fair_text, encoding="utf-8")
    history = pack.earlier_rows(release_rows(root), book.slug, spec.episode_id)
    sheet = release / SHEET_NAME
    sheet.unlink(missing_ok=True)
    new_here: list[str] = []
    if inputs.case:
        said = [spec.hook, _read(source, "script.txt")]
        checks += case_checks(inputs.case, book, spec, history, said)
        work = root / "work" / book.slug / spec.episode_id / "lookalike"
        video = source / "video.mp4"
        checks.append(lookalike_sheet(inputs.case, root, video, history, rules.review, sheet, work))
        new_here = whats_new(inputs.case, book, spec, history)
    kids = spec.audience == "made_for_kids"
    report = qa.report_text(
        book.slug, spec.episode_id, measured, checks, kids=kids, extra_checklist=extra_checklist
    )
    (release / "qa-report.md").write_text(report, encoding="utf-8")
    failed = qa.has_fail(checks)
    # A FAIL in the plan itself can leave nothing to draw, even for a forced review folder.
    drawable = crop is not None and _drawable(packaging, rules)
    if not drawable or (failed and not inputs.review_anyway):
        return ReleaseResult(release, tuple(checks), False)

    names = _thumbnail_names()
    facts_text = ReleaseFacts(
        book.slug,
        spec.episode_id,
        book.title,
        measured.duration_s,
        spec.audience,
        narrated=bool(inputs.upload.ai_voice_line and inputs.upload.ai_voice_line in description),
        description=description,
        tags=_read(source, "tags.txt"),
        chapters=_read(source, "chapters.txt"),
        amazon_link=link,
        pinned_comment=comment,
        video_name=f"{spec.episode_id}.mp4",
        caption_name=f"{spec.episode_id}.en.srt",
        thumbnail_names=names,
        zip_name=upload_zip_name(spec.episode_id) if not failed else "",
        cloned_voice=inputs.voice_engine == "custom",
        synthetic_voice=inputs.voice_engine == "qwen",
        realistic_art=inputs.upload.realistic_art,
    )
    _write_thumbnails(inputs, packaging, crop, release, names)
    _copy_files(source, release, spec.episode_id, with_video=not failed)
    (release / "description.md").write_text(description, encoding="utf-8")
    (release / "packaging.md").write_text(packaging_text(packaging, facts_text), encoding="utf-8")
    (release / "upload.md").write_text(upload_text(packaging, facts_text), encoding="utf-8")
    _write_review(source, release, facts_text, rules, rounds, measured.duration_s, failed, new_here)
    if not failed:  # a video that failed QA is not ready to upload, so it gets no bundle
        write_upload_zip(release, facts_text)
    if not failed:  # a video that failed QA is not a release: it goes in no log
        look = (
            log_fields(inputs.case, book, spec, rounds)
            if inputs.case
            else dict.fromkeys(pack.LOOK_COLUMNS, "")
        )
        _write_logs(inputs, packaging, measured, grid_size, log_file, look, rules.title)
    return ReleaseResult(release, tuple(checks), not failed)


def _comment_check(packaging: pack.Packaging, spec: CaseEpisodeSpec) -> qa.Check:
    if spec.audience == "made_for_kids" and packaging.pinned_comment:
        return qa.Check("Pinned comment", qa.FAIL, "a made_for_kids video has no comment prompt")
    return qa.Check("Pinned comment", qa.PASS, "fits the audience")


def _crop(
    book: Book,
    spec: CaseEpisodeSpec,
    packaging: pack.Packaging,
    rules: ReleaseSettings,
    rounds: list[dict],
):
    """The grid window of the thumbnail, or a FAIL that says why there is none."""
    thumb = packaging.thumbnail
    try:
        choice = next(item for item in spec.rounds if item.puzzle == thumb.puzzle)
    except StopIteration:
        detail = f"puzzle {thumb.puzzle} is not in the video"
        return qa.Check("Thumbnail word", qa.FAIL, detail), None, 0
    try:
        grid = find_video_grid(find_puzzle(book, thumb.puzzle), choice.grid_id)
        if letters_only(thumb.word) not in words_shown(rounds, grid.grid_id):
            raise PlanError(f"the video does not reveal {thumb.word} in puzzle {thumb.puzzle}")
        placement = find_placement(grid, thumb.word)
        settings = rules.thumbnail
        crop = crop_around(grid, placement, settings.grid_cols, settings.grid_rows)
    except (PackError, PlanError) as error:
        return qa.Check("Thumbnail word", qa.FAIL, str(error)), None, 0
    shape = f"{len(crop.letters[0])} x {len(crop.letters)}"
    detail = f"{thumb.word} in a {shape} crop of grid {grid.grid_id}"
    return qa.Check("Thumbnail word", qa.PASS, detail), crop, grid.size


def _drawable(packaging: pack.Packaging, rules: ReleaseSettings) -> bool:
    thumb, settings = packaging.thumbnail, rules.thumbnail
    return (
        {thumb.bg_hue, thumb.alt_bg_hue} <= set(settings.hues)
        and thumb.expression in settings.expressions
        and thumb.setting in SETTING_CUES
        and thumb.layout in LAYOUTS
        and (not thumb.banner or thumb.banner in settings.banners)
    )


def _thumbnail_names() -> tuple[str, str, str]:
    return ("thumbnail-default.png", "thumbnail-test-background.png", "thumbnail-test-badge.png")


def _detective(inputs: ReleaseInputs, expression: str) -> Image.Image:
    rig = inputs.art.rig if inputs.art else None
    if rig is None:
        raise PlanError(
            "the thumbnail needs the detective drawing: art is off or the character is not cleared"
        )
    settings = inputs.settings.thumbnail
    return build_figure(
        rig,
        settings.expressions[expression],
        height_px=settings.detective_figure_height_px,
        brow_box=settings.brow_box,
        pupil_fill=settings.pupil_fill,
    )


def _write_thumbnails(inputs, packaging, crop, release: Path, names) -> None:
    settings = inputs.settings.thumbnail
    composer = ThumbnailComposer(settings, FontRegistry(fonts_dir(inputs.root)))
    thumb = packaging.thumbnail
    detective = _detective(inputs, thumb.expression)
    default = ThumbnailLook(
        thumb.bg_hue,
        thumb.setting,
        thumb.overlay_text,
        not thumb.overlay_text,
        thumb.layout,
        thumb.banner,
    )
    looks = (
        default,
        replace(default, hue=thumb.alt_bg_hue),
        replace(default, text="", badge=True, banner=""),
    )
    for name, look in zip(names, looks, strict=True):
        image = composer.compose(crop, detective, look)
        save_png(image, release / name, settings.max_bytes)
        if name == names[0]:
            phone = image.resize(
                (settings.phone_width, settings.phone_height), Image.Resampling.LANCZOS
            )
            phone.save(release / name.replace(".png", "-phone.png"))
            side_by_side(image, phone).save(release / name.replace(".png", "-and-phone.png"))


def _copy_files(source: Path, release: Path, episode: str, *, with_video: bool) -> None:
    if with_video:
        shutil.copy2(source / "video.mp4", release / f"{episode}.mp4")
    shutil.copy2(source / "chapters.txt", release / "chapters.txt")
    shutil.copy2(source / "tags.txt", release / "tags.txt")
    shutil.copy2(source / "captions.en.srt", release / f"{episode}.en.srt")


def upload_zip_name(episode: str) -> str:
    return f"{episode}-youtube-upload.zip"


def write_upload_zip(release: Path, facts: ReleaseFacts) -> Path:
    """One zip with everything a YouTube upload needs, so the owner copies a single file.

    The file list is explicit rather than a folder sweep, so the review folder, the logs and an
    older zip never get in. Video and pictures are already compressed, so they are stored.
    """
    names = [
        facts.video_name,
        facts.caption_name,
        *facts.thumbnail_names,
        "upload.md",
        "description.md",
        "tags.txt",
        "chapters.txt",
        "packaging.md",
        "qa-report.md",
    ]
    target = release / upload_zip_name(facts.episode)
    target.unlink(missing_ok=True)
    with zipfile.ZipFile(target, "w") as bundle:
        for name in names:
            kind = zipfile.ZIP_STORED if name.endswith((".mp4", ".png")) else zipfile.ZIP_DEFLATED
            bundle.write(release / name, f"{facts.episode}/{name}", compress_type=kind)
    return target


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-") or "chapter"


def _screen_frames(rounds: list[dict]) -> list[tuple[str, float]]:
    """A moment on the case board and on the solution at which everything has appeared."""
    names = {"case_board": "case-board-all-clues", "solution": "solution-answer"}
    return [
        (
            names[entry["type"]],
            entry["start_s"] + min(entry["built_s"] + 1.0, entry["duration_s"] - 0.5),
        )
        for entry in rounds
        if entry.get("type") in names
    ]


def _write_review(
    source,
    release: Path,
    facts: ReleaseFacts,
    rules,
    rounds: list[dict],
    duration_s: float,
    not_ready: bool,
    whats_new: list[str],
) -> int:
    """A flat folder of the files to check first, and a few frames. It has no video: a video file
    is too large to hand to a reader that takes documents and pictures."""
    review = release / "review"
    shutil.rmtree(review, ignore_errors=True)
    review.mkdir()
    names = facts.thumbnail_names
    plan = [
        ("packaging.md", "01-packaging.md", "the three titles and the thumbnail plan"),
        (names[0], "02-thumbnail-default.png", "the default thumbnail"),
        (names[1], "03-thumbnail-test-background.png", "test variant 1: another colour"),
        (names[2], "04-thumbnail-test-badge.png", "test variant 2: no text, a ? badge"),
        (
            names[0].replace(".png", "-and-phone.png"),
            "05-thumbnail-and-phone.png",
            "the default thumbnail beside its 168 x 94 pixel version",
        ),
        ("description.md", "06-description.md", "the description"),
        ("upload.md", "07-upload.md", "everything to paste, the settings and the steps"),
        ("qa-report.md", "08-qa-report.md", "the checks the tool ran"),
        ("chapters.txt", "09-chapters.txt", "the chapter list"),
        (facts.caption_name, "10-captions.en.srt", "the captions, with real timings"),
    ]
    for original, copy, _ in plan:
        shutil.copy2(release / original, review / copy)
    shutil.copy2(source / "script.txt", review / "11-script.txt")
    listed = [(copy, why) for _, copy, why in plan] + [
        ("11-script.txt", "everything the voice says")
    ]
    if (release / SHEET_NAME).is_file():
        shutil.copy2(release / SHEET_NAME, review / SHEET_NAME)
        listed.append((SHEET_NAME, "this video (top) beside the previous one (bottom)"))
    screens = _screen_frames(rounds)
    # A frame near the start of these two chapters shows a screen that is still building, so
    # they get their own frames.
    chosen = [
        (f"{number:02d}-{_slug(chapter.title)}", chapter.start_s + rules.review.keyframe_offset_s)
        for number, chapter in _spread(
            qa.parse_chapters(facts.chapters), rules.review.max_keyframes
        )
        if chapter.title not in ("Case board", "Solution")
    ]
    for name, at in chosen + screens:
        export_keyframe(
            source / "video.mp4",
            min(at, max(0.0, duration_s - 0.5)),
            review / "keyframes" / f"{name}.jpg",
            rules.review,
        )
    count = len(chosen) + len(screens)
    (review / "00-README.md").write_text(
        review_readme(facts, listed, count, not_ready=not_ready, whats_new=whats_new),
        encoding="utf-8",
    )
    return count


def _spread(chapters, limit: int):
    """At most `limit` chapters, numbered from 1, spread evenly with the first and last kept."""
    numbered = list(enumerate(chapters, start=1))
    if len(numbered) <= limit:
        return numbered
    last = len(numbered) - 1
    picks = sorted({round(i * last / (limit - 1)) for i in range(limit)})
    return [numbered[i] for i in picks]


def _write_logs(
    inputs,
    packaging,
    measured,
    grid_size: int,
    packaging_log: Path,
    look: dict[str, str],
    title_rules,
) -> None:
    book, spec = inputs.book, inputs.spec
    row = pack.log_row(
        inputs.date,
        book.slug,
        spec.episode_id,
        packaging,
        grid_size=grid_size,
        rules=title_rules,
    )
    existing = pack.parse_log(
        packaging_log.read_text(encoding="utf-8") if packaging_log.is_file() else None
    )
    # Winners follow the owner's views_7d numbers, so every row is marked again.
    marked = outliers.winners(release_rows(inputs.root), inputs.settings.outliers)
    *existing, row = outliers.mark_winners([*existing, row], marked)
    packaging_log.write_text(pack.log_text(existing, row), encoding="utf-8")
    release_log = packaging_log.with_name(RELEASE_LOG)
    columns = pack.RELEASE_LOG_COLUMNS
    old = []
    if release_log.is_file():
        old = pack.parse_release_log(release_log.read_text(encoding="utf-8"))
        # The owner fills this file by hand, so the version before this write is kept.
        backup = inputs.root / "work" / "release-log.previous.csv"
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(release_log, backup)
    rounds_file = inputs.root / "output" / book.slug / spec.episode_id / "rounds.json"
    scene = (
        scene_entry(json.loads(rounds_file.read_text(encoding="utf-8")))
        if rounds_file.is_file()
        else None
    )
    release_row = {
        "date": inputs.date,
        "slug": book.slug,
        "episode": spec.episode_id,
        "default_title": packaging.title(packaging.default_option).text,
        "runtime_s": f"{measured.duration_s:.1f}",
        "lufs": f"{measured.integrated_lufs:.1f}",
        "true_peak_dbfs": f"{measured.true_peak_dbfs:.1f}",
        "qa": "PASS",
        **look,
        "cold_open_type": COLD_OPEN_TYPE if spec.pov_cold_open else "",
        "cold_open_kind": (scene or {}).get("kind", "") if spec.pov_cold_open else "",
        "views_7d": "",
        "avg_view_duration": "",
        "retention_30s": "",
        "tv_watch_share": "",
        "hunch_suspect": "",
        "hunch_correct": "",
        "opinion_topic": "",
        "notes": "",
    }
    keep = pack.RELEASE_LOG_OWNER_COLUMNS
    release_log.write_text(pack.log_text(old, release_row, columns, keep), encoding="utf-8")
