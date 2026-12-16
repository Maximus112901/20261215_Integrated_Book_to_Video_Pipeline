"""The review files of a render: one MP4 per scene in `scenes/`, cut from the finished video."""

import json
import re
import subprocess
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import cut_scene_args
from kdp_longform.application.scene_changes import (
    changed_scenes,
    manifest_text,
    scene_fingerprints,
    segment_scenes,
)
from kdp_longform.application.scenes import Scene, scenes_of
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.settings import RenderSettings, StageSettings
from kdp_longform.infrastructure.audio_pipeline import SoundJob
from kdp_longform.infrastructure.segment_cache import Fingerprint

SCENE_FOLDER = "scenes"
SHEET_NAME = "scenes.md"
MANIFEST_NAME = "scenes.json"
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


def scene_report(
    folder: Path,
    plan: EpisodePlan,
    keys: Sequence[str],
    rendered: Sequence[int],
    sound: SoundJob | None,
) -> list[str]:
    """What to print after a render: the clips it made, by scene, and the scenes that differ from
    the last render of this folder. It then keeps the new fingerprints in `scenes.json`."""
    scenes = scenes_of(plan)
    owners = segment_scenes(plan, scenes)
    lines = [
        f"rendered: {owners[position].number:02d} {owners[position].title} · "
        f"segment {plan.segments[position].index:03d} {plan.segments[position].kind}"
        for position in rendered
    ]
    fingerprint = Fingerprint()
    line_audio: dict = {}
    shared, pov_sound = "silent", ""
    if sound:
        line_audio = {text: fingerprint.describe(path) for text, path in sound.speech.items()}
        line_audio = {text: json.dumps(found) for text, found in line_audio.items()}
        everywhere = replace(sound, speech={}, cold_open_wav=None)
        shared = json.dumps(fingerprint.describe(everywhere))
        if sound.cold_open_wav:
            pov_sound = json.dumps(fingerprint.describe(sound.cold_open_wav))
    keys = [
        key + pov_sound if key and segment.kind == "pov_cold_open" else key
        for key, segment in zip(keys, plan.segments, strict=True)
    ]
    found = scene_fingerprints(plan, scenes, keys, line_audio, shared)
    manifest = folder / MANIFEST_NAME
    if manifest.is_file():
        changed = changed_scenes(manifest.read_text(encoding="utf-8"), found)
    else:
        changed = None
    if changed is None:
        lines.append("scenes changed: not known, there is no earlier render to compare with")
    else:
        names = ", ".join(scenes[number - 1].file_name for number in changed)
        lines.append(
            f"scenes changed: {len(changed)} of {len(scenes)}" + f": {names}" * bool(names)
        )
    manifest.write_text(manifest_text(found), encoding="utf-8")
    return lines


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
