"""Change chosen fills of a traced SVG and write the result to a new file.

All the changes happen at once, so two greys can be swapped. Targets must be one of the six
interior greys; --cover allows any colour, for cover art.

  uv run python .claude/skills/interior-art/scripts/remap_fills.py <in.svg> <out.svg>
      --map "#000000=#595959" "#949494=#C7C7C7"
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from scratch import readable, writable

from puzzlebook.design.interior_art import GREYS

FILL = re.compile(r'(\bfill=")(#[0-9A-Fa-f]{6})(")')
COLOUR = re.compile(r"#[0-9A-F]{6}")


def remap(svg: str, changes: dict[str, str]) -> tuple[str, Counter]:
    """The SVG with the mapped fills, and how many paths changed for each source colour."""
    counts: Counter = Counter()

    def replace(match: re.Match) -> str:
        colour = match.group(2).upper()
        if colour not in changes:
            return match.group(0)
        counts[colour] += 1
        return match.group(1) + changes[colour] + match.group(3)

    return FILL.sub(replace, svg), counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--map", nargs="+", required=True, help='"#from=#to"')
    parser.add_argument("--cover", action="store_true", help="allow colours outside the greys")
    arguments = parser.parse_args()
    changes = {}
    for item in arguments.map:
        before, _, after = item.upper().partition("=")
        if not (COLOUR.fullmatch(before) and COLOUR.fullmatch(after)):
            parser.error(f"{item!r}: give #RRGGBB=#RRGGBB")
        if not arguments.cover and after not in GREYS:
            parser.error(f"{after} is not an interior grey: {', '.join(GREYS)}")
        if before in changes:
            parser.error(f"{before} is mapped twice")
        changes[before] = after
    source, target = readable(arguments.source), writable(arguments.target)
    if target.exists():
        sys.exit(f"{target} exists; give a new file name")
    text, counts = remap(source.read_text(encoding="utf-8"), changes)
    missing = sorted(set(changes) - set(counts))
    if missing:
        sys.exit(f"Nothing written: no path has the fill {', '.join(missing)}")
    target.write_text(text, encoding="utf-8", newline="\n")
    summary = ", ".join(
        f"{before} to {changes[before]} ({counts[before]} paths)" for before in sorted(counts)
    )
    print(f"Wrote {target}")
    print(f"Add to the licence entry's source line: fills edited by hand: {summary}")


if __name__ == "__main__":
    main()
