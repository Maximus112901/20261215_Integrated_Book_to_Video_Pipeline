"""The pack of one case, cut from the whole book's pack, and its 16:9 picture (ADR 0038).

`case_document` is pure. It keeps nothing of another case: a case marked `book_only` must not reach
the video project. Of the finale it keeps only the detective's name and the prologue, because the
rest tells the other cases and the final phrase.
"""

import base64
import tempfile
from pathlib import Path

from puzzlebook.config import Config
from puzzlebook.core.scene.svg_art import fill_seams
from puzzlebook.design.design_folder import check_svg
from puzzlebook.design.edge import EdgeError, find_edge, screenshot

FINALE_KEYS = ("detective", "prologue")
PICTURE_WIDTH, PICTURE_HEIGHT = 1920, 1080


def chapters(value: dict, puzzles: list[dict]) -> list[dict]:
    """The case in reading order, from stored story text only: opening, puzzles, reveal."""
    beats = value.get("beats") or [None] * len(puzzles)
    entries = [{"kind": "opening", "text": value["opening"]}] if value.get("opening") else []
    for puzzle, beat in zip(puzzles, beats, strict=True):
        entry = {
            "kind": "puzzle",
            "puzzle": puzzle["position"],
            "title": puzzle["subtheme"],
            "clue": puzzle["clue"],
        }
        entries.append(entry | ({"text": beat} if beat else {}))
    if value.get("reveal"):
        entries.append({"kind": "reveal", "text": value["reveal"]})
    return entries


def case_document(book: dict, number: int, notes: dict, book_only_remaining: int) -> dict:
    """The pack of case `number`, from the whole book's pack. Puzzles keep their book positions."""
    puzzles = [puzzle for puzzle in book["puzzles"] if puzzle.get("mystery") == number]
    grid_prefixes = {f"p{puzzle['position']}" for puzzle in puzzles}
    story = book["story"]
    case = next(case for case in story["cases"] if case["position"] == number)
    finale = story["finale"]
    kept = {key: finale["value"][key] for key in FINALE_KEYS if key in finale["value"]}
    assets = dict(book["assets"])
    assets["case_art"] = [entry for entry in assets["case_art"] if entry["mystery"] == number]
    return {
        **book,
        "puzzles": puzzles,
        "skipped": [
            entry for entry in book["skipped"] if entry["grid_id"].split("-")[0] in grid_prefixes
        ],
        "story": {"pack": story["pack"], "cases": [case], "finale": {**finale, "value": kept}},
        "assets": assets,
        "case": {
            "number": number,
            "book_only_remaining": book_only_remaining,
            "notes": notes,
            "clues": [puzzle["clue"] for puzzle in puzzles],
            # The case block holds the printed answer. The richer parts stay in the story block.
            "solution": {
                key: case["value"]["solution"][key] for key in ("culprit", "place", "item")
            },
            "chapters": chapters(case["value"], puzzles),
        },
    }


def screenshot_html(html: str, png: Path, width: int, height: int, config: Config) -> None:
    """One page of `html` as a picture, drawn with Edge (ADR 0015)."""
    with tempfile.TemporaryDirectory(prefix="puzzlebook-video-") as folder:
        page = Path(folder) / "page.html"
        page.write_text(html, encoding="utf-8")
        try:
            screenshot(find_edge(config), page, png.resolve(), width, height)
        except EdgeError as error:
            raise ValueError(str(error)) from error


def render_picture(art: Path, png: Path, config: Config) -> None:
    """The whole of one case picture on a white 1920x1080 page. A 4:3 scene gets side bands:
    cropping it would cut a quarter of its height (owner, 2026-12-07)."""
    svg = fill_seams(check_svg(art.read_text(encoding="utf-8")))
    data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    html = (
        '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff}'
        f"img{{display:block;width:{PICTURE_WIDTH}px;height:{PICTURE_HEIGHT}px;"
        "object-fit:contain}</style>"
        f'<img src="data:image/svg+xml;base64,{data}">'
    )
    screenshot_html(html, png, PICTURE_WIDTH, PICTURE_HEIGHT, config)
