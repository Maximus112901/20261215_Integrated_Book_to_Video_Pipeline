"""`assets.characters` in the video pack: the rig data ART-D reads. The block is untrusted."""

import copy
import json
from pathlib import Path

import pytest

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.errors import PackError

PACK = Path(__file__).parent / "fixtures" / "pack" / "video_pack.json"
BLOCK = Path(__file__).parent / "fixtures" / "video_pack" / "characters_block.json"
SIZES = frozenset({12, 13, 15, 17})


def pack_with(characters) -> dict:
    data = json.loads(PACK.read_text(encoding="utf-8"))
    if characters is not None:
        data["assets"]["characters"] = characters
        data["assets"] = dict(sorted(data["assets"].items()))  # the factory sorts keys
    return data


def block() -> list:
    return copy.deepcopy(json.loads(BLOCK.read_text(encoding="utf-8")))


def parse(data):
    return parse_pack(json.dumps(data), video_grid_sizes=SIZES)


def part_named(character: dict, name: str) -> dict:
    return next(item for item in character["parts"] if item["part"] == name)


def test_valid_block_is_parsed():
    [character] = parse(pack_with(block())).characters
    assert (character.character_id, character.name, character.name_source) == (
        "tester",
        "Tester",
        "owner",
    )
    assert character.viewbox == (0, 0, 1024, 1536)
    assert character.full_path == "assets/rigs/tester/character_full.svg"
    assert [part.name for part in character.parts] == [
        "torso",
        "head",
        "eyes_closed",
        "eyes_open",
        "mouth_closed",
        "mouth_open",
    ]
    head = character.parts[1]
    assert (head.parent, head.pivot, head.z, head.rest, head.swap) == (
        "torso",
        (512, 395),
        40,
        True,
        None,
    )
    assert character.parts[2].swap == "eyes"
    assert not character.parts[2].rest


def test_valid_block_adds_no_warning_and_no_asset_entry():
    plain = parse(pack_with(None))
    book = parse(pack_with(block()))
    assert book.warnings == plain.warnings
    assert book.assets == plain.assets


def test_pack_without_characters_has_an_empty_tuple():
    assert parse(pack_with(None)).characters == ()


def test_empty_characters_list_is_allowed():
    assert parse(pack_with([])).characters == ()


def test_unsorted_parts_only_warn():
    characters = block()
    characters[0]["parts"].reverse()
    book = parse(pack_with(characters))
    assert any(
        warning.startswith("$.assets.characters[0].parts: not sorted by z")
        for warning in book.warnings
    )
    assert len(book.characters[0].parts) == 6


def break_character(change):
    def apply(character):
        change(character)

    return apply


def delete(key):
    return lambda character: character.pop(key)


def set_key(key, value):
    return lambda character: character.__setitem__(key, value)


def set_part(name, key, value):
    return lambda character: part_named(character, name).__setitem__(key, value)


def delete_part_key(name, key):
    return lambda character: part_named(character, name).pop(key)


def drop_part(name):
    return lambda character: character["parts"].remove(part_named(character, name))


