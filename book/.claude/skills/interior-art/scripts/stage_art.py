"""Stage picked model art with its reference images and licence records (ADR 0023, 0024, 0028).

Seed and prompt come from the jobs file, and the workflow file that generate.py saved beside each
image must show the same two, so a record cannot name a seed the image was not drawn with.

--kind tag:    <tag>=<job>  writes <tag>.svg, reference/<tag>.png and the LICENCES.toml entry.
--kind case:   <n>=<job>    the same for case-<n>.svg.
--kind scene:  <n>=<job>    scene-<n>.svg for the series character named by --character (ADR 0029),
               and for the book's companion named by --companion (ADR 0032).
               The entry gets the likeness form as comments: the build refuses the scene until
               its record is signed, by sign_scene.py (ADR 0030) or by the owner.
--kind cover:  <name>=<job> copies reference/<name>.png only and prints the [[asset.part]] tables
               for the art.svg you compose; --to is the design folder.
               --scope composition records a whole-cover draft (ADR 0028) and needs --tracer: the
               script that traced it, or with --method redraw, who drew over it.

  uv run python .claude/skills/interior-art/scripts/stage_art.py --kind tag
      --jobs <jobs.json> --traced <folder> --to previews/<slug>/candidates/<pack id> key=m_grey_key3
"""

import argparse
import re
import shutil
import sys
import tomllib
from pathlib import Path

from scratch import REPO, writable

sys.path.insert(0, str(REPO / "tools" / "image_art"))

from job_records import (  # noqa: E402
    LIKENESS_FORM,
    OUTPUT_FOLDER,
    SCENE_LIKENESS_FORM,
    asset_table,
    part_table,
    read_jobs,
    reference_image,
)

from puzzlebook.core.scene.svg_art import parse_art
from puzzlebook.design.character import scene_reference_name
from puzzlebook.design.companion import companion_reference_name
from puzzlebook.design.design_folder import (
    COMPOSITION,
    LICENCES_FILE,
    MODEL_TRACED,
    REFERENCE_FOLDER,
    SCENE,
    check_parts,
    check_svg,
    find_asset,
    read_licences,
)
from puzzlebook.design.flat_style import check_flat_art
from puzzlebook.design.interior_art import GREYS, check_scene_shape

SOURCE = "FLUX.2 klein 4B in local ComfyUI, traced to vector (ADR 0023, ADR 0024)"
GREY_TRACER = "tools/image_art/trace.py --grey, vtracer 0.6.15"
COVER_TRACER = "tools/image_art/trace.py, vtracer 0.6.15"
SCENE_TRACER = "tools/image_art/trace_case_scene.py, vtracer 0.6.15, scikit-image 0.26.0"
ASSET_START = re.compile(r"(?m)^(?=[ \t]*\[\[[ \t]*asset[ \t]*\]\])")
PART_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _-]*")


def merged_licences(text: str, entries: dict[str, str]) -> str:
    """The licence file with each entry replacing the one for the same art file, else added."""
    pieces = ASSET_START.split(text)
    kept = [pieces[0]] if pieces[0].strip() else []
    pending = dict(entries)
    for block in pieces[1:]:
        file_name = tomllib.loads(block)["asset"][0].get("file")
        kept.append(pending.pop(file_name, block))
    kept += pending.values()
    return "\n".join(piece.strip("\n") + "\n" for piece in kept)


def check_scene_job(number: str, job: dict, character: str, companion: str | None = None) -> None:
    """The record will say this is mystery `number`'s scene, drawn from our character picture and,
    with a companion, from the companion picture of the book the job names."""
    named = re.fullmatch(r"scene_(.+)_c([0-9]+)_r[0-9]+_s[0-9]+", job["name"])
    if not named or named.group(2) != number:
        sys.exit(f"Job {job['name']!r} is not a scene-jobs job for mystery {number}")
    wanted = [scene_reference_name(character)]
    if companion:
        wanted.append(companion_reference_name(named.group(1), companion))
    if job.get("references") != wanted:
        sys.exit(f"Job {job['name']!r} was not drawn from {' and '.join(wanted)}")


