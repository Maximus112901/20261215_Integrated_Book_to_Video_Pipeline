"""Draft the LICENCES.toml of a candidate rig (ADR 0036, ADR 0040).

An outside tool run by hand. A part that cuts.toml takes from the trace, or shapes as a limb on
joints read off it, is `model-traced` and carries the picture's record. A part drawn only by hand is
`claude-drawn`. The owner's likeness record on the full figure is left as a commented form: an agent
never writes it.

Usage, from the repository root, with the record of the traced picture from either source:
  uv run python tools/image_art/draft_rig_licences.py <rig folder> --jobs <jobs.json> --job <name>
  uv run python tools/image_art/draft_rig_licences.py <rig folder> --from <LICENCES.toml>

A dog rig (ADR 0042) takes `--from designs/<slug>/companion/LICENCES.toml`.
"""

import argparse
import tomllib
from datetime import date
from pathlib import Path

from job_records import full_figure_part, part_table, quoted, read_jobs

from puzzlebook.design.companion import MASTER_ART
from puzzlebook.design.rig import DOG, FULL_ART

TRACER = "colour anchors (colour), vtracer 0.6.15, split with split_rig.py (shapely)"
VIDEO_BASIS = (
    "Apache-2.0 as tagged and stated on the FLUX.2-klein-4B model card (REFERENCES [118]). "
    "The card also names Self-Hosted Commercial License Terms and a Usage Policy that it does "
    "not reconcile with the tag. The owner chose on 2026-12-07 to rest new rig art on the "
    "Apache-2.0 tag."
)
DOG_TRACER = "the companion master's trace, split with split_rig.py (shapely)"
# The owner's choice was about this one dog. Another dog's rig needs its own statement.
DOG_BASES = {
    "ghost-dog": (
        "Apache-2.0 as tagged and stated on the FLUX.2-klein-4B model card (REFERENCES [139]). "
        "The card says nothing on who owns outputs or on video use, and names other terms that "
        "it does not reconcile with the tag. The owner chose on 2026-12-08 to rest the dog rig "
        "on the Apache-2.0 tag."
    ),
}
OWNER_FORM = """# Only the owner adds this record, after their own search for look-alike characters:
# [asset.likeness]
# checked_on = YYYY-MM-DD
# checked_by = "owner"
# compared_with = "<what was searched and compared>"
# result = "unlike"
"""


def picture_record(arguments, dog: bool) -> dict:
    if arguments.jobs:
        return read_jobs([arguments.jobs])[arguments.job]
    return full_figure_part(arguments.source, MASTER_ART if dog else FULL_ART)


def kept_sources(folder: Path, licences: Path | None) -> dict[str, str]:
    """The `source` of each file that is the same as the one `licences` describes, so the note of
    an earlier hand edit stays with the file."""
    if licences is None:
        return {}
    data = tomllib.loads(licences.read_text(encoding="utf-8"))
    return {
        asset["file"]: asset["source"]
        for asset in data["asset"]
        if (folder / asset["file"]).is_file()
        and (folder / asset["file"]).read_bytes().split()
        == (licences.parent / asset["file"]).read_bytes().split()
    }


def refuse_signed(licences: Path) -> None:
    """An agent never writes or edits an owner's record, and a new draft would erase it."""
    if not licences.is_file():
        return
    data = tomllib.loads(licences.read_text(encoding="utf-8"))
    signed = [asset["file"] for asset in data.get("asset", []) if "likeness" in asset]
    if signed:
        raise ValueError(f"{licences} holds a likeness record ({', '.join(signed)}): not drafted")


def entry(
    file: str,
    rig_id: str,
    record: dict,
    traced: bool,
    kept: str | None,
    dog: bool,
    basis: str,
) -> str:
    source = kept or (
        "FLUX.2 klein 4B in local ComfyUI, traced to vector by colour anchors and cut into rig "
        f"parts on {date.today().isoformat()}; infill and joints drawn by Claude"
        if traced
        else "Claude drew this part by hand in the anchor colours (ADR 0040)"
    )
    text = (
        f"\n[[asset]]\nfile = {quoted(file)}\nsource = {quoted(source)}\n"
        f"licence = {quoted('model-traced' if traced else 'claude-drawn')}\n"
        "commercial_use = true\nvideo_use = true\n"
        f"video_use_basis = {quoted(basis)}\n"
    )
    if file != FULL_ART:
        text += f"likeness_of = {quoted(FULL_ART)}\n"
    if traced:
        subject = {"companion" if dog else "character": rig_id}
        tracer = DOG_TRACER if dog else TRACER
        text += "\n" + part_table(record["name"], record, "rig-pose.png", tracer, **subject)
    return text + ("\n" + OWNER_FORM if file == FULL_ART else "")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--jobs", type=Path)
    parser.add_argument("--job")
    parser.add_argument("--from", dest="source", type=Path)
    parser.add_argument("--video-basis", help="the owner's stated basis, for a new dog rig")
    arguments = parser.parse_args()
    refuse_signed(arguments.folder / "LICENCES.toml")
    rig = tomllib.loads((arguments.folder / "rig.toml").read_text(encoding="utf-8"))
    cuts = tomllib.loads(
        (arguments.folder / "reference" / "cuts.toml").read_text(encoding="utf-8")
    )["parts"]
    dog = rig.get("kind") == DOG
    basis = arguments.video_basis or (DOG_BASES.get(rig["id"]) if dog else VIDEO_BASIS)
    if not basis:
        raise ValueError(f"{rig['id']}: give the owner's video basis with --video-basis")
    record = picture_record(arguments, dog)
    text = "# A rig's licence records (ADR 0036, ADR 0040). Art for video packs and new scenes.\n"
    text += entry(FULL_ART, rig["id"], record, True, None, dog, basis)
    kept = kept_sources(arguments.folder, arguments.source)
    for name in sorted(rig["parts"]):
        plan = cuts.get(name, {})
        file, traced = f"{name}.svg", bool(plan.get("cut") or plan.get("limb"))
        text += entry(file, rig["id"], record, traced, kept.get(file), dog, basis)
    (arguments.folder / "LICENCES.toml").write_text(text, encoding="utf-8", newline="\n")
    print(f"drafted {arguments.folder / 'LICENCES.toml'}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, StopIteration) as error:
        raise SystemExit(f"Error: {error!r}") from error
