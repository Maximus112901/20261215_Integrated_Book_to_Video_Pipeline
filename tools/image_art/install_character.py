"""Write a new series character folder from the picked and traced pictures (ADR 0029).

The draft is a character.toml without the two master keys: id, description, features,
[grey_anchors] and [colour_anchors]. The master is traced in colour and the poses in greys, each
by trace_character.py. No likeness record is written: only the owner adds it, and the folder fails
`check-character` until then. An existing folder is refused: a redesign takes a new id.

Usage, from the repository root:
  uv run python tools/image_art/install_character.py <draft.toml>
    --jobs <jobs.json>... --master <job> --colour-traced <folder>
    --grey-traced <folder> --pose p1=<job> [--pose p2=<job> ...]
"""

import argparse
import hashlib
import re
import shutil
import tomllib
from pathlib import Path

from job_records import (
    INPUT_FOLDER,
    LIKENESS_FORM,
    OUTPUT_FOLDER,
    asset_table,
    part_table,
    quoted,
    read_jobs,
    reference_image,
)
from pixels import anchor_table

from puzzlebook.design.character import CharacterSpec

ROOT = Path(__file__).resolve().parents[2]
CHARACTERS = ROOT / "puzzlebook" / "assets" / "characters"
SOURCE = "FLUX.2 klein 4B in local ComfyUI {how}, traced to vector (ADR 0029)"
HEADER = (
    "# The series character's art (ADR 0029). The master needs an [asset.likeness] record\n"
    "# that only the owner adds. Put it directly after the master's [[asset.part]] table.\n"
    f"{LIKENESS_FORM}\n"
)
_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_POSE = re.compile(r"p[1-9][0-9]*")


def licence_entry(art: str, job: dict, reference: str, character: str, mode: str) -> str:
    how = "from its own prompt" if mode == "colour" else "with our master picture as the reference"
    tracer = f"tools/image_art/trace_character.py {mode}, vtracer 0.6.15"
    return asset_table(art, SOURCE.format(how=how)) + part_table(
        art.removesuffix(".svg"), job, reference, tracer, character=character
    )


def check_pose_reference(job: dict, master_image: Path, inputs: Path) -> None:
    """A pose's record says our master picture was its reference, so that must be so."""
    names = job.get("references", [])
    reference = inputs / names[0] if len(names) == 1 else None
    if reference is None or not reference.is_file():
        raise ValueError(f"job {job['name']!r} needs one reference picture in {inputs}")
    if reference.read_bytes() != master_image.read_bytes():
        raise ValueError(f"job {job['name']!r}: {reference.name} is not the picked master picture")


def character_toml(draft: dict, master_sha256: str) -> str:
    lines = [
        f"id = {quoted(draft['id'])}",
        f"description = {quoted(draft['description'])}",
        "features = [",
        *(f"  {quoted(feature)}," for feature in draft["features"]),
        "]",
        'master_reference = "master.png"',
        f'master_sha256 = "{master_sha256}"',
    ]
    for key in ("grey_anchors", "colour_anchors"):
        lines += ["", f"[{key}]"]
        lines += [f'"{seen}" = "{traced}"' for seen, traced in anchor_table(draft, key).items()]
    return "\n".join(lines) + "\n"


def install(
    draft: dict,
    jobs: dict[str, dict],
    master: str,
    poses: dict[str, str],
    colour_traced: Path,
    grey_traced: Path,
    output: Path = OUTPUT_FOLDER,
    characters: Path = CHARACTERS,
    inputs: Path = INPUT_FOLDER,
) -> Path:
    """Everything is read and checked before the first file is written; ValueError when not."""
    for key in ("id", "description", "features"):
        if not draft.get(key):
            raise ValueError(f"the draft needs {key}")
    character = draft["id"]
    if not _ID.fullmatch(character):
        raise ValueError(f"not a character id: {character!r}")
    folder = characters / character
    if folder.exists():
        raise ValueError(f"{folder} exists; a redesign takes a new id")
    picks = [("master.svg", master, colour_traced, "master.png", "colour")]
    for pose, name in sorted(poses.items()):
        if not _POSE.fullmatch(pose):
            raise ValueError(f"a pose is p1, p2, ...: {pose!r}")
        picks.append((f"pose-{pose}.svg", name, grey_traced, f"pose-{pose}.png", "grey"))
    files, entries = [], []
    for art, name, traced_folder, reference, mode in picks:
        if name not in jobs:
            raise ValueError(f"no job {name!r} in the jobs files")
        traced = traced_folder / f"{name}.svg"
        if not traced.is_file():
            raise ValueError(f"Missing {traced}")
        image = reference_image(output, jobs[name])
        if mode == "grey":
            check_pose_reference(jobs[name], files[0][3], inputs)
        files.append((art, traced.read_bytes().replace(b"\r\n", b"\n"), reference, image))
        entries.append(licence_entry(art, jobs[name], reference, character, mode))
    spec = character_toml(draft, hashlib.sha256(files[0][3].read_bytes()).hexdigest())

    # The build's own shape, so a wrong draft writes no folder that would then block a re-run.
    CharacterSpec.model_validate(tomllib.loads(spec))

    (folder / "reference").mkdir(parents=True)
    for art, svg, reference, image in files:
        (folder / art).write_bytes(svg)
        shutil.copyfile(image, folder / "reference" / reference)
    licences = HEADER + "\n".join(entries)
    (folder / "LICENCES.toml").write_text(licences, encoding="utf-8", newline="\n")
    (folder / "character.toml").write_text(spec, encoding="utf-8", newline="\n")
    return folder


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("draft", type=Path)
    parser.add_argument("--jobs", type=Path, nargs="+", required=True)
    parser.add_argument("--master", required=True, help="job name of the picked candidate")
    parser.add_argument("--pose", action="append", required=True, help="p1=<job name>")
    parser.add_argument("--colour-traced", type=Path, required=True)
    parser.add_argument("--grey-traced", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=OUTPUT_FOLDER)
    parser.add_argument("--characters", type=Path, default=CHARACTERS)
    parser.add_argument("--inputs", type=Path, default=INPUT_FOLDER, help="ComfyUI input folder")
    arguments = parser.parse_args()
    folder = install(
        tomllib.loads(arguments.draft.read_text(encoding="utf-8")),
        read_jobs(arguments.jobs),
        arguments.master,
        dict(pick.partition("=")[::2] for pick in arguments.pose),
        arguments.colour_traced,
        arguments.grey_traced,
        arguments.output,
        arguments.characters,
        arguments.inputs,
    )
    print(f"Wrote {folder}. The owner adds the master's likeness record, then run check-character.")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