def stage_interior(arguments, picks: list[tuple[str, dict]], folder: Path) -> None:
    sources = []
    # Everything is read and checked before the first file is written.
    for name, job in picks:
        if arguments.kind in ("case", "scene"):
            if not re.fullmatch(r"[1-9][0-9]*", name):
                sys.exit(f"A {arguments.kind} pick is <mystery number>=<job>, not {name!r}")
            stem = f"{arguments.kind}-{name}"
            if arguments.kind == "scene":
                check_scene_job(name, job, arguments.character, arguments.companion)
        else:
            stem = name
        traced = arguments.traced / f"{job['name']}.svg"
        if not traced.is_file():
            sys.exit(f"Missing {traced}")
        svg = check_svg(traced.read_text(encoding="utf-8"))
        check_flat_art(svg, list(GREYS))
        art = parse_art(svg)
        if arguments.kind == "scene":
            check_scene_shape(art)
        sources.append((name, stem, job, svg, reference_image(arguments.output, job)))

    licence_path = folder / LICENCES_FILE
    existing = licence_path.read_text(encoding="utf-8") if licence_path.is_file() else ""
    scene = arguments.kind == "scene"
    details = (
        {"scope": SCENE, "character": arguments.character, "companion": arguments.companion}
        if scene
        else {}
    )
    tracer = SCENE_TRACER if scene else GREY_TRACER
    form = "\n" + SCENE_LIKENESS_FORM if scene else ""
    entries = {
        f"{stem}.svg": (
            asset_table(f"{stem}.svg", SOURCE)
            + part_table(
                name if arguments.kind == "tag" else stem, job, f"{stem}.png", tracer, **details
            )
            + form
        )
        for name, stem, job, _, _ in sources
    }
    licences = merged_licences(existing, entries)

    (folder / REFERENCE_FOLDER).mkdir(parents=True, exist_ok=True)
    for _, stem, _, svg, image in sources:
        # LF only: .gitattributes pins it, and the art hash covers these bytes.
        (folder / f"{stem}.svg").write_text(svg, encoding="utf-8", newline="\n")
        shutil.copyfile(image, folder / REFERENCE_FOLDER / f"{stem}.png")
    licence_path.write_text(licences, encoding="utf-8", newline="\n")

    # Read back through the build's own loader and gate.
    assets, _ = read_licences(folder)
    for _, stem, _, _, _ in sources:
        entry = find_asset(folder, assets, f"{stem}.svg")
        # A staged scene has no likeness record yet; the build's gate asks for it.
        check_parts(folder, entry, require_likeness=not scene)
        verb = "replaced" if f'"{stem}.svg"' in existing else "added"
        print(f"Licence ({verb}): {entry.licence_line()}")
    print(f"Staged in {folder}. Hand edits to the art go in that entry's source line.")
    if scene:
        print("The build refuses a scene until its likeness record is signed (sign_scene.py).")


def stage_cover(arguments, picks: list[tuple[str, dict]], folder: Path) -> None:
    copies, tables = [], []
    for name, job in picks:
        if not PART_NAME.fullmatch(name):
            sys.exit(f"A part name takes letters, digits, spaces, - and _: {name!r}")
        reference = f"{name.replace(' ', '-')}.png"
        image = reference_image(arguments.output, job)
        target = folder / REFERENCE_FOLDER / reference
        if target.exists() and target.read_bytes() != image.read_bytes():
            sys.exit(
                f"{target} holds another image; an earlier record may name it. Rename the part"
            )
        copies.append((image, target))
        tracer = arguments.tracer or COVER_TRACER
        tables.append(part_table(name, job, reference, tracer, arguments.scope, arguments.method))
    (folder / REFERENCE_FOLDER).mkdir(parents=True, exist_ok=True)
    for image, target in copies:
        shutil.copyfile(image, target)
        print(f"# Copied {target}")
    print(f'# Add under the art.svg [[asset]] entry, whose licence is "{MODEL_TRACED}":\n')
    print("\n".join(tables))
    if arguments.scope == COMPOSITION:
        print(LIKENESS_FORM)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("picks", nargs="+", help="<tag, mystery number or part name>=<job name>")
    parser.add_argument("--kind", choices=("tag", "case", "scene", "cover"), required=True)
    parser.add_argument("--character", help="the series character a scene shows")
    parser.add_argument("--companion", help="the book companion a scene also shows")
    parser.add_argument("--jobs", type=Path, required=True, nargs="+")
    parser.add_argument("--traced", type=Path, help="folder with trace.py's SVGs (tag, case)")
    parser.add_argument("--output", type=Path, default=OUTPUT_FOLDER, help="ComfyUI output folder")
    parser.add_argument("--to", type=Path, required=True)
    parser.add_argument("--scope", choices=("object", COMPOSITION), default="object")
    parser.add_argument("--method", choices=("trace", "redraw"), default="trace")
    parser.add_argument("--tracer", help="the tracing script, or who redrew (cover)")
    arguments = parser.parse_args()
    changed = (arguments.scope, arguments.method, arguments.tracer) != ("object", "trace", None)
    if changed and arguments.kind != "cover":
        parser.error("--scope, --method and --tracer are for --kind cover")
    # The default tracer is the object tracer, which neither of these was made with.
    if (arguments.scope == COMPOSITION or arguments.method == "redraw") and not arguments.tracer:
        parser.error("--scope composition and --method redraw need --tracer")

    if (arguments.kind == "scene") != bool(arguments.character):
        parser.error("--kind scene and --character go together")
    if arguments.companion and arguments.kind != "scene":
        parser.error("--companion is for --kind scene")
    jobs = read_jobs(arguments.jobs)
    picks = []
    for pick in arguments.picks:
        name, _, job_name = pick.partition("=")
        if not name or job_name not in jobs:
            parser.error(f"{pick!r}: give <name>=<job>, with a job from the jobs file")
        picks.append((name, jobs[job_name]))
    if len({name for name, _ in picks}) != len(picks):
        parser.error("A name is picked twice")

    if arguments.kind == "cover":
        # A cover's references go straight into designs/<slug>/, as cover-designer says.
        folder = arguments.to.resolve()
        if not folder.is_relative_to(REPO.parent / "assets" / "books"):
            folder = writable(arguments.to)
        stage_cover(arguments, picks, folder)
        return
    if arguments.traced is None:
        parser.error("--traced is needed for tag, case and scene art")
    stage_interior(arguments, picks, writable(arguments.to))


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:  # DesignError, FlatStyleError, SvgArtError, bad TOML or JSON
        sys.exit(f"Error: {error}")
