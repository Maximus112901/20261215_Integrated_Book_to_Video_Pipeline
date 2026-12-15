"""Compose a case scene from posed rigs over a drawn background, in the six greys (ADR 0040).

An outside tool run by hand. It writes scene-<n>.svg, its reference pictures and its LICENCES.toml
entry into a candidates folder laid out like designs/<slug>/interior/. The scene then goes the way
of every case scene: the likeness check and `sign_scene.py`, `preview`, and the owner's approval.
It never writes into designs/.

The scene file, on a 1200 x 900 page:

    scene = 1                       # the mystery number
    [[shape]]                       # the background, drawn in order
    fill = "#E5E5E5"                # one of the six greys
    polygon = [[0, 640], [1200, 640], [1200, 900], [0, 900]]
    [[figure]]
    rig = "auburn-curls"            # the series character; or, for a suspect:
    # body = "kit-a"
    # head = "kit-c"
    # colour = ""
    pose = "think"
    expression = "thinking"
    x = 300                         # the middle of the figure at rest
    floor = 860                     # where the feet stand
    height = 700                    # of the figure at rest

All suspects of a scene take one pose and one expression, so the picture singles none of them out.
A book with a companion cannot use a posed scene: this tool draws no companion.

The rigs and the kit pass their whole gate, the owner's likeness records included. `--trial` reads
unsigned candidates for a look. A trial scene says so in its record, and sign_scene.py refuses it.

Usage, from the repository root:
  uv run python tools/image_art/pose_scene.py <scene.toml> <candidates folder>
    [--rigs <folder>] [--kit <folder>] [--trial]
"""

import argparse
import shutil
import sys
import tomllib
from pathlib import Path

from greys import nearest_grey
from job_records import (
    SCENE_LIKENESS_FORM,
    TRIAL_MARK,
    asset_table,
    full_figure_part,
    part_table,
)
from pose_sheet import candidate_rig

from puzzlebook.design.character import load_character
from puzzlebook.design.design_folder import GREYS
from puzzlebook.design.kit import KIT_DIR, load_kit, read_kit, suspect
from puzzlebook.design.pose import (
    bounds,
    compose,
    load_expressions,
    load_poses,
    map_path,
    svg_of,
)
from puzzlebook.design.rig import RIGS_DIR, load_rig

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".claude/skills/interior-art/scripts"))

from stage_art import merged_licences  # noqa: E402

PAGE = (0, 0, 1200, 900)


def shape_path(shape: dict) -> tuple[str, str]:
    fill = str(shape["fill"]).upper()
    if fill not in GREYS:
        raise ValueError(f"a background shape takes one of the six greys, not {fill}")
    points = shape["polygon"]
    if len(points) < 3:
        raise ValueError("a polygon needs three points")
    return "M" + "L".join(f"{x:g} {y:g}" for x, y in points) + "Z", fill


def placed(paths, rest_paths, x: float, floor: float, height: float) -> list[tuple[str, str]]:
    """The posed paths scaled and moved so that the figure at rest is `height` tall, stands on
    `floor` and has its middle at `x`."""
    left, top, right, bottom = bounds(rest_paths)
    scale = height / (bottom - top)
    middle = (left + right) / 2

    def point(px: float, py: float) -> tuple[float, float]:
        return x + (px - middle) * scale, floor + (py - bottom) * scale

    return [(map_path(d, point), fill) for d, fill in paths]


def character_greys(character_id: str) -> dict[str, str]:
    """Each colour of the character -> the grey she takes in every picture."""
    spec = load_character(character_id).spec
    return {
        colour.upper(): spec.grey_anchors[seen].upper()
        for seen, colour in spec.colour_anchors.items()
        if seen in spec.grey_anchors
    }


def grey_of(fill: str, greys: dict[str, str]) -> str:
    known = greys.get(fill.upper())
    return known or nearest_grey(*(int(fill[start : start + 2], 16) for start in (1, 3, 5)))


