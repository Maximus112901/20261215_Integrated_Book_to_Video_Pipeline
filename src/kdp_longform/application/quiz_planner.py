"""Turns an approved episode spec into segments and chapters. Plans only, never draws."""

import dataclasses

from kdp_longform.application.chapters import check_chapters
from kdp_longform.domain.book import Book
from kdp_longform.domain.episode import EpisodeSpec
from kdp_longform.domain.episode_plan import (
    Chapter,
    EpisodePlan,
    SegmentSpec,
    round_parts,
    whole_frames,
)
from kdp_longform.domain.round_plan import plan_round
from kdp_longform.domain.settings import VideoSettings


def act_title(index: int, level: str) -> str:
    return f"Act {index + 1}: {level.replace('_', ' ').capitalize()}"


def plan_episode(spec: EpisodeSpec, book: Book, settings: VideoSettings) -> EpisodePlan:
    fps = settings.stage.fps
    total_points = sum(len(round_.targets) for act in spec.acts for round_ in act.rounds)
    puzzles = {puzzle.position: puzzle for puzzle in book.puzzles}
    segments: list[SegmentSpec] = []
    chapters: list[Chapter] = []
    elapsed_frames = 0
    offered = 0

    def add(segment: SegmentSpec) -> None:
        nonlocal elapsed_frames
        segments.append(segment)
        elapsed_frames += segment.frames

    for act_index, act in enumerate(spec.acts):
        title = act_title(act_index, act.level)
        chapters.append(Chapter(elapsed_frames / fps, title))
        add(
            SegmentSpec(
                len(segments),
                "bumper",
                whole_frames(settings.pacing.bumper_s, fps),
                title,
                act.bumper_line,
                art_index=act_index,
            )
        )
        for round_ in act.rounds:
            puzzle = puzzles[round_.puzzle]
            grid = next(item for item in puzzle.grids if item.grid_id == round_.grid_id)
            plan = plan_round(
                grid,
                list(round_.targets),
                act.level,
                title=title,
                subtitle=f"Puzzle {puzzle.position} · {puzzle.subtheme}",
                pacing=settings.pacing,
                timer=settings.timer,
                points_offered_before=offered,
                points_total=total_points,
            )
            offered += len(round_.targets)
            for part in round_parts(
                len(segments), "round", title, plan, fps, settings.render.max_segment_s
            ):
                add(dataclasses.replace(part, art_index=act_index))
    result = EpisodePlan(tuple(segments), tuple(chapters), fps)
    check_chapters(result.chapters, result.duration_s, settings.chapters)
    return result
