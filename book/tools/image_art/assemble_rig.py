"""Rebuild `character_full.svg` from the rest-pose parts, after a part file was changed by hand.

An outside tool run by hand. The rig gate needs the full figure to hold the paths of the rest parts
exactly, in z order.

Usage, from the repository root: uv run python tools/image_art/assemble_rig.py <rig folder>
"""

import re
import sys
import tomllib
from pathlib import Path


def assemble(folder: Path) -> str:
    rig = tomllib.loads((folder / "rig.toml").read_text(encoding="utf-8"))
    parts = rig["parts"]
    body = ""
    for name in sorted(parts, key=lambda part: (parts[part]["z"], part)):
        if parts[name].get("rest", True):
            text = (folder / f"{name}.svg").read_text(encoding="utf-8")
            body += re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", text, flags=re.S)
    box = " ".join(f"{value:g}" for value in rig["viewbox"])
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{body}</svg>\n'


if __name__ == "__main__":
    target = Path(sys.argv[1])
    full = target / "character_full.svg"
    full.write_text(assemble(target), encoding="utf-8", newline="\n")  # the kit sheet hashes it
    print(f"wrote {target / 'character_full.svg'}")
