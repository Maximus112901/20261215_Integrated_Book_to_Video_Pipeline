"""Desk-scene art for story books: props avoid content, seeds decide, plain books are untouched."""

from io import BytesIO
from random import Random

import pytest
from reportlab.pdfgen.canvas import Canvas

import puzzlebook.core.scene.palette as palette
from puzzlebook.config import load_config
from puzzlebook.core.build import build_interior
from puzzlebook.core.layout import page_geometry
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.core.scene import (
    GENERIC_PROPS,
    TAG_PROPS,
    THEME_PROPS,
    Prop,
    decor_box,
    overlaps,
    place_props,
    port_motif,
    props_for,
    theme_family,
)
from puzzlebook.core.seeds import decor_seed
from puzzlebook.puzzles.base import Rect
from puzzlebook.story import load_pack
from puzzlebook.story.pack import NO_PROP
from tests.demo_words import word_lists

CONFIG = load_config()
BLEED = CONFIG.kdp.bleed_in * 72


def _place(seed: int, page_number: int, reserved: list[Rect], roomy: bool):
    geometry = page_geometry(CONFIG, page_number, 40)
    box = decor_box(geometry, page_number, BLEED)
    canvas = Canvas(BytesIO(), invariant=1)
    landed = place_props(canvas, box, props_for("cruise"), reserved, Random(seed), 4, roomy)
    return box, landed


@pytest.mark.parametrize("page_number", [7, 8])  # a recto and a verso
@pytest.mark.parametrize("roomy", [True, False])
def test_props_never_overlap_content_and_stay_inside_the_box(page_number, roomy):
    content = page_geometry(CONFIG, page_number, 40).content
    # Text fills the top two thirds; a crowded page reserves the whole content area.
    text = Rect(content.x, content.y + content.height / 3, content.width, content.height * 2 / 3)
    reserved = [text] if roomy else [content]
    for seed in range(40):
        box, landed = _place(seed, page_number, reserved, roomy)
        for bounds in landed:
            assert not overlaps(bounds, reserved[0])
            assert box.x <= bounds.x and bounds.x + bounds.width <= box.x + box.width + 1e-6
            assert box.y <= bounds.y and bounds.y + bounds.height <= box.y + box.height + 1e-6


def test_the_same_seed_gives_the_same_scene_and_another_seed_another():
    content = page_geometry(CONFIG, 7, 40).content
    reserved = [Rect(content.x, content.y + 300, content.width, content.height - 300)]
    assert _place(5, 7, reserved, True)[1] == _place(5, 7, reserved, True)[1]
    assert _place(5, 7, reserved, True)[1] != _place(6, 7, reserved, True)[1]
    assert decor_seed(1, 7, "props") != decor_seed(1, 7, "table")
    assert decor_seed(1, 7, "props") != decor_seed(1, 8, "props")


def test_theme_family_picks_the_prop_set():
    assert theme_family("cruise.v2") == "cruise" and theme_family(None) is None
    assert props_for("cruise") == GENERIC_PROPS + THEME_PROPS["cruise"] * 2
    assert props_for("no-such-theme") == GENERIC_PROPS  # an unknown family still gets a scene


def test_every_grey_is_paper_ink_or_dark_enough_to_print():
    greys = {name: value for name, value in vars(palette).items() if name.isupper()}
    for name, value in greys.items():
        assert 0 <= value <= 1, name
        assert value in (palette.PAPER, palette.MAX_TINT) or value <= palette.MAX_TINT, name


def test_every_tag_of_the_narrative_pack_has_a_prop_except_plain():
    narrative = load_pack("cruise.v3").pack.narrative
    for tag in [*narrative.place_tags, *narrative.item_tags]:
        assert (tag in TAG_PROPS) == (tag != NO_PROP), tag


def _featured_scene(seed: int, featured: list[Prop], pool: tuple[Prop, ...]):
    content = page_geometry(CONFIG, 7, 40).content
    reserved = [Rect(content.x, content.y + 300, content.width, content.height - 300)]
    box = decor_box(page_geometry(CONFIG, 7, 40), 7, BLEED)
    landed = place_props(
        Canvas(BytesIO(), invariant=1), box, pool, reserved, Random(seed), 4, True, (), featured
    )
    return reserved[0], box, landed


def test_featured_props_land_clear_of_text_and_the_fill_does_not_repeat_them():
    drawn: list[str] = []

    def spy(name: str):
        return Prop(name, lambda canvas, width, height: drawn.append(name), 1.0, (20, 40))

    featured = [spy("rope coil"), spy("key")]
    pool = (spy("rope coil"), spy("key"), spy("anchor"), spy("wheel"), spy("ring"), spy("tag"))
    for seed in range(20):
        drawn.clear()
        text, box, landed = _featured_scene(seed, featured, pool)
        assert drawn.count("rope coil") == 1 and drawn.count("key") == 1
        assert all(not overlaps(bounds, text) for bounds in landed)
        assert all(
            box.x <= bounds.x and bounds.x + bounds.width <= box.x + box.width + 1e-6
            for bounds in landed
        )
    assert _featured_scene(3, featured, pool)[2] == _featured_scene(3, featured, pool)[2]


def test_a_featured_prop_with_no_room_is_dropped_not_drawn_over_text():
    content = page_geometry(CONFIG, 7, 40).content
    box = decor_box(page_geometry(CONFIG, 7, 40), 7, BLEED)
    everything = [Rect(box.x, box.y, box.width, box.height)]
    landed = place_props(
        Canvas(BytesIO(), invariant=1), box, GENERIC_PROPS, everything, Random(1), 4, True, (),
        [TAG_PROPS["rope"]],
    )  # fmt: skip
    assert landed == [] and content


def test_the_port_motif_is_one_standalone_prop_per_mystery_from_the_seed():
    motifs = {number: port_motif("cruise", 7, number) for number in range(6)}
    assert all(motif.role == "spot" and motif in THEME_PROPS["cruise"] for motif in motifs.values())
    assert motifs == {number: port_motif("cruise", 7, number) for number in range(6)}
    assert len({motif.name for motif in motifs.values()}) > 1  # not one prop for every port
    assert port_motif("no-such-theme", 7, 0) is None and port_motif(None, 7, 0) is None


def test_a_plain_book_ignores_the_scene_theme(tmp_path):
    words = word_lists(3)
    puzzles = [PuzzleContent(subtheme=f"Set {i}", words=entry) for i, entry in enumerate(words)]
    fields = {"title": "T", "author": "A", "seed": 3, "page_count": 24, "puzzles": puzzles}
    fields["params"] = {"size": 15, "difficulty": "medium"}
    plain = build_interior(BookSpec(**fields), CONFIG, tmp_path / "plain.pdf")
    themed = build_interior(BookSpec(**fields, scene_theme="cruise"), CONFIG, tmp_path / "t.pdf")
    assert plain.read_bytes() == themed.read_bytes()
