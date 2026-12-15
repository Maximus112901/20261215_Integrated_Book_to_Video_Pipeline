"""Format 5: the dog rig, case backgrounds and `video_use` (ADR 0019). The pack fixtures are the
factory's own, byte for byte. `fixtures/dog_rig/` is a copy of the factory's dog and its sheet."""

import hashlib
import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.book import AssetRef
from pack_contract.book_files import parse_book_files
from pack_contract.character import Character, CharacterPart, RigExpression, RigPose
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS
from PIL import Image, ImageChops

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.case_look import with_room
from kdp_longform.domain.errors import PlanError
from kdp_longform.infrastructure.art_library import build_art
from kdp_longform.infrastructure.art_licences import ArtLicenceError, ArtLicences
from kdp_longform.infrastructure.case_files import _dog_states
from kdp_longform.infrastructure.figure_composer import figure_svg
from kdp_longform.infrastructure.pymupdf_rasteriser import PyMuPdfRasteriser, rasterise_svg
from kdp_longform.infrastructure.room_composer import FigurePlacement, compose_room

FIXTURES = Path(__file__).parent / "fixtures"
SMALL = PACKS / "small_v5.video_pack.json"
STORY = PACKS / "story_v5.video_pack.json"
DOG_RIG = FIXTURES / "dog_rig"
PINNED_SHA256 = {
    SMALL: "5f5831fa32997e881ffd1f8c20af8c0b44c857de7a235969f49ff0c8d11eef90",
    STORY: "9de97257b10645dacc32f83907efcbb7873e683bf14da9ea225301373e060454",
}
SIZES = frozenset({10, 12, 13, 15, 17})
DOG_POSES = ("stand", "sniff", "look_up", "head_tilt", "tail_wag", "sit")


def story_data():
    return json.loads(STORY.read_text(encoding="utf-8"))


def parse(data):
    return parse_pack(json.dumps(data), video_grid_sizes=SIZES)


def companion_of(data):
    return next(item for item in data["assets"]["characters"] if item["role"] == "companion")


def real_dog() -> Character:
    data = story_data()
    characters = data["assets"]["characters"]
    characters[characters.index(companion_of(data))] = json.loads(
        (DOG_RIG / "companion.json").read_text(encoding="utf-8")
    )
    return parse(data).companion


# ----- parsing -----------------------------------------------------------------------------------


