"""Case notes, the series line and the 16:9 case picture (ADR 0038)."""

import pytest
from PIL import Image

from puzzlebook.case_notes import load_notes, notes_path, render_notes, write_notes
from puzzlebook.config import load_config
from puzzlebook.design import DesignError
from puzzlebook.design.character import series_line
from puzzlebook.design.edge import EDGE_PATHS
from puzzlebook.video_case import render_picture

SUSPECTS = ["Baker", 'The "Vicar"']
CASE = {"port": "Elm Village", "places": ["Orchard", "Shed", "Chapel"], "suspects": SUSPECTS}


def test_new_notes_are_prefilled_and_leave_the_rest_blank(tmp_path):
    [path] = write_notes(tmp_path, "book", [(1, CASE)])
    assert path == notes_path(tmp_path, "book", 1)
    notes, raw = load_notes(path, SUSPECTS)
    assert raw == path.read_bytes() and notes.use == ""
    assert notes.filled() == {
        "setting": "Elm Village",
        "rooms": ["Orchard", "Shed", "Chapel"],
        "suspects": [{"name": "Baker"}, {"name": 'The "Vicar"'}],
    }
    assert notes.blanks()[:3] == ["mood", "era", "motif"]
    assert write_notes(tmp_path, "book", [(1, CASE)]) == []  # never overwritten


BAD = {
    "unknown key": ('mood = ""', 'moood = ""'),
    "unknown mark": ('use = ""', 'use = "maybe"'),
    "two rooms": ('"Orchard", ', ""),
    "another suspect": ('name = "Baker"', 'name = "Butler"'),
    "two lines": ('mood = ""', 'mood = "a\\nb"'),
    "too long": ('mood = ""', f'mood = "{"x" * 301}"'),
    "not a string": ('mood = ""', "mood = 3"),
    "not TOML": ('mood = ""', "mood ="),
}


@pytest.mark.parametrize("name", BAD)
def test_a_bad_notes_file_is_refused(tmp_path, name):
    old, new = BAD[name]
    text = render_notes(1, CASE)
    assert old in text
    path = tmp_path / "case-1.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ValueError, match="case-1.toml"):
        load_notes(path, SUSPECTS)


def test_a_saved_name_with_a_non_breaking_space_is_accepted(tmp_path):
    case = CASE | {"suspects": ["Mrs.\u00a0Hale"]}
    [path] = write_notes(tmp_path, "book", [(1, case)])
    assert load_notes(path, case["suspects"])[0].suspect[0].name == "Mrs.\u00a0Hale"


def test_a_missing_notes_file_says_what_to_run(tmp_path):
    with pytest.raises(ValueError, match="run case-notes"):
        load_notes(tmp_path / "case-1.toml", SUSPECTS)


def test_the_series_line_comes_from_the_characters_folder(tmp_path):
    assert series_line("auburn-curls") == "A Detective Auburn Curls Mystery"
    assert series_line(None) is None and series_line("nobody", tmp_path) is None
    (tmp_path / "nobody").mkdir()
    (tmp_path / "nobody" / "series.toml").write_text('series_line = " "\n', encoding="utf-8")
    with pytest.raises(DesignError):
        series_line("nobody", tmp_path)


@pytest.mark.skipif(
    not any(path.is_file() for path in EDGE_PATHS), reason="Microsoft Edge is not installed"
)
def test_a_4_by_3_picture_is_kept_whole_with_white_side_bands(tmp_path):
    art = tmp_path / "art.svg"
    art.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
        '<path d="M0 0H400V300H0Z" fill="#000000"/></svg>',
        encoding="utf-8",
    )
    render_picture(art, tmp_path / "case.png", load_config())
    with Image.open(tmp_path / "case.png") as picture:
        pixels = picture.convert("L")
        assert pixels.size == (1920, 1080)
        # 1440 px of art between two 240 px bands, top to bottom.
        assert pixels.getpixel((100, 540)) == 255 and pixels.getpixel((1820, 540)) == 255
        assert pixels.getpixel((260, 5)) == 0 and pixels.getpixel((1660, 1075)) == 0
