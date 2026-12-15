"""Write a generate.py jobs file: one style prompt, several seeds for each entry (ADR 0023, 0028).

The objects file is TOML, one line for each object:  key = "an old-fashioned door key, ..."
A description holds the object and its parts only (colours for a cover, tones for grey art): no
personal data, brand, trademark, living artist or real person.

--style composition draws whole-cover drafts (ADR 0028): the TOML then holds one scene brief per
key, --colours names the palette in words, and --field the plain colour of the empty title zone.
A brief holds subject and style words only, and never describes another book's cover.

For a retry, give --first-variant above the last one used and a new --first-seed: ComfyUI never
overwrites an image, so a reused job name gets another file name.

Usage: uv run --no-project python tools/image_art/make_jobs.py <objects.toml> --style grey
           --first-seed 700 --to <jobs.json>
"""

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

OPENING = (
    "Minimal flat vector illustration, shapes defined only by solid colour blocks, absolutely no "
    "outlines, no line art, no strokes, no borders, no gradients, no shading, no text, "
)
# The tone words of the interior-palette skill.
GREY_TONES = (
    "only black, dark grey, mid grey and white, strong light and dark contrast, large simple "
    "shapes, "
)
ENDING = "a single object: {description}, centred on a plain solid bright green background"
# A whole cover: the upper part stays empty for the type that code sets (template = "full").
COMPOSITION = (
    "Minimal flat vector illustration poster, shapes defined only by solid colour blocks, "
    "absolutely no outlines, no line art, no strokes, no gradients, no shading, no text, "
    "no letters, no numbers. Limited palette: {colours}. The upper 45 percent of the picture is "
    "completely empty plain solid {field}. All artwork sits in the lower 55 percent, large, "
    "simple and centred. {description}"
)
STYLES = {
    "flat": OPENING + ENDING,
    "grey": OPENING + GREY_TONES + ENDING,
    "composition": COMPOSITION,
}
SIZES = {"composition": (512, 768)}  # the others are one square object
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")


def make_jobs(
    objects: dict[str, str],
    style: str,
    seeds: int,
    first_seed: int,
    first_variant: int,
    colours: str = "",
    field: str = "",
) -> list[dict]:
    # Seeds step by ten for each object, or further when one object takes more than that.
    step = max(10, seeds + 1)
    width, height = SIZES.get(style, (512, 512))
    # trace.py cuts the background of "m_" names, and green out of "m_flat" ones; a composition
    # is traced by trace_scene.py, which has no such switch.
    prefix = "c_" if style == "composition" else f"m_{style}_"
    jobs = []
    for number, (name, description) in enumerate(objects.items()):
        for offset in range(seeds):
            jobs.append(
                {
                    "name": f"{prefix}{name}{first_variant + offset}",
                    "prompt": STYLES[style].format(
                        description=description.strip(),
                        colours=colours.strip(),
                        field=field.strip(),
                    ),
                    "seed": first_seed + number * step + offset + 1,
                    "width": width,
                    "height": height,
                }
            )
    return jobs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("objects", type=Path)
    parser.add_argument("--style", choices=tuple(STYLES), required=True)
    parser.add_argument("--seeds", type=int, default=3)
    parser.add_argument("--first-seed", type=int, required=True)
    parser.add_argument("--first-variant", type=int, default=1)
    parser.add_argument("--to", type=Path, required=True)
    parser.add_argument("--colours", default="", help="composition: the palette in words")
    parser.add_argument("--field", default="", help="composition: the title zone's colour")
    arguments = parser.parse_args()
    worded = bool(arguments.colours.strip() and arguments.field.strip())
    if arguments.style == "composition" and not worded:
        parser.error("--style composition needs --colours and --field")
    if arguments.seeds < 1 or arguments.first_variant < 1:
        parser.error("--seeds and --first-variant start at 1")
    objects = tomllib.loads(arguments.objects.read_text(encoding="utf-8"))
    if not objects:
        parser.error("The objects file is empty")
    for name, description in objects.items():
        if not NAME.fullmatch(name):
            parser.error(f"Object name {name!r}: use lower-case letters, digits and -")
        if not isinstance(description, str) or not description.strip():
            parser.error(f"Object {name!r} needs a description in quotes")
    if arguments.to.exists():
        sys.exit(f"{arguments.to} exists; it may be the record of earlier images. Use a new name")
    jobs = make_jobs(
        objects,
        arguments.style,
        arguments.seeds,
        arguments.first_seed,
        arguments.first_variant,
        arguments.colours,
        arguments.field,
    )
    arguments.to.write_text(json.dumps(jobs, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(jobs)} jobs to {arguments.to}")
    for job in jobs:
        print(f"  {job['name']}  seed {job['seed']}")


if __name__ == "__main__":
    main()
