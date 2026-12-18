"""Renders one segment to an MP4 clip: Pillow or HyperFrames draws the frames, ffmpeg encodes
them. Character scenes and clue scenes go through HyperFrames on the GSAP engine (ADR 0024).

The renderer is a plain picklable object, so a process pool can run it. Each worker builds its
own fonts and composer, and nothing is shared between segments.
"""

import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from kdp_longform.adapters.ffmpeg_commands import encode_segment_args, transcode_clip_args
from kdp_longform.application.render_scheduler import RenderJob
from kdp_longform.domain.art import ArtSet
from kdp_longform.domain.case_look import CaseLook
from kdp_longform.domain.cold_open_plan import FLASH
from kdp_longform.domain.episode_plan import SegmentSpec
from kdp_longform.domain.layout import build_layout, build_screen_layout
from kdp_longform.domain.settings import ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.bumper_composer import BumperComposer
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.case_scenery import CaseScenery, scene_look
from kdp_longform.infrastructure.character_page import write_scene_project
from kdp_longform.infrastructure.clue_page import write_clue_project
from kdp_longform.infrastructure.clue_scene_composer import ClueSceneComposer
from kdp_longform.infrastructure.cold_open_composer import PovCaptionComposer, PovFlashComposer
from kdp_longform.infrastructure.cold_open_page import ColdOpenArt, write_cold_open_project
from kdp_longform.infrastructure.coordinate_composer import CoordinateRoundComposer
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.game_composer import GameComposer
from kdp_longform.infrastructure.hyperframes_runner import HyperFramesRunner
from kdp_longform.infrastructure.moment_page import write_moment_project
from kdp_longform.infrastructure.moment_stage import MomentStage, moment_frames
from kdp_longform.infrastructure.pillow_composer import RoundComposer
from kdp_longform.infrastructure.screen_composer import ScreenComposer
from kdp_longform.infrastructure.story_page import write_story_project


def is_clue_segment(segment: SegmentSpec) -> bool:
    """A clue scene on the GSAP engine (ADR 0024). Other case screens stay on Pillow."""
    return (
        segment.kind == "case_screen"
        and segment.round_plan is not None
        and segment.round_plan.kind == "clue"
    )


def _has_gsap(runner: HyperFramesRunner | None) -> bool:
    """Without the install, a moment or a story screen is drawn by Pillow. A real render checks
    the install first and fails (`main._check_segments`), so only tests take that path."""
    return runner is not None and runner.gsap.is_file()


def is_story_segment(segment: SegmentSpec) -> bool:
    """A story screen on the HyperFrames engine (ADR 0028). The spot-the-difference game shows
    grid cells, so it stays on Pillow, as every puzzle round does."""
    plan = segment.round_plan
    return (
        segment.kind == "case_screen"
        and plan is not None
        and plan.kind not in ("clue", "pov_caption")
        and not (plan.game is not None and plan.game.rows)
    )


def uses_hyperframes(segment: SegmentSpec, has_look: bool) -> bool:
    """A segment whose clip HyperFrames draws, so it costs the capture workers. A case without a
    theme has no look, and Pillow draws its story screens."""
    if segment.kind == "pov_cold_open":
        return segment.pov_cold_open is not None and segment.pov_cold_open.mode != FLASH
    return (
        segment.kind in ("character_scene", "moment")
        or is_clue_segment(segment)
        or (has_look and is_story_segment(segment))
    )


