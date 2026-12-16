"""Which scenes differ from the last render of a folder, and which scene each clip is in.

A scene's fingerprint covers its picture (the clip keys) and its sound (the lines, their audio
and the effects). `scenes.json` keeps the fingerprints of the last render that finished.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence

from kdp_longform.application.scenes import Scene
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.narration import pause_after_s, speed_of


def segment_scenes(plan: EpisodePlan, scenes: Sequence[Scene]) -> list[Scene]:
    """The scene of each segment of the plan."""
    found, elapsed = [], 0
    for segment in plan.segments:
        found.append(next(scene for scene in scenes if scene.holds(elapsed / plan.fps)))
        elapsed += segment.frames
    return found


def scene_fingerprints(
    plan: EpisodePlan,
    scenes: Sequence[Scene],
    keys: Sequence[str],
    line_audio: Mapping[str, str],
    sound_digest: str,
) -> list[tuple[str, str]]:
    """(title, fingerprint) per scene. `keys` has one clip key per segment, "" for a clip that
    cannot be described, which gives its scene an empty fingerprint. `line_audio` maps a spoken
    line to the digest of its audio, and `sound_digest` covers what every scene shares."""
    parts = {scene.number: [sound_digest, scene.frames] for scene in scenes}
    unknown = set()
    for scene, key in zip(segment_scenes(plan, scenes), keys, strict=True):
        parts[scene.number].append(key)
        if not key:
            unknown.add(scene.number)
    for scene in scenes:
        for cue in plan.cues:
            if scene.holds(cue.start_s):
                parts[scene.number].append(
                    [
                        round(cue.start_s - scene.start_s, 3),
                        str(cue.text),
                        speed_of(cue.text),
                        pause_after_s(cue.text),
                        line_audio.get(cue.text, ""),
                    ]
                )
        parts[scene.number] += [
            [round(event.start_s - scene.start_s, 3), event.sound]
            for event in plan.sounds
            if scene.holds(event.start_s)
        ]
    return [
        (
            scene.title,
            ""
            if scene.number in unknown
            else hashlib.sha256(json.dumps(parts[scene.number]).encode("utf-8")).hexdigest(),
        )
        for scene in scenes
    ]


def manifest_text(fingerprints: Sequence[tuple[str, str]]) -> str:
    return json.dumps({"scenes": fingerprints}, indent=1) + "\n"


def changed_scenes(old_text: str, fingerprints: Sequence[tuple[str, str]]) -> list[int] | None:
    """Numbers of the scenes that differ from the manifest, or None when it cannot be read.
    Scenes match by title, so a new scene does not mark every scene after it."""
    try:
        old = _by_title(json.loads(old_text)["scenes"])
    except (ValueError, KeyError, TypeError):
        return None
    return [
        number
        for number, (title, found) in enumerate(_by_title(fingerprints).items(), start=1)
        if not found or old.get(title) != found
    ]


def _by_title(fingerprints: Sequence[Sequence[str]]) -> dict[tuple[str, int], str]:
    seen: dict[str, int] = {}
    result = {}
    for title, fingerprint in fingerprints:
        seen[title] = seen.get(title, 0) + 1
        result[title, seen[title]] = fingerprint
    return result