def build(scene: dict, rigs_dir: Path, kit_dir: Path, trial: bool = False):
    """The scene's SVG, and per source figure (name, rig folder, is the series character)."""
    poses, expressions = load_poses(), load_expressions()
    figures = scene.get("figure", [])
    leads = [one for one in figures if "rig" in one]
    if len(leads) != 1:
        raise ValueError("a case scene shows the series character exactly once")
    suspects = [one for one in figures if "rig" not in one]
    if len({(one["pose"], one["expression"]) for one in suspects}) > 1:
        raise ValueError("give every suspect the same pose and expression, so none stands out")
    drawn = [shape_path(shape) for shape in scene.get("shape", [])]
    sources: dict[str, tuple[Path, bool]] = {}
    kit = None
    if suspects:
        kit = read_kit(kit_dir, candidate_rig) if trial else load_kit(kit_dir)
    for one in figures:
        pose, expression = poses[one["pose"]], expressions[one["expression"]]
        if "rig" in one:
            load = candidate_rig if trial else load_rig
            pieces = load(one["rig"], rigs_dir).pieces()
            greys = character_greys(one["rig"])
            sources[one["rig"]] = (rigs_dir / one["rig"], True)
        else:
            chosen = suspect(kit, one["body"], one["head"], one.get("colour", ""))
            pieces = chosen.pieces
            greys = {key.upper(): value.upper() for key, value in kit.spec.greys.items()}
            for name in (one["body"], one["head"]):
                sources.setdefault(name, (kit_dir / name, False))
        swaps = pose.swaps() | expression.swaps()
        paths = compose(pieces, pose.turns, swaps, pose.front)
        paths = placed(paths, compose(pieces), one["x"], one["floor"], one["height"])
        drawn += [(d, grey_of(fill, greys)) for d, fill in paths]
    return svg_of(drawn, PAGE), sources, leads[0]["rig"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scene", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--rigs", type=Path, default=RIGS_DIR)
    parser.add_argument("--kit", type=Path, default=KIT_DIR)
    parser.add_argument("--trial", action="store_true", help="read unsigned candidates")
    arguments = parser.parse_args()
    if "books" in arguments.folder.resolve().parts and "assets" in arguments.folder.resolve().parts:
        raise ValueError("write to a candidates folder, never into assets/books/")
    scene = tomllib.loads(arguments.scene.read_text(encoding="utf-8"))
    number = int(scene["scene"])
    svg, sources, character = build(scene, arguments.rigs, arguments.kit, arguments.trial)
    reference = arguments.folder / "reference"
    reference.mkdir(parents=True, exist_ok=True)
    name = f"scene-{number}.svg"
    source = "Composed by pose_scene.py from posed rigs over a background that Claude drew"
    if arguments.trial:
        source += f". {TRIAL_MARK}"
    entry = "\n" + asset_table(name, source)
    tracer = "posed from the rig by pose_scene.py (ADR 0040)"
    for figure, (folder, is_character) in sources.items():
        record = full_figure_part(folder / "LICENCES.toml")
        copy = f"scene-{number}-{figure}.png"
        shutil.copyfile(folder / "reference" / record["reference"], reference / copy)
        extra = {"scope": "scene", "character": character} if is_character else {}
        entry += part_table(figure, record, copy, tracer, **extra) + "\n"
    (arguments.folder / name).write_text(svg + "\n", encoding="utf-8", newline="\n")
    licences = arguments.folder / "LICENCES.toml"
    old = licences.read_text(encoding="utf-8") if licences.is_file() else ""
    form = "" if arguments.trial else "\n" + SCENE_LIKENESS_FORM  # a trial is never signed
    text = merged_licences(old, {name: entry + form})
    licences.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {arguments.folder / name}; sign it with sign_scene.py after the check")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError) as error:
        raise SystemExit(f"Error: {error!r}") from error