@pytest.mark.parametrize("path", PINNED_SHA256, ids=lambda path: path.name)
def test_sample_file_is_unchanged_and_parses(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PINNED_SHA256[path]
    assert parse_pack(path.read_text(encoding="utf-8"), video_grid_sizes=SIZES).format_version == 5


def test_the_dog_and_the_background_are_read():
    book = parse(story_data())
    assert book.companion.full_path
    assert book.companion.expressions == ()
    assert book.detective.role == "detective"
    roles = {asset.role: asset for asset in book.assets}
    assert roles["case_background[0]"].video_use is True
    assert roles["case_background_png[0]"].path.endswith("case-001-background.png")
    assert roles["case_art[0]"].video_use is True
    assert not any("unknown key" in warning for warning in book.warnings)


def test_a_book_with_no_cases_has_no_dog_and_no_background():
    book = parse_pack(SMALL.read_text(encoding="utf-8"), video_grid_sizes=SIZES)
    assert book.companion is None
    assert not [asset for asset in book.assets if asset.role.startswith("case_")]


def test_a_case_pack_may_have_no_background():
    data = story_data()
    del data["assets"]["backgrounds"]
    assert not [a for a in parse(data).assets if a.role.startswith("case_background")]


def test_an_unknown_version_is_refused_with_the_versions_that_are_read():
    data = story_data()
    data["format_version"] = 8
    with pytest.raises(PackError, match="unsupported version 8, expected 2, 3, 4, 5, 6 or 7"):
        parse(data)


def test_format_4_has_no_companion_role():
    data = story_data()
    data["format_version"] = 4
    with pytest.raises(PackError, match="role"):
        parse(data)


@pytest.mark.parametrize(
    ("change", "where"),
    [
        (lambda a: a["case_art"][0].pop("video_use"), "case_art"),
        (lambda a: a["case_art"][0].update(video_use="true"), "video_use"),
        (lambda a: a["backgrounds"][0].pop("video_use"), "video_use"),
        (lambda a: a["backgrounds"][0].pop("png"), "png"),
        (lambda a: a["backgrounds"][0]["png"].update(path="../room.png"), "png.path"),
        (lambda a: a["backgrounds"][0]["png"].update(sha256="0"), "png.sha256"),
        (lambda a: a["backgrounds"][0].update(licence=None), "licence"),
        (lambda a: a["backgrounds"][0].update(mystery=2), "not in this pack"),
        (lambda a: a["backgrounds"].append(dict(a["backgrounds"][0])), "backgrounds"),
        (lambda a: a["characters"].append(dict(a["characters"][-1], id="x")), "more than one"),
    ],
)
def test_a_bad_asset_is_rejected(change, where):
    data = story_data()
    assets = data["assets"]
    assets["characters"].sort(key=lambda item: item["role"] == "companion")
    change(assets)
    with pytest.raises(PackError, match=where):
        parse(data)


def test_a_companion_without_a_full_file_is_rejected():
    data = story_data()
    del companion_of(data)["full"]
    with pytest.raises(PackError, match="full"):
        parse(data)


def case_data(number):
    """The fixture's case moved to another mystery number."""
    data = story_data()
    offset = (number - 1) * len(data["puzzles"])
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
    data["case"].update(number=number, book_only_remaining=0)
    for key in ("case_art", "backgrounds"):
        for entry in data["assets"][key]:
            entry["mystery"] = number
            entry["path"] = f"designs/x/{key}-{number}.svg"
            entry["png"]["path"] = f"out/x/{key}-{number}.png"
    return data


def load(*packs):
    files = {f"video_pack/case-{i:03}.json": json.dumps(data) for i, data in enumerate(packs, 1)}
    return parse_book_files(files, video_grid_sizes=SIZES)


def test_case_packs_share_one_dog_and_keep_their_own_rooms():
    book = load(case_data(1), case_data(2))
    assert [item.role for item in book.characters].count("companion") == 1
    rooms = [a for a in book.assets if a.role.startswith("case_background[")]
    assert [room.mystery for room in rooms] == [1, 2]


def test_a_different_dog_is_rejected():
    second = case_data(2)
    companion_of(second)["viewbox"] = [0, 0, 101, 150]
    with pytest.raises(PackError, match="the dog differs"):
        load(case_data(1), second)


# ----- the licence gate for a format 5 picture ---------------------------------------------------


def picture(folder: Path, record: str, video_use: bool | None = True) -> AssetRef:
    source = folder / "video" / "room.svg"
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("<svg/>", encoding="utf-8")
    (source.parent / "LICENCES.toml").write_text(
        f'[[asset]]\nfile = "room.svg"\n{record}\n', encoding="utf-8"
    )
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    return AssetRef("case_art[0]", "video/room.svg", digest, "video/LICENCES.toml", 1, video_use)


def test_the_pack_flag_clears_a_picture_whose_record_says_nothing_of_video(tmp_path):
    asset = picture(tmp_path, "commercial_use = true")
    assert ArtLicences(tmp_path).check_pack_video(asset).name == "room.svg"


@pytest.mark.parametrize(
    ("record", "flag"),
    [
        ("commercial_use = true", False),
        ("commercial_use = true", None),
        ("commercial_use = true\nvideo_use = false", True),
        ("commercial_use = false\nvideo_use = true", True),
        ('commercial_use = true\nlikeness = { result = "alike" }', True),
    ],
)
def test_a_picture_is_refused(tmp_path, record, flag):
    with pytest.raises(ArtLicenceError):
        ArtLicences(tmp_path).check_pack_video(picture(tmp_path, record, flag))


# ----- the dog against the factory's sheet -------------------------------------------------------

# The factory's sheet (`sheet_html`): one cell per pose, in pack order, each 427 x 600. The figure
# fills the cell's width and is centred in its height.
CELL_WIDTH, CELL_HEIGHT = 427, 600
FIGURE_HEIGHT = round(CELL_WIDTH * 1024 / 1280)
# Six cells need 2562 pixels and the sheet has 2560, so only 425 of the last cell are in the file.
COMPARED_WIDTH = 2560 - 5 * CELL_WIDTH


def test_the_dog_files_are_cleared_and_match_their_hashes():
    cleared = ArtLicences(DOG_RIG).check_character(real_dog())
    assert len(cleared) == 12


def test_every_dog_pose_matches_the_sheet():
    dog = real_dog()
    assert [pose.name for pose in dog.poses] == list(DOG_POSES)
    rig = CharacterRig(dog, str(DOG_RIG))
    [sheet_path] = DOG_RIG.glob("book/out/*/video_pack/case-001-ghost-dog.png")
    with Image.open(sheet_path) as source:
        sheet = source.convert("RGB")
    lefts = [i * CELL_WIDTH for i in range(len(DOG_POSES))]
    cells = [sheet.crop((left, 0, left + COMPARED_WIDTH, CELL_HEIGHT)) for left in lefts]
    for i, pose in enumerate(DOG_POSES):
        drawn = rasterise_svg(figure_svg(rig, pose), (CELL_WIDTH, FIGURE_HEIGHT))
        cell = Image.new("RGBA", (CELL_WIDTH, CELL_HEIGHT), "white")
        cell.alpha_composite(drawn, (0, (CELL_HEIGHT - FIGURE_HEIGHT) // 2))
        compared = cell.convert("RGB").crop((0, 0, COMPARED_WIDTH, CELL_HEIGHT))
        shares = [_share_different(compared, other) for other in cells]
        # Chrome drew the sheet and MuPDF draws here, so a few edge pixels may differ.
        assert shares[i] < 0.001, f"{pose}: {shares}"
        assert min(shares) == shares[i], f"{pose} looks most like another pose: {shares}"


def _share_different(first: Image.Image, second: Image.Image) -> float:
    """The share of pixels that differ clearly in any channel."""
    red, green, blue = ImageChops.difference(first, second).split()
    worst = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return sum(worst.histogram()[48:]) / (first.width * first.height)


# ----- one frame ---------------------------------------------------------------------------------

ROOM_COLOUR, COAT_COLOUR = (20, 90, 60), (200, 30, 30)


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_room_book(folder: Path, room_size=(1920, 1080)):
    """A format 5 book with one room, a one-part detective and the factory's dog."""
    shutil.copytree(DOG_RIG, folder)
    video = folder / "video"
    video.mkdir()
    (video / "room.svg").write_text("<svg/>", encoding="utf-8")
    Image.new("RGB", room_size, ROOM_COLOUR).save(video / "room.png")
    (video / "LICENCES.toml").write_text(
        '[[asset]]\nfile = "room.svg"\ncommercial_use = true\nvideo_use = true\n',
        encoding="utf-8",
    )
    hero = folder / "hero"
    hero.mkdir()
    (hero / "torso.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 150">'
        '<path d="M 20 10 L 80 10 L 80 150 L 20 150 Z" fill="#C81E1E"/></svg>',
        encoding="utf-8",
    )
    shutil.copyfile(hero / "torso.svg", hero / "full.svg")
    record = "commercial_use = true\nvideo_use = true\n"
    (hero / "LICENCES.toml").write_text(
        f'[[asset]]\nfile = "torso.svg"\n{record}\n'
        f'[[asset]]\nfile = "full.svg"\n{record}likeness = {{ result = "unlike" }}\n',
        encoding="utf-8",
    )
    detective = Character(
        "hero",
        "Hero",
        "owner",
        (0, 0, 100, 150),
        "hero/full.svg",
        sha256_of(hero / "full.svg"),
        "hero/LICENCES.toml",
        (
            CharacterPart(
                "torso",
                None,
                "hero/torso.svg",
                sha256_of(hero / "torso.svg"),
                "hero/LICENCES.toml",
                (50, 100),
                1,
                True,
                None,
            ),
        ),
        poses=(RigPose("stand", (), (), ()),),
        expressions=(RigExpression("neutral", ()),),
    )
    assets = tuple(
        AssetRef(role, f"video/{name}", sha256_of(video / name), "video/LICENCES.toml", 1, True)
        for role, name in (
            ("case_background[0]", "room.svg"),
            ("case_background_png[0]", "room.png"),
        )
    )
    return replace(parse(story_data()), assets=assets, characters=(detective, real_dog()))


def build(tmp_path, settings, book):
    return build_art(book, tmp_path / "book", settings, PyMuPdfRasteriser(tmp_path / "cache"))


def test_the_room_the_detective_and_the_dog_share_one_frame(tmp_path, settings):
    book = write_room_book(tmp_path / "book")
    art = build(tmp_path, settings, book).art
    assert art.background(2) is None
    frame = compose_room(
        art.background(1),
        [
            FigurePlacement(art.rig, "stand", "neutral", 900, 600, 1000),
            FigurePlacement(art.companion, "sit", None, 500, 1300, 1000),
        ],
    )
    assert frame.size == (1920, 1080)
    changed = ImageChops.difference(frame, Image.new("RGB", frame.size, ROOM_COLOUR))
    # The detective is a block 360 wide and 840 tall on the floor line, centred at 600.
    assert frame.getpixel((600, 700)) == COAT_COLOUR
    assert changed.crop((0, 0, 960, 1080)).getbbox() == (420, 160, 780, 1000)
    left, top, right, bottom = changed.crop((960, 0, 1920, 1080)).getbbox()
    assert 960 + left < 1300 < 960 + right
    assert 600 < top < bottom <= 1000
    assert bottom >= 998


def test_a_figure_that_leaves_the_room_is_refused(tmp_path, settings):
    art = build(tmp_path, settings, write_room_book(tmp_path / "book")).art
    placement = FigurePlacement(art.companion, "stand", None, 500, 1900, 1000)
    with pytest.raises(PlanError, match="does not fit"):
        compose_room(art.background(1), [placement])


def test_a_room_of_the_wrong_size_stops_the_render(tmp_path, settings):
    book = write_room_book(tmp_path / "book", room_size=(1280, 720))
    with pytest.raises(ArtLicenceError, match="1920x1080"):
        build(tmp_path, settings, book)


def test_a_changed_room_picture_stops_the_render(tmp_path, settings):
    book = write_room_book(tmp_path / "book")
    Image.new("RGB", (1920, 1080), "black").save(tmp_path / "book" / "video" / "room.png")
    with pytest.raises(ArtLicenceError, match="does not match"):
        build(tmp_path, settings, book)


def test_a_room_the_pack_does_not_mark_for_video_is_left_out(tmp_path, settings):
    book = write_room_book(tmp_path / "book")
    book = replace(book, assets=tuple(replace(a, video_use=False) for a in book.assets))
    built = build(tmp_path, settings, book)
    assert built.art.background(1) is None
    assert any("video_use false" in note for note in built.notes)


# ----- the room and the dog on a themed case -----------------------------------------------------


@pytest.mark.parametrize(
    ("room", "behind_puzzles", "expected"),
    [
        ("", True, ("a", "b", "c")),
        ("room", True, ("room", "room", "room")),
        ("room", False, ("room", "b", "c")),
    ],
)
def test_the_room_takes_the_backdrops_it_is_set_to_take(room, behind_puzzles, expected):
    assert with_room(("a", "b", "c"), room, behind_puzzles) == expected


def test_the_dog_of_a_themed_case_stands_on_a_square_and_only_wags(tmp_path):
    rig = CharacterRig(real_dog(), str(DOG_RIG))
    states = _dog_states(tmp_path, rig, "sit", 2)
    bottoms, sizes, pictures = set(), set(), set()
    for path in states.values():
        with Image.open(path) as picture:
            assert picture.width == picture.height
            sizes.add(picture.size)
            bottoms.add(picture.getchannel("A").getbbox()[3])
            pictures.add(picture.tobytes())
    assert len(sizes) == 1 and bottoms == {sizes.pop()[1]}  # the paws never leave the floor
    assert len(pictures) > 1
    assert _dog_states(tmp_path, rig, "stand", 2) != states


def test_an_unknown_dog_pose_stops_the_render(tmp_path):
    with pytest.raises(PlanError, match="no pose"):
        _dog_states(tmp_path, CharacterRig(real_dog(), str(DOG_RIG)), "walk", 2)
