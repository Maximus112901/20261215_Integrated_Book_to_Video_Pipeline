"""Renders an episode plan to `video.mp4`, `chapters.txt`, `script.txt`, `rounds.json` and, for a
narrated video, `captions.en.srt` with a process pool and ffmpeg."""

import shutil
import subprocess
import time
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import concat_args, concat_list_text
from kdp_longform.application.captions import srt_text
from kdp_longform.application.chapters import chapters_text
from kdp_longform.application.episode_outputs import music_block, round_list_text, script_text
from kdp_longform.application.render_scheduler import RenderJob, run_jobs
from kdp_longform.application.scenes import scenes_of
from kdp_longform.application.upload_text import (
    Listing,
    UploadSettings,
    description_text,
    tags_text,
)
from kdp_longform.domain.art import ArtSet
from kdp_longform.domain.case_look import CaseLook
from kdp_longform.domain.cold_open_plan import FLASH
from kdp_longform.domain.episode_plan import EpisodePlan, SegmentSpec
from kdp_longform.domain.settings import ThemeSkin, VideoSettings
from kdp_longform.infrastructure.audio_pipeline import (
    SoundJob,
    SoundResult,
    add_sound,
    credit_texts,
)
from kdp_longform.infrastructure.cold_open_page import ColdOpenArt
from kdp_longform.infrastructure.hyperframes_runner import HyperFramesRunner
from kdp_longform.infrastructure.moment_stage import MomentStage
from kdp_longform.infrastructure.scene_files import SCENE_FOLDER, clear_scenes, write_scenes
from kdp_longform.infrastructure.segment_cache import SegmentCache, Uncacheable, toolchain
from kdp_longform.infrastructure.segment_renderer import PillowSegmentRenderer, is_clue_segment
from kdp_longform.infrastructure.shared_assets import audio_dir, fonts_dir


@dataclass(frozen=True)
class RenderStats:
    seconds: float  # wall time of the segment render, with the cache look-up
    keys: tuple[str, ...]  # one cache key per segment, "" for a clip that has none
    rendered: tuple[int, ...]  # positions of the segments that were not taken from the cache


@dataclass(frozen=True)
class EpisodeResult:
    video: Path
    chapters: Path
    clips: RenderStats
    slots: int
    sound: SoundResult | None = None
    script: Path | None = None
    rounds: Path | None = None
    description: Path | None = None
    tags: Path | None = None


def episode_folders(
    root: Path, book_slug: str, episode_id: str, draft: bool, draft_folder: str = "draft"
) -> tuple[Path, Path]:
    """The output folder and the work folder of one render.

    Finished files go only to output/<slug>/<episode>/ (CLAUDE.md). A partial draft has its own
    work folder because `render_video` empties it: a shared folder would delete the segments of
    a full render that runs at the same time."""
    out = root / "output" / book_slug / episode_id / (draft_folder if draft else "")
    work_name = episode_id if draft_folder == "draft" else f"{episode_id}-{draft_folder}"
    return out, root / "work" / book_slug / work_name


def render_episode(
    plan: EpisodePlan,
    *,
    settings: VideoSettings,
    theme: ThemeSkin,
    root: Path,
    book_slug: str,
    episode_id: str,
    badge_text: str,
    slots: int,
    draft: bool,
    draft_folder: str = "draft",
    sound: SoundJob | None = None,
    art: ArtSet | None = None,
    listing: Listing | None = None,
    upload: UploadSettings | None = None,
    look: CaseLook | None = None,
    pov_art: ColdOpenArt | None = None,
    pov_still: Path | None = None,
    fresh: bool = False,
    moments: MomentStage | None = None,
) -> EpisodeResult:
    out, work = episode_folders(root, book_slug, episode_id, draft, draft_folder)
    video = out / "video.mp4"
    silent = work / "silent.mp4" if sound else video
    clear_scenes(out / SCENE_FOLDER)
    stats = render_video(
        plan.segments,
        silent,
        settings=settings,
        theme=theme,
        root=root,
        work=work,
        badge_text=badge_text,
        slots=slots,
        art=art,
        look=look,
        pov_art=pov_art,
        pov_still=pov_still,
        fresh=fresh,
        moments=moments,
    )
    out.mkdir(parents=True, exist_ok=True)  # with sound, the render wrote only to work/
    sound_result = add_sound(plan, sound, silent, video, work) if sound else None
    chapters = out / "chapters.txt"
    chapters.write_text(chapters_text(plan.chapters), encoding="utf-8")
    script, rounds = out / "script.txt", out / "rounds.json"
    script.write_text(script_text(plan), encoding="utf-8")
    rounds.write_text(round_list_text(plan), encoding="utf-8")
    if plan.cues:  # the `release` command uploads these as the video's own captions
        (out / "captions.en.srt").write_text(srt_text(plan.cues), encoding="utf-8")
    write_scenes(video, scenes_of(plan), out / SCENE_FOLDER, settings.stage, settings.render)
    credits = ""
    if sound:
        credits = music_block(credit_texts(sound.settings, audio_dir(root), plan))
    description = tags = None
    if listing and upload:
        # The owner pastes these into YouTube. The tool never uploads.
        description, tags = out / "description.md", out / "tags.txt"
        description.write_text(
            description_text(listing, upload, chapters_text(plan.chapters), credits),
            encoding="utf-8",
        )
        tags.write_text(tags_text(listing, upload), encoding="utf-8")
    elif credits:
        (out / "description.md").write_text(credits, encoding="utf-8")
    return EpisodeResult(
        video,
        chapters,
        stats,
        slots,
        sound_result,
        script,
        rounds,
        description,
        tags,
    )