def frame_source(
    segment: SegmentSpec,
    badge_text: str,
    settings: VideoSettings,
    theme: ThemeSkin,
    fonts: FontRegistry,
    art: ArtSet | None = None,
    look: CaseLook | None = None,
    pov_still: Path | None = None,
    moments: MomentStage | None = None,
) -> Callable[[int], Image.Image]:
    """The segment's frames by index. Building it also checks its fonts and its text.

    A masked or unmasked POV segment is a HyperFrames clip, never drawn here: this returns its
    beat-7 still, which is what a still check or a segment still should show of it anyway."""
    painter = ArtPainter(art, settings, segment.art_index) if art else None
    if segment.kind == "moment":
        if moments is None or segment.moment is None:
            raise RuntimeError("a moment segment needs its moment and the moment stage")
        return moment_frames(
            segment.moment,
            moments,
            badge_text,
            settings,
            theme,
            fonts,
            build_screen_layout(settings, bool(art and art.cover)),
            art.rig if art else None,
            painter,
        )
    if segment.kind == "bumper":
        return BumperComposer(
            segment.title, segment.text, segment.frames, settings, theme, fonts, painter
        ).frame
    screen_layout = build_screen_layout(settings, bool(art and art.cover))
    if segment.kind == "pov_cold_open" and segment.pov_cold_open is not None:
        flash = PovFlashComposer(
            segment.pov_cold_open,
            badge_text,
            settings,
            theme,
            fonts,
            screen_layout,
            segment.frames / settings.stage.fps,
            still=pov_still,
            art=painter,
        )
        return lambda index: flash.frame(index / settings.stage.fps)
    if (
        segment.kind == "case_screen"
        and segment.round_plan is not None
        and segment.round_plan.kind == "pov_caption"
    ):
        caption = PovCaptionComposer(
            segment.round_plan,
            badge_text,
            settings,
            theme,
            fonts,
            screen_layout,
            still=pov_still,
            art=painter,
        )
        return lambda index: caption.frame((segment.start_frame + index) / settings.stage.fps)
    composer = segment_composer(
        segment, badge_text, settings, theme, fonts, art, painter, look, pov_still
    )
    fps = settings.stage.fps
    return lambda index: composer.frame((segment.start_frame + index) / fps)


def segment_composer(
    segment: SegmentSpec,
    badge_text: str,
    settings: VideoSettings,
    theme: ThemeSkin,
    fonts: FontRegistry,
    art: ArtSet | None,
    painter: ArtPainter | None,
    look: CaseLook | None,
    pov_still: Path | None,
):
    """The composer of a round or a case screen. A story page cuts its layers from it too."""
    scenery = CaseScenery(look, segment.backdrop, settings.case_look) if look else None
    extra = {"scenery": scenery} if scenery else {}
    if segment.kind == "case_screen":
        screens = {
            "clue": ClueSceneComposer,
            "game": GameComposer,
        }
        kind = screens.get(segment.round_plan.kind, ScreenComposer)
        if kind is ScreenComposer and pov_still is not None:
            extra["pov_still"] = pov_still
        layout = build_screen_layout(settings, bool(art and art.cover))
    else:
        kind = {"case_round": CaseRoundComposer, "coordinate_round": CoordinateRoundComposer}.get(
            segment.kind, RoundComposer
        )
        layout = build_layout(settings, bool(art and art.scenes))
    return kind(segment.round_plan, badge_text, settings, theme, fonts, layout, painter, **extra)


