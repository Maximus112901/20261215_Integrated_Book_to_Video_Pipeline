"""How much of each object's drawn area is black (the interior-palette guide is about a tenth).

uv run --with pymupdf python .claude/skills/interior-art/scripts/black_share.py <svg or pattern> ...
"""

import argparse
import glob
from pathlib import Path

import pymupdf
from scratch import readable


def black_share(path: Path) -> float:
    pixels = pymupdf.open(path)[0].get_pixmap(dpi=300, alpha=True)
    data, step = pixels.samples, pixels.n
    opaque = [data[i] for i in range(0, len(data), step) if data[i + step - 1] > 250]
    return sum(value < 20 for value in opaque) / len(opaque) if opaque else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("sources", nargs="+", help="SVG files or patterns")
    arguments = parser.parse_args()
    files = sorted({name for source in arguments.sources for name in glob.glob(source)})
    if not files:
        parser.error("No SVG matched")
    for name in files:
        share = black_share(readable(name))
        print(f"{Path(name).stem:12s} black {share:4.0%} of the object's area")


if __name__ == "__main__":
    main()
