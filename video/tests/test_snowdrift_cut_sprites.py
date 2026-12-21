"""The Snowdrift spike's sprite cutter: the licence gate and the green key."""

import json
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts/spikes/toon2d/snowdrift"))
from cut_sprites import cut  # noqa: E402

GREEN, RED = (0, 255, 0), (200, 40, 40)
SHEETS = """
[[sheet]]
file = "sheet.png"
columns = 2
rows = 1
[[sheet.cell]]
name = "scarf"
height = 100
grip = [0.5, 0.1]
[[sheet.cell]]
name = ""
"""
ENTRY = """
[[file]]
path = "sheet.png"
licence = "test"
source = "test"
commercial_use = true
video_use = {video_use}
accessed = "2026-01-01"
"""


def make_sheets(folder: Path, record: str, box=(10, 20, 40, 60)) -> Path:
    picture = Image.new("RGB", (200, 100), GREEN)
    ImageDraw.Draw(picture).rectangle(box, fill=RED)
    picture.save(folder / "sheet.png")
    (folder / "sheets.toml").write_text(SHEETS, encoding="utf-8")
    (folder / "LICENCES.toml").write_text(record, encoding="utf-8")
    return folder


def test_licensed_sheet_is_cut_without_its_green(tmp_path):
    sheets = make_sheets(tmp_path, ENTRY.format(video_use="true"))

    assert cut(tmp_path / "out", sheets) == []

    sprite = Image.open(tmp_path / "out" / "scarf.png")
    assert sprite.size == (35, 45)  # the object and a 2 px margin
    assert sprite.getpixel((0, 0))[3] == 0
    assert sprite.getpixel((17, 22)) == (*RED, 255)
    index = json.loads((tmp_path / "out" / "sprites.json").read_text(encoding="utf-8"))
    assert index == {"scarf": {"height": 100, "grip": [0.5, 0.1]}}


@pytest.mark.parametrize("record", ["", ENTRY.format(video_use="false")])
def test_sheet_with_no_clearance_is_refused(tmp_path, record):
    sheets = make_sheets(tmp_path, record)

    refused = cut(tmp_path / "out", sheets)

    assert len(refused) == 1
    assert not (tmp_path / "out" / "scarf.png").exists()
    assert json.loads((tmp_path / "out" / "sprites.json").read_text(encoding="utf-8")) == {}


def test_object_cut_off_by_its_cell_is_an_error(tmp_path):
    sheets = make_sheets(tmp_path, ENTRY.format(video_use="true"), box=(80, 20, 120, 60))

    with pytest.raises(ValueError, match="crosses the edge"):
        cut(tmp_path / "out", sheets)
