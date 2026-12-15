"""Which tag object is drawn on which interior page, where and how wide.

Rebuilds the interior into a scratch folder with the art of an opted-in scratch root, logging every
placement into tag_pages.json. It records nothing in the database.

  uv run python .claude/skills/interior-art/scripts/tag_pages.py --db <preview>/preview.db
      --book <slug> --root <preview>/root-art --to <preview> [--pack-art <folder>]
"""

import argparse
import json
from collections import defaultdict
from pathlib import Path

from scratch import REPO, writable
from sqlmodel import Session, select

import puzzlebook.puzzles  # noqa: F401
from puzzlebook.config import load_config
from puzzlebook.content import book_spec, load_screens
from puzzlebook.core.build import build_interior
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book
from puzzlebook.core.scene import TAG_PROPS, arrange
from puzzlebook.export import interior_art_for
from puzzlebook.puzzles.base import REGISTRY


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", required=True, help="a scratch copy of the book database")
    parser.add_argument("--book", required=True)
    parser.add_argument("--root", required=True, help="a scratch root where the book opted in")
    parser.add_argument("--to", required=True, help="a scratch folder")
    parser.add_argument(
        "--pack-art", type=Path, help="the same candidate art folder as given to `preview`"
    )
    arguments = parser.parse_args()

    database = writable(arguments.db)
    if not database.is_file():
        parser.error(f"No database at {database}")
    root = writable(arguments.root)
    target = writable(arguments.to)
    target.mkdir(parents=True, exist_ok=True)

    placements = []
    draw_prop = arrange.draw_prop

    def logged(canvas, prop, centre_x, centre_y, width, tilt):
        placements.append((canvas.getPageNumber(), prop, centre_x, centre_y, width))
        return draw_prop(canvas, prop, centre_x, centre_y, width, tilt)

    arrange.draw_prop = logged
    config = load_config()
    with Session(open_db(database)) as session:
        book = session.exec(select(Book).where(Book.slug == arguments.book)).one()
        data = book_spec(
            session,
            book,
            REGISTRY["wordsearch"].content_spec,
            config.content,
            load_screens(REPO, config.content),
        )
        art = interior_art_for(root, book, data, arguments.pack_art)
        if art is None:
            parser.error(f"{root} has no designs/{book.slug}/interior/LICENCES.toml")
        build_interior(data, config, target / "interior.pdf", art.props)

    traced = {prop.draw: tag for tag, prop in art.props.items()}
    coded_tags = {prop.draw for prop in TAG_PROPS.values()}
    uses, coded = defaultdict(list), defaultdict(set)
    for page, prop, centre_x, centre_y, width in placements:
        if prop.draw in traced:
            uses[traced[prop.draw]].append(
                {
                    "page": page,
                    "width_in": round(width / 72, 2),
                    "height_in": round(width / prop.aspect / 72, 2),
                    "x": centre_x,
                    "y": centre_y,
                }
            )
        else:
            mark = " [tag prop without art]" if prop.draw in coded_tags else ""
            coded[prop.name + mark].add(page)
    (target / "tag_pages.json").write_text(json.dumps(uses, indent=2), encoding="utf-8")

    for tag, hits in sorted(uses.items()):
        where = ", ".join(f"{hit['page']}({hit['width_in']})" for hit in hits)
        print(f"{tag}: {len(hits)} placements; page(width in): {where}")
    print("Tags in the book with no art:", ", ".join(art.missing) or "none")
    print("Art never placed:", ", ".join(sorted(set(art.props) - set(uses))) or "none")
    pages = sorted({hit["page"] for hits in uses.values() for hit in hits})
    print(f"Pages with art: {len(pages)}: {pages}")
    for name, where in sorted(coded.items()):
        print(f"Code-drawn {name}: {len(where)} pages")


if __name__ == "__main__":
    main()
