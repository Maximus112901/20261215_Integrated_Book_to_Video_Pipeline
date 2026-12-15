"""Renders a draft of two moments on synthetic placeholder plates (ADR 0011, D3 draft).

The plates are drawn by code and every frame names them, so the clip cannot pass for a real
episode. Output: output/draft-moments/moments-placeholder.mp4, which is git-ignored.
Run from video/: uv run python scripts/moment_draft.py
"""

import subprocess
import sys
from pathlib import Path

from PIL import ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from kdp_longform.domain.moment import (  # noqa: E402
    Actor,
    EffectUse,
    Keyframe,
    Moment,
    Shot,
)
from kdp_longform.infrastructure.config import load_video_settings  # noqa: E402
from kdp_longform.infrastructure.moment_files import load_moment_rules  # noqa: E402
from kdp_longform.infrastructure.moment_render import (  # noqa: E402
    loop_problem,
    render_moment_frame,
)
from kdp_longform.infrastructure.placeholder_plates import PlaceholderPlates  # noqa: E402

LABEL = "DRAFT - placeholder plates - silhouette actors"


def moments() -> list[Moment]:
    walker = Actor(
        "silhouette",
        "right",
        1.0,
        (
            Keyframe(0.0, 0.15, 0.92, "flat", "flat"),
            Keyframe(3.0, 0.5, 0.92, "flat", "flat"),
            Keyframe(6.0, 0.85, 0.92, "flat", "flat"),
        ),
    )
    discovery = Moment(
        "discovery",
        "discovery",
        (
            Shot("galley-wide", "push", 3.0, "dissolve"),
            Shot("galley-close", "pan_right", 3.0, "cut"),
        ),
        (walker,),
        (),
        (EffectUse("dust", 0.6), EffectUse("light_pool", 1.0), EffectUse("vignette", 0.7)),
        False,
        (),
    )
    waiting = Moment(
        "waiting",
        "lineup",
        (Shot("library-medium", "push", 4.0, "cut"),),
        (),
        (),
        (EffectUse("lamp_swing", 0.8), EffectUse("smoke", 0.5)),
        True,
        (),
    )
    return [discovery, waiting]


def main() -> None:
    settings = load_video_settings(ROOT / "config" / "video.toml")
    rules = load_moment_rules(ROOT / "config" / "moments.toml")
    size, fps = (settings.stage.width, settings.stage.height), settings.stage.fps
    plates = PlaceholderPlates()
    out = ROOT / "output" / "draft-moments"
    out.mkdir(parents=True, exist_ok=True)
    target = out / "moments-placeholder.mp4"
    command = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(fps),
        "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(target),
    ]  # fmt: skip
    encoder = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert encoder.stdin is not None
    for moment in moments():
        problem = loop_problem(moment, size, plates, rules) if moment.loop else None
        print(f"{moment.moment_id}: {moment.seconds:g} s, loop check: {problem or 'ok'}")
        for index in range(round(moment.seconds * fps)):
            frame = render_moment_frame(moment, index / fps, size, plates, rules)
            ImageDraw.Draw(frame).text((40, size[1] - 60), LABEL, fill=(255, 255, 255))
            encoder.stdin.write(frame.tobytes())
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise SystemExit("ffmpeg failed")
    print(target)
    # One still per moment's middle, for the review sheet.
    for moment in moments():
        still = render_moment_frame(moment, moment.seconds / 2, size, plates, rules)
        still.save(out / f"{moment.moment_id}.png")


if __name__ == "__main__":
    main()
