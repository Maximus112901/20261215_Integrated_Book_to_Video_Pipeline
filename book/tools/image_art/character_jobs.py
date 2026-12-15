"""Write the image jobs that make or redesign a series character (ADR 0029).

The brief is TOML. Candidates (each variant describes the whole figure):

    kind = "candidates"
    [variants]
    va = "an adult woman detective, full body, ..."

Poses, drawn with our own picked candidate as the reference image:

    kind = "poses"
    reference = "<file name in ComfyUI/input>"
    character = "curly auburn hair, thin glasses and a long purple coat"
    [poses]
    p1 = "She is standing and facing the viewer, full body."

A brief holds subject and style words only: no personal data, brand, trademark, living artist or
real person. For a retry use a new --first-seed and a new jobs file.

Usage, from the repository root:
  uv run --no-project python tools/image_art/character_jobs.py <brief.toml> --name <id>
    --first-seed 3300 [--seeds 4] --to <jobs.json>
"""

import argparse
import json
import re
import tomllib
from pathlib import Path

FLAT = (
    "Minimal flat vector illustration, shapes defined only by solid colour blocks with crisp "
    "edges, absolutely no outlines, no line art, no strokes, no borders, no gradients, no "
    "shading, no shadow, no text"
)
GROUND = "on a plain solid bright green background"
CANDIDATE = FLAT + ", a single object: {description}, centred " + GROUND
POSE = (
    FLAT + ", " + GROUND + ". The same woman as in the reference image, with the same {character}. "
    "She has a clearly drawn face. {description}"
)
WIDTH, HEIGHT = 512, 768
_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def make_jobs(brief: dict, name: str, first_seed: int, seeds: int) -> list[dict]:
    """ValueError when the brief is wrong. Seeds step by ten for each entry."""
    kind = brief.get("kind")
    if kind not in ("candidates", "poses"):
        raise ValueError('the brief needs kind = "candidates" or "poses"')
    table = "variants" if kind == "candidates" else "poses"
    entries = brief.get(table)
    if not isinstance(entries, dict) or not entries:
        raise ValueError(f"the brief needs a [{table}] table")
    if not _NAME.fullmatch(name):
        raise ValueError(f"--name takes lower-case letters, digits and -: {name!r}")
    if seeds < 1:
        raise ValueError("--seeds starts at 1")
    character = str(brief.get("character", "")).strip()
    extra = {}
    if kind == "poses":
        reference = str(brief.get("reference", "")).strip()
        if not reference or not character:
            raise ValueError("a pose brief needs reference and character")
        extra = {"references": [reference]}
    step = max(10, seeds + 1)
    # "m_flat_" tells trace.py to cut the ground of a single object drawn on green.
    prefix = f"m_flat_{name}" if kind == "candidates" else name
    jobs = []
    for number, (entry, description) in enumerate(entries.items()):
        if not _NAME.fullmatch(entry) or not str(description).strip():
            raise ValueError(f"entry {entry!r} needs a lower-case name and a description")
        template = CANDIDATE if kind == "candidates" else POSE
        prompt = template.format(description=str(description).strip(), character=character)
        for offset in range(seeds):
            jobs.append(
                {
                    "name": f"{prefix}_{entry}_s{offset + 1}",
                    "prompt": prompt,
                    "seed": first_seed + number * step + offset + 1,
                    "width": WIDTH,
                    "height": HEIGHT,
                    **extra,
                }
            )
    return jobs


def write_new(path: Path, jobs: list[dict]) -> None:
    """A jobs file is the record of images already made, so none is ever overwritten."""
    if path.exists():
        raise ValueError(f"{path} exists; it may be the record of earlier images. Use a new name")
    path.write_text(json.dumps(jobs, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("brief", type=Path)
    parser.add_argument("--name", required=True)
    parser.add_argument("--first-seed", type=int, required=True)
    parser.add_argument("--seeds", type=int, default=4)
    parser.add_argument("--to", type=Path, required=True)
    arguments = parser.parse_args()
    brief = tomllib.loads(arguments.brief.read_text(encoding="utf-8"))
    jobs = make_jobs(brief, arguments.name, arguments.first_seed, arguments.seeds)
    write_new(arguments.to, jobs)
    for job in jobs:
        print(f"{job['name']}  seed {job['seed']}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
