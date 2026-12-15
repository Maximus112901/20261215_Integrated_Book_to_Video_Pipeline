"""What a cover design folder holds: template, style, layout and each art licence. Reads only.

It reports the files as written and then runs the build's own gate on them.

  uv run python .claude/skills/cover-designer/scripts/design_report.py designs/<folder>
"""

import argparse
import sys
import tomllib
from pathlib import Path

from puzzlebook.design.design_folder import (
    DESIGN_FILE,
    LICENCES_FILE,
    DesignError,
    has_cover_design,
    load_design,
    read_licences,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    if not has_cover_design(folder) or not (folder / DESIGN_FILE).is_file():
        print(f"No cover design in {folder}")
        return 1
    settings = tomllib.loads((folder / DESIGN_FILE).read_text(encoding="utf-8"))
    print(f"Design folder: {folder}")
    print(f"template: {settings.get('template', '(none)')}")
    print(f"style: {settings.get('style', 'outlined (no style key)')}")
    layout = settings.get("layout")
    if layout is None:
        layout = "stack (no layout key)" if settings.get("template") == "pop" else "none"
    print(f"layout: {layout}")
    art = settings.get("art")
    print(f"art: {art or 'none'}")
    if (folder / LICENCES_FILE).is_file():
        assets, _ = read_licences(folder)
        for entry in assets:
            used = "" if entry.file == art else " (not used by the design)"
            parts = ", ".join(part.name for part in entry.part)
            print(f"licence of {entry.file}: {entry.licence}{used}")
            if parts:
                print(f"  traced objects: {parts}")
    load_design(folder)
    print("Build gate: passes")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (DesignError, ValueError) as error:
        print(f"Build gate: fails: {error}")
        sys.exit(1)