@dataclass(frozen=True)
class PillowSegmentRenderer:
    settings: VideoSettings
    theme: ThemeSkin
    font_folder: Path
    work_folder: Path
    badge_text: str
    ffmpeg: str = "ffmpeg"
    art: ArtSet | None = None
    hyperframes: HyperFramesRunner | None = None
    look: CaseLook | None = None
    pov_art: ColdOpenArt | None = None  # the rigs, room and fonts of a POV cold open (ADR 0023)
    pov_still: Path | None = None  # its beat-7 still PNG, for the flash, the caption and boards
    moments: MomentStage | None = None  # the plates and rules of the moment scenes (ADR 0011)

    def render(self, job: RenderJob) -> Path:
        segment: SegmentSpec = job.payload
        if segment.kind == "character_scene":
            return self._render_scene(job, segment)
        if segment.kind == "pov_cold_open":
            return self._render_pov(job, segment)
        if is_clue_segment(segment) and self.look is not None and self.hyperframes is not None:
            return self._render_clue(job, segment)
        if segment.kind == "moment" and _has_gsap(self.hyperframes):
            return self._render_moment(job, segment)
        if is_story_segment(segment) and self.look is not None and _has_gsap(self.hyperframes):
            return self._render_story(job, segment)
        fonts = FontRegistry(self.font_folder)
        make_frame = frame_source(
            segment,
            self.badge_text,
            self.settings,
            self.theme,
            fonts,
            self.art,
            self.look,
            pov_still=self.pov_still,
            moments=self.moments,
        )
        return self._pillow_clip(job, segment, make_frame)

    def _pillow_clip(
        self, job: RenderJob, segment: SegmentSpec, make_frame: Callable[[int], Image.Image]
    ) -> Path:
        output = self.work_folder / f"{job.key}.mp4"
        command = encode_segment_args(
            self.settings.stage, self.settings.render, output, self.ffmpeg
        )
        process = subprocess.Popen(
            command, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW
        )
        try:
            for index in range(segment.frames):
                process.stdin.write(make_frame(index).tobytes())
            process.stdin.close()
            error_text = process.stderr.read().decode("utf-8", "replace")
            if process.wait() != 0:
                raise RuntimeError(f"ffmpeg failed: {error_text.strip()[-400:]}")
        except BaseException:
            process.kill()
            raise
        return output

    def _render_scene(self, job: RenderJob, segment: SegmentSpec) -> Path:
        """HyperFrames draws the whole clip, then ffmpeg re-encodes it like every other clip."""
        if self.art is None or self.art.rig is None or self.hyperframes is None:
            raise RuntimeError("a character scene needs a cleared rig and the HyperFrames runner")
        rig, scene = self.art.rig, segment.scene
        project = self.work_folder / f"{job.key}_page"
        raw = self.work_folder / f"{job.key}_raw.mp4"
        top = self.theme.colors["background_top"]
        bottom = self.theme.colors["background_bottom"]
        write_scene_project(
            project,
            rig.character,
            Path(rig.book_folder),
            self.settings.character,
            self.settings.stage,
            self.settings.safe_zone.area(self.settings.stage),
            f"linear-gradient({top}, {bottom})",
            scene,
            segment.frames,
            first_frame=segment.start_frame,
            look=scene_look(
                self.look,
                segment.backdrop,
                scene.card,
                self.theme,
                FontRegistry(self.font_folder),
                self.settings.case_look,
            ),
            connector=rig.connector,
            gsap=self.hyperframes.gsap,
        )

        self._finish_clip(job, segment, raw)
        return self.work_folder / f"{job.key}.mp4"

    def _render_clue(self, job: RenderJob, segment: SegmentSpec) -> Path:
        """HyperFrames draws the clue scene, then ffmpeg re-encodes it like every other clip."""
        assert self.look is not None and self.hyperframes is not None
        project = self.work_folder / f"{job.key}_page"
        raw = self.work_folder / f"{job.key}_raw.mp4"
        write_clue_project(
            project,
            segment.round_plan,
            frames=segment.frames,
            first_frame=segment.start_frame,
            settings=self.settings,
            theme=self.theme,
            fonts=FontRegistry(self.font_folder),
            scenery=CaseScenery(self.look, segment.backdrop, self.settings.case_look),
            layout=build_screen_layout(self.settings, bool(self.art and self.art.cover)),
            badge_text=self.badge_text,
            gsap=self.hyperframes.gsap,
            cover=Path(self.art.cover.source) if self.art and self.art.cover else None,
        )
        self._finish_clip(job, segment, raw)
        return self.work_folder / f"{job.key}.mp4"

    def _render_story(self, job: RenderJob, segment: SegmentSpec) -> Path:
        """HyperFrames moves the layers that the screen's composer draws (ADR 0028)."""
        assert self.look is not None and self.hyperframes is not None
        project = self.work_folder / f"{job.key}_page"
        raw = self.work_folder / f"{job.key}_raw.mp4"
        layout = build_screen_layout(self.settings, bool(self.art and self.art.cover))
        composer = segment_composer(
            segment,
            self.badge_text,
            self.settings,
            self.theme,
            FontRegistry(self.font_folder),
            self.art,
            ArtPainter(self.art, self.settings, segment.art_index) if self.art else None,
            self.look,
            self.pov_still,
        )
        write_story_project(
            project,
            composer,
            segment.round_plan,
            frames=segment.frames,
            first_frame=segment.start_frame,  # a long screen is cut into parts that must join
            settings=self.settings,
            theme=self.theme,
            layout=layout,
            gsap=self.hyperframes.gsap,
            seed=self.settings.character.seed,
        )
        self._finish_clip(job, segment, raw)
        return self.work_folder / f"{job.key}.mp4"

    def _render_moment(self, job: RenderJob, segment: SegmentSpec) -> Path:
        """HyperFrames draws one moment (ADR 0028)."""
        if segment.moment is None or self.moments is None:
            raise RuntimeError("a moment segment needs its moment and the moment stage")
        project = self.work_folder / f"{job.key}_page"
        raw = self.work_folder / f"{job.key}_raw.mp4"
        write_moment_project(
            project,
            segment.moment,
            frames=segment.frames,
            stage=self.moments,
            badge_text=self.badge_text,
            settings=self.settings,
            theme=self.theme,
            fonts=FontRegistry(self.font_folder),
            layout=build_screen_layout(self.settings, bool(self.art and self.art.cover)),
            rig=self.art.rig if self.art else None,
            art=ArtPainter(self.art, self.settings, segment.art_index) if self.art else None,
            gsap=self.hyperframes.gsap,
            accent=self.theme.colors["accent"],
        )
        self._finish_clip(job, segment, raw)
        return self.work_folder / f"{job.key}.mp4"

    def _render_pov(self, job: RenderJob, segment: SegmentSpec) -> Path:
        """One POV cold open segment (ADR 0023): the masked opening or the unmasked replay is a
        whole HyperFrames clip; the flash is the beat-7 still pushed in, drawn by Pillow."""
        plan = segment.pov_cold_open
        if plan is None:
            raise RuntimeError("a pov_cold_open segment needs its plan")
        fps = self.settings.stage.fps
        if plan.mode == FLASH:
            fonts = FontRegistry(self.font_folder)
            composer = PovFlashComposer(
                plan,
                self.badge_text,
                self.settings,
                self.theme,
                fonts,
                build_screen_layout(self.settings, bool(self.art and self.art.cover)),
                segment.frames / fps,
                still=self.pov_still,
                art=ArtPainter(self.art, self.settings, segment.art_index) if self.art else None,
            )
            return self._pillow_clip(job, segment, lambda index: composer.frame(index / fps))
        if self.pov_art is None or self.hyperframes is None:
            raise RuntimeError(
                "a masked or unmasked POV cold open needs its rigs and the HyperFrames runner"
            )
        project = self.work_folder / f"{job.key}_page"
        raw = self.work_folder / f"{job.key}_raw.mp4"
        write_cold_open_project(
            project,
            self.pov_art,
            plan.lines,
            plan.card,
            self.settings.pov_cold_open,
            self.settings.stage,
        )
        self._finish_clip(
            job, segment, raw, variables=project / f"variables-{plan.mode}.json", fps=fps
        )
        return self.work_folder / f"{job.key}.mp4"

    def _finish_clip(
        self,
        job: RenderJob,
        segment: SegmentSpec,
        raw: Path,
        variables: Path | None = None,
        fps: int | None = None,
    ) -> None:
        """Render the HyperFrames project at `raw`, then re-encode it like a Pillow clip."""
        assert self.hyperframes is not None
        project = self.work_folder / f"{job.key}_page"
        output = self.work_folder / f"{job.key}.mp4"
        self.hyperframes.render(project, raw, variables, fps)
        command = transcode_clip_args(
            self.settings.stage, self.settings.render, raw, output, segment.frames, self.ffmpeg
        )
        done = subprocess.run(
            command, capture_output=True, text=True, creationflags=NO_WINDOW, check=False
        )
        if done.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {done.stderr.strip()[-400:]}")


NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
