"""Format 6 case packs for the tests, cut from the writer's own fixture."""

import json
from pathlib import Path

PACKS = Path(__file__).parent / "fixtures" / "video_pack"
SIZES = frozenset({12, 13, 15, 17})


def case_pack(number: int, *, mystery_count: int = 4, marked: int = 3) -> dict:
    """The fixture's case, moved to mystery `number` of a book with `mystery_count` cases, of which
    `marked` are marked for video or made."""
    data = json.loads((PACKS / "story_v6.video_pack.json").read_text(encoding="utf-8"))
    offset = (number - 1) * 4
    for puzzle in data["puzzles"]:
        old = puzzle["position"]
        puzzle["position"] = old + offset
        puzzle["mystery"] = number
        for grid in puzzle["grids"]:
            grid["grid_id"] = grid["grid_id"].replace(f"p{old}-", f"p{old + offset}-", 1)
    for chapter in data["case"]["chapters"]:
        if chapter["kind"] == "puzzle":
            chapter["puzzle"] += offset
    data["story"]["cases"][0]["position"] = number
    data["case"]["number"] = number
    data["case"]["book_only_remaining"] = mystery_count - marked
    data["book"]["mystery_count"] = mystery_count
    data["book"]["puzzle_count"] = mystery_count * 4
    for key in ("case_art", "backgrounds"):
        for entry in data["assets"].get(key, []):
            entry["mystery"] = number
    return data


def text_of(data: dict) -> str:
    return json.dumps(data, sort_keys=True)


def folder(fresh: tuple[int, ...], older: tuple[int, ...] = (), held: tuple[int, ...] = ()) -> dict:
    """The files of a case folder: new packs, older packs of held cases, and the index. The older
    packs come from another export, as a pack of a finished video does."""
    files = {f"video_pack/case-{number:03}.json": text_of(case_pack(number)) for number in fresh}
    for number in older:
        data = case_pack(number)
        data["format_version"] = 5
        data["export"]["interior_sha256"] = "0" * 64
        data["assets"]["cover_pdf"]["sha256"] = "0" * 64
        data["book"]["amazon_url"] = "https://www.amazon.com/dp/B000000001"
        data["book"]["title"] = "An Older Title"
        files[f"video_pack/case-{number:03}.json"] = text_of(data)
    numbers = sorted({*older, *held})
    files["video_pack/index.json"] = text_of({"format_version": 6, "held_cases": numbers})
    return files