REJECTED = {
    "missing id": (delete("id"), "$.assets.characters[0].id"),
    "empty id": (set_key("id", ""), "$.assets.characters[0].id"),
    "empty name": (set_key("name", ""), "$.assets.characters[0].name"),
    "id wrong type": (set_key("id", 7), "$.assets.characters[0].id"),
    "missing name_source": (delete("name_source"), "$.assets.characters[0].name_source"),
    "viewbox with 3 numbers": (set_key("viewbox", [0, 0, 1]), "$.assets.characters[0].viewbox"),
    "viewbox with a string": (
        set_key("viewbox", [0, 0, "1024", 1536]),
        "$.assets.characters[0].viewbox[2]",
    ),
    "viewbox width zero": (
        set_key("viewbox", [0, 0, 0, 1536]),
        "$.assets.characters[0].viewbox",
    ),
    "viewbox height negative": (
        set_key("viewbox", [0, 0, 1024, -1]),
        "$.assets.characters[0].viewbox",
    ),
    "viewbox is not an array": (set_key("viewbox", "0 0 1 1"), "$.assets.characters[0].viewbox"),
    "missing full": (delete("full"), "$.assets.characters[0].full"),
    "full with null licence": (
        lambda character: character["full"].__setitem__("licence", None),
        "$.assets.characters[0].full.licence",
    ),
    "full with a bad hash": (
        lambda character: character["full"].__setitem__("sha256", "abc"),
        "$.assets.characters[0].full.sha256",
    ),
    "full with an absolute path": (
        lambda character: character["full"].__setitem__("path", "/etc/x.svg"),
        "$.assets.characters[0].full.path",
    ),
    "empty parts": (set_key("parts", []), "$.assets.characters[0].parts"),
    "parts is not an array": (set_key("parts", {}), "$.assets.characters[0].parts"),
    "missing part key": (delete_part_key("head", "pivot"), "$.assets.characters[0].parts[1].pivot"),
    "empty part name": (set_part("head", "part", ""), "$.assets.characters[0].parts[1].part"),
    "part path with ..": (
        set_part("head", "path", "../head.svg"),
        "$.assets.characters[0].parts[1].path",
    ),
    "part with a bad hash": (
        set_part("head", "sha256", "G" * 64),
        "$.assets.characters[0].parts[1].sha256",
    ),
    "part with null licence": (
        set_part("head", "licence", None),
        "$.assets.characters[0].parts[1].licence",
    ),
    "part with missing licence": (
        delete_part_key("head", "licence"),
        "$.assets.characters[0].parts[1].licence",
    ),
    "pivot with 1 number": (
        set_part("head", "pivot", [1]),
        "$.assets.characters[0].parts[1].pivot",
    ),
    "pivot with 3 numbers": (
        set_part("head", "pivot", [1, 2, 3]),
        "$.assets.characters[0].parts[1].pivot",
    ),
    "pivot with a bool": (
        set_part("head", "pivot", [True, 2]),
        "$.assets.characters[0].parts[1].pivot[0]",
    ),
    "z is a float": (set_part("head", "z", 40.5), "$.assets.characters[0].parts[1].z"),
    "z is a bool": (set_part("head", "z", True), "$.assets.characters[0].parts[1].z"),
    "rest is a string": (set_part("head", "rest", "yes"), "$.assets.characters[0].parts[1].rest"),
    "empty swap": (set_part("eyes_open", "swap", ""), "$.assets.characters[0].parts[3].swap"),
    "missing swap key": (delete_part_key("head", "swap"), "$.assets.characters[0].parts[1].swap"),
    "missing parent key": (
        delete_part_key("head", "parent"),
        "$.assets.characters[0].parts[1].parent",
    ),
    "duplicate part name": (
        set_part("mouth_open", "part", "mouth_closed"),
        "$.assets.characters[0].parts",
    ),
    "no root": (set_part("torso", "parent", "head"), "$.assets.characters[0].parts"),
    "two roots": (set_part("head", "parent", None), "$.assets.characters[0].parts"),
    "parent names no part": (
        set_part("head", "parent", "neck"),
        "$.assets.characters[0].parts[1].parent",
    ),
    "parent cycle": (
        lambda character: (
            set_part("mouth_open", "parent", "mouth_closed")(character),
            set_part("mouth_closed", "parent", "mouth_open")(character),
        ),
        "$.assets.characters[0].parts[",
    ),
    "part is its own parent": (
        set_part("head", "parent", "head"),
        "$.assets.characters[0].parts[1].parent",
    ),
    "swap group with two rest parts": (
        set_part("eyes_closed", "rest", True),
        "$.assets.characters[0].parts",
    ),
    "swap group with no rest part": (
        set_part("eyes_open", "rest", False),
        "$.assets.characters[0].parts",
    ),
    "part with swap null and rest false": (
        set_part("head", "rest", False),
        "$.assets.characters[0].parts[1]",
    ),
}


@pytest.mark.parametrize("case", REJECTED, ids=list(REJECTED))
def test_a_fault_is_rejected_with_its_json_path(case):
    change, expected_path = REJECTED[case]
    characters = block()
    change(characters[0])
    with pytest.raises(PackError) as error_info:
        parse(pack_with(characters))
    assert error_info.value.path.startswith(expected_path), str(error_info.value)


def test_unknown_keys_warn_like_the_rest_of_the_pack():
    # ADR 0002: the factory may add fields before this tool reads them.
    characters = block()
    characters[0]["mood"] = "calm"
    part_named(characters[0], "head")["tint"] = "red"
    book = parse(pack_with(characters))
    assert "$.assets.characters[0]: unknown key 'mood' was ignored" in book.warnings
    assert "$.assets.characters[0].parts[1]: unknown key 'tint' was ignored" in book.warnings


def test_infinite_pivot_is_rejected():
    text = json.dumps(pack_with(block())).replace('"pivot": [512, 395]', '"pivot": [1e999, 2]')
    with pytest.raises(PackError, match=r"pivot\[0\]: number is out of range"):
        parse_pack(text, video_grid_sizes=SIZES)


def test_duplicate_character_id_is_rejected():
    characters = block() + block()
    with pytest.raises(PackError, match="duplicate character id 'tester'") as error_info:
        parse(pack_with(characters))
    assert error_info.value.path == "$.assets.characters"


def test_characters_must_be_an_array():
    with pytest.raises(PackError) as error_info:
        parse(pack_with({"id": "tester"}))
    assert error_info.value.path == "$.assets.characters"


def test_characters_null_is_rejected():
    with pytest.raises(PackError) as error_info:
        parse(pack_with(None) | {"assets": {**pack_with(None)["assets"], "characters": None}})
    assert error_info.value.path == "$.assets.characters"