def render_video(
    segments: Sequence[SegmentSpec],
    video: Path,
    *,
    settings: VideoSettings,
    theme: ThemeSkin,
    root: Path,
    work: Path,
    badge_text: str,
    slots: int,
    art: ArtSet | None = None,
    look: CaseLook | None = None,
    pov_art: ColdOpenArt | None = None,
    pov_still: Path | None = None,
    fresh: bool = False,
    moments: MomentStage | None = None,
) -> RenderStats:
    """Render the segments that the cache does not hold, and join all of them into `video`.
    With `fresh`, render every segment again and keep the new clips (ADR 0026)."""
    # Temp clips live in work/ (CLAUDE.md).
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    video.parent.mkdir(parents=True, exist_ok=True)
    hyperframes = HyperFramesRunner(
        root / settings.character.hyperframes_home, settings.character.hyperframes_workers
    )
    renderer = PillowSegmentRenderer(
        settings,
        theme,
        fonts_dir(root),
        work,
        badge_text,
        art=art,
        hyperframes=hyperframes,
        look=look,
        pov_art=pov_art,
        pov_still=pov_still,
        moments=moments,
    )
    homes = [
        root / settings.character.hyperframes_home,
        root / settings.pov_cold_open.hyperframes_home,
    ]
    started = time.perf_counter()
    cache, keys = _cache_keys(segments, renderer, homes, root)
    clips: list[Path | None] = [None] * len(segments)
    jobs, positions = [], []
    for position, segment in enumerate(segments):
        name = f"{segment.index:03d}_{segment.kind}"
        target = work / f"{name}.mp4"
        if cache and not fresh and cache.fetch(keys[position], target):
            clips[position] = target
            continue
        # A scene uses the capture workers of HyperFrames, so it costs that many slots.
        heavy = (
            segment.kind == "character_scene"
            or is_clue_segment(segment)
            or (
                segment.kind == "pov_cold_open"
                and segment.pov_cold_open is not None
                and segment.pov_cold_open.mode != FLASH
            )
        )
        cost = min(slots, settings.character.hyperframes_workers) if heavy else 1
        jobs.append(RenderJob(name, cost, segment))
        positions.append(position)
    if jobs:
        with ProcessPoolExecutor(max_workers=slots) as pool:
            for position, clip in zip(
                positions, run_jobs(jobs, renderer, pool, slots), strict=True
            ):
                clips[position] = clip
    if jobs and cache:
        # A clip is kept only if nothing that made it changed while it rendered.
        _after, keys_after = _cache_keys(segments, renderer, homes, root)
        for position in positions:
            if keys[position] == keys_after[position]:
                cache.store(keys[position], clips[position])
    seconds = time.perf_counter() - started
    print(f"clips: rendered {len(jobs)} of {len(segments)}, the rest came from the cache")
    list_file = work / "concat.txt"
    list_file.write_text(concat_list_text(clips), encoding="utf-8")
    subprocess.run(concat_args(list_file, video), check=True)
    return RenderStats(seconds, tuple(keys), tuple(positions))


def _cache_keys(
    segments: Sequence[SegmentSpec],
    renderer: PillowSegmentRenderer,
    homes: list[Path],
    root: Path,
) -> tuple[SegmentCache | None, list[str]]:
    """No cache and empty keys when a clip cannot be proved unchanged: every clip renders."""
    try:
        cache = SegmentCache(
            root / "cache" / "segments", renderer, toolchain(homes), fonts_dir(root)
        )
        return cache, cache.keys(segments)
    except (Uncacheable, OSError) as error:
        print(f"warning: no clip cache for this render: {error}")
        return None, [""] * len(segments)
