"""One frame of a character scene as a PNG, for checking a pose without a clip."""

import subprocess
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import first_frame_png_args
from kdp_longform.domain.art import ArtSet
from kdp_longform.domain.episode_plan import SegmentSpec
from kdp_longform.domain.settings import ThemeSkin, VideoSettings
from kdp_longform.infrastructure.character_page import SceneLook, write_scene_project
from kdp_longform.infrastructure.hyperframes_runner import HyperFramesRunner

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def render_scene_still(
    segment: SegmentSpec,
    index: int,
    art: ArtSet,
    settings: VideoSettings,
    theme: ThemeSkin,
    runner: HyperFramesRunner,
    work: Path,
    output: Path,
    ffmpeg: str = "ffmpeg",
    look: SceneLook | None = None,
) -> None:
    """Draw frame `index` of the scene. HyperFrames renders a one-frame page, not the whole scene.

    The pose comes from the same Python maths as the video, so the still shows what the video
    shows at that time. `work` is a temporary folder.
    """
    if art.rig is None or segment.scene is None:
        raise RuntimeError("a character scene needs a cleared rig")
    top = theme.colors["background_top"]
    bottom = theme.colors["background_bottom"]
    work.mkdir(parents=True, exist_ok=True)
    project = work / "page"
    raw = work / "one_frame.mp4"
    write_scene_project(
        project,
        art.rig.character,
        Path(art.rig.book_folder),
        settings.character,
        settings.stage,
        settings.safe_zone.area(settings.stage),
        f"linear-gradient({top}, {bottom})",
        segment.scene,
        1,
        first_frame=index,
        look=look,
        connector=art.rig.connector,
        gsap=runner.gsap,
    )
    runner.render(project, raw)
    output.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(
        first_frame_png_args(raw, output, ffmpeg),
        capture_output=True,
        text=True,
        creationflags=NO_WINDOW,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {done.stderr.strip()[-400:]}")
