"""Draw every allowed head and body of the suspect kit, and record the sheet (ADR 0040, 0041).

An outside tool run by hand. It writes kit-sheet.png and the `[sheet]` of the kit's LICENCES.toml,
with the hash of each figure it shows and the groups. The owner's likeness record is left as a
commented form: an agent never writes it. A signed sheet is not replaced unless the figures or the
groups changed.

Usage, from the repository root:
  uv run --with pymupdf --with pillow python tools/image_art/kit_sheet.py <kit folder>
"""

import argparse
import hashlib
import tomllib
from pathlib import Path

from pose_sheet import candidate_rig, grid, render

from puzzlebook.design.kit import allowed_pairs, read_kit, sorted_groups, suspect
from puzzlebook.design.pose import compose
from puzzlebook.design.rig import FULL_ART

SHEET = "kit-sheet.png"
OWNER_FORM = """
# Only the owner adds this record, after their own search for look-alike characters:
# [sheet.likeness]
# checked_on = YYYY-MM-DD
# checked_by = "owner"
# compared_with = "<what was searched and compared>"
# result = "unlike"
"""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    arguments = parser.parse_args()
    folder = arguments.folder
    kit = read_kit(folder, candidate_rig)  # the owner signs after seeing the sheet
    figures = {
        name: hashlib.sha256(rig.files[FULL_ART]).hexdigest() for name, rig in kit.figures.items()
    }
    groups = sorted_groups(kit.spec.groups)
    licences = folder / "LICENCES.toml"
    if licences.is_file():
        old = tomllib.loads(licences.read_text(encoding="utf-8")).get("sheet", {})
        same = old.get("figures") == figures and sorted_groups(old.get("groups", {})) == groups
        if "likeness" in old and same:
            raise ValueError("the owner has signed this sheet and nothing on it has changed")
    cells = []
    for body, head in allowed_pairs(kit.spec):
        chosen = suspect(kit, body, head)
        image = render(compose(chosen.pieces), chosen.view_box, 300, "#FFFFFF")
        cells.append((f"body {body} + head {head}", image))
    columns = max(len(members) for members in groups.values())
    grid(cells, columns).save(folder / SHEET)
    digest = hashlib.sha256((folder / SHEET).read_bytes()).hexdigest()
    text = "# The kit's sheet: every allowed head and body (ADR 0040, ADR 0041).\n"
    text += f'\n[sheet]\nfile = "{SHEET}"\nsha256 = "{digest}"\n\n[sheet.figures]\n'
    text += "".join(f'{name} = "{value}"\n' for name, value in figures.items())
    text += "\n[sheet.groups]\n"
    text += "".join(
        f"{name} = [" + ", ".join(f'"{one}"' for one in members) + "]\n"
        for name, members in groups.items()
    )
    licences.write_text(text + OWNER_FORM, encoding="utf-8", newline="\n")
    print(f"wrote {folder / SHEET} and {licences}")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(f"Error: {error}") from error
