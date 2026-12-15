"""Which pages differ between two PDFs, in pixels and in text, with an optional sheet of them.

uv run --with pymupdf --with pillow python .claude/skills/interior-art/scripts/diff_pages.py
    <before.pdf> <after.pdf> [--to <scratch>/changed.png]
"""

import argparse

import pymupdf
from scratch import readable, writable


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--to", help="sheet of the changed pages as they are after")
    arguments = parser.parse_args()
    before = pymupdf.open(readable(arguments.before))
    after = pymupdf.open(readable(arguments.after))
    print(f"Page counts: {before.page_count} -> {after.page_count}")
    shared = range(min(before.page_count, after.page_count))
    changed = [
        i
        for i in shared
        if before[i].get_pixmap(dpi=60).samples != after[i].get_pixmap(dpi=60).samples
    ]
    text = [i + 1 for i in shared if before[i].get_text() != after[i].get_text()]
    print(f"Pixels differ on {len(changed)} pages: {[i + 1 for i in changed]}")
    print(f"Text differs on {len(text)} pages: {text}")
    if arguments.to and changed:
        from page_sheets import contact_sheet, render

        target = writable(arguments.to)
        target.parent.mkdir(parents=True, exist_ok=True)
        contact_sheet([(render(after[i], 80), f"p{i + 1}") for i in changed], 3, target)


if __name__ == "__main__":
    main()
