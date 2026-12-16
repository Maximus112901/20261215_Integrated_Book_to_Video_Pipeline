"""The review files of a render: one MP4 per scene in `scenes/`, cut from the finished video."""

import re
import subprocess
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import cut_scene_args
from kdp_longform.application.scenes import Scene
from kdp_longform.domain.settings import RenderSettings, StageSettings

SCENE_FOLDER = "scenes"
SHEET_NAME = "scenes.md"
# Only names that this tool writes are removed. A note that the owner keeps there stays.
SCENE_FILE = re.compile(r"\d{2,}-[a-z0-9-]+\.mp4")
CUTS_AT_ONCE = 4  # each ffmpeg uses several threads of its own


def clear_scenes(folder: Path) -> None:
    """Before the video changes, so a render that fails leaves no scene of the older video."""
    if not folder.is_dir():
        return
    for path in folder.iterdir():
        if SCENE_FILE.fullmatch(path.name) or path.name == SHEET_NAME:
            path.unlink()


def write_scenes(
    video: Path,
    scenes: Sequence[Scene],
    folder: Path,
    stage: StageSettings,
    render: RenderSettings,
) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)

    def cut(scene: Scene) -> Path:
        output = folder / scene.file_name
        command = cut_scene_args(stage, render, video, output, scene.first_frame, scene.frames)
        subprocess.run(command, check=True)
        return output

    with ThreadPoolExecutor(max_workers=CUTS_AT_ONCE) as pool:
        return list(pool.map(cut, scenes))
