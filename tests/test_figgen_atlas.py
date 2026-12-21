"""figgen atlas (ADR 0013, Phase 4): the manifest against the real pixels, strict loading, and the
assets_index page. Needs Pillow and PyMuPDF, which the workspace environment has."""

import copy
import io
from pathlib import Path

import assets_index
import pytest

pytest.importorskip("pymupdf")
pytest.importorskip("PIL")

from figgen.atlas import AtlasError, build_atlas, load_manifest, manifest_text  # noqa: E402
from figgen.rigfile import export_rig  # noqa: E402
from figgen.spec import load_spec  # noqa: E402
from figgen.vocab import poses_for_view  # noqa: E402
from PIL import Image  # noqa: E402

SPEC_DIR = Path(__file__).resolve().parents[1] / "scripts" / "figgen" / "specs"
SPEC = load_spec(sorted(SPEC_DIR.glob("*.toml"))[0])


@pytest.fixture(scope="module")
def side():
    atlas = build_atlas(SPEC, poses_for_view("side"), "side", held=("lantern@right",))
    return atlas, Image.open(io.BytesIO(atlas.png)).convert("RGBA")


def _frame_image(image, manifest, name):
    left, upper, width, height = manifest["frames"][name]["rect"]
    return image.crop((left, upper, left + width, upper + height))


def test_the_manifest_matches_the_image_and_lists_every_pose(side):
    atlas, image = side
    manifest = atlas.manifest
    assert list(image.size) == manifest["size"]
    assert set(manifest["frames"]) == set(poses_for_view("side"))
    assert image.getpixel((0, 0))[3] == 0  # a transparent background
    for name in manifest["frames"]:
        assert _frame_image(image, manifest, name).getchannel("A").getbbox() is not None, name


def test_walk_is_one_animation_in_numeric_order(side):
    animations = side[0].manifest["animations"]
    assert animations["walk"]["frames"] == [f"walk_{index}" for index in range(1, 9)]
    assert animations["walk"]["loop"] is True and animations["walk"]["fps"] > 0
    assert set(animations) == {"walk"}  # sit and sit_write are not a cycle


def test_the_feet_of_a_standing_frame_touch_the_ground_point(side):
    atlas, image = side
    frame = atlas.manifest["frames"]["stand"]
    bottom = _frame_image(image, atlas.manifest, "stand").getchannel("A").getbbox()[3]
    assert abs(bottom - frame["ground"][1]) <= 3
    assert frame["ground"] == atlas.manifest["ground"]  # one ground point for every frame


def test_every_hand_head_and_prop_anchor_lands_on_drawn_pixels(side):
    atlas, image = side
    for name, frame in atlas.manifest["frames"].items():
        picture = _frame_image(image, atlas.manifest, name)
        for label, (x, y) in frame["anchors"].items():
            assert picture.getpixel((round(x), round(y)))[3] > 0, f"{name}: {label} at {x}, {y}"
    assert "prop_lantern_right" in atlas.manifest["frames"]["hold"]["anchors"]


def test_a_raised_hand_anchor_is_above_the_head_anchor():
    atlas = build_atlas(SPEC, poses_for_view("front"), "front")
    anchors = atlas.manifest["frames"]["wave"]["anchors"]
    assert anchors["hand_right"][1] < anchors["head"][1]


def test_facing_left_mirrors_the_anchors():
    poses = {"right": {"turns": {}}, "left": {"turns": {}, "facing": "left"}}
    frames = build_atlas(SPEC, poses, "side").manifest["frames"]
    width = 1024 * 0.25
    assert frames["right"]["anchors"]["head"][0] + frames["left"]["anchors"]["head"][0] == (
        pytest.approx(width, abs=0.3)
    )


def test_expressions_multiply_the_frames_and_name_them():
    poses = {name: poses_for_view("side")[name] for name in ("stand", "walk_1", "walk_2")}
    manifest = build_atlas(SPEC, poses, "side", expressions=("neutral", "happy")).manifest
    assert set(manifest["frames"]) == {
        "stand",
        "stand@happy",
        "walk_1",
        "walk_1@happy",
        "walk_2",
        "walk_2@happy",
    }
    assert set(manifest["animations"]) == {"walk", "walk@happy"}
    assert manifest["frames"]["walk_1@happy"]["expression"] == "happy"


def test_an_unknown_expression_is_refused():
    with pytest.raises(KeyError, match="unknown expressions"):
        build_atlas(SPEC, {"stand": {"turns": {}}}, "front", expressions=("furious",))


def test_the_same_inputs_give_the_same_manifest_and_pixels():
    poses = {"stand": poses_for_view("front")["stand"]}
    first, second = build_atlas(SPEC, poses), build_atlas(SPEC, poses)
    assert manifest_text(first.manifest) == manifest_text(second.manifest)
    assert (
        Image.open(io.BytesIO(first.png)).tobytes() == Image.open(io.BytesIO(second.png)).tobytes()
    )


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda m: m.update(extra=1), "manifest keys differ"),
        (lambda m: m.update(version=2), "not a figgen-atlas version 1"),
        (lambda m: m["frames"]["stand"].update(extra=1), "keys differ"),
        (lambda m: m["frames"]["stand"].update(rect=m["frames"]["sit"]["rect"]), "overlap"),
        (lambda m: m["frames"]["stand"].update(rect=[9000, 0, *m["frame"]]), "outside the image"),
        (lambda m: m["frames"]["stand"].update(rect=[2, 2, 100, 100]), "atlas frame size"),
        (lambda m: m["animations"]["walk"]["frames"].append("ghost"), "missing frames"),
        (lambda m: m["animations"]["walk"].update(fps=0), "positive fps"),
        (lambda m: m["frames"]["stand"]["anchors"].update(head=[1]), "two numbers"),
        (lambda m: m["frames"].clear(), "at least one frame"),
    ],
)
def test_the_loader_refuses_a_bad_manifest(side, change, message):
    bad = copy.deepcopy(side[0].manifest)
    change(bad)
    with pytest.raises(AtlasError, match=message):
        load_manifest(bad)


def test_the_loader_reads_a_written_manifest(side, tmp_path):
    path = tmp_path / "atlas.json"
    path.write_text(manifest_text(side[0].manifest), encoding="utf-8")
    assert load_manifest(path) == side[0].manifest


def test_an_exported_rig_carries_the_atlas_and_licenses_the_picture_only(tmp_path):
    import tomllib

    poses = {name: poses_for_view("side")[name] for name in ("stand", "sit")}
    atlas = build_atlas(SPEC, poses, "side", rig_id=f"{SPEC.id}-side")
    folder = export_rig(SPEC, tmp_path, "side", atlas=atlas)
    assert load_manifest(folder / "atlas.json")["id"] == folder.name
    licences = tomllib.loads((folder / "LICENCES.toml").read_text(encoding="utf-8"))
    listed = {entry["file"] for entry in licences["asset"]}
    assert "atlas.png" in listed and "atlas.json" not in listed
    assert listed == {path.name for path in folder.iterdir() if path.suffix in (".svg", ".png")}


def test_the_assets_page_summarises_an_atlas_and_flags_an_unsigned_full_figure(
    side, tmp_path, monkeypatch
):
    folder = tmp_path / "rigs" / "sample"
    folder.mkdir(parents=True)
    (folder / "atlas.png").write_bytes(side[0].png)
    (folder / "atlas.json").write_text(manifest_text(side[0].manifest), encoding="utf-8")
    (folder / "character_full.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (folder / "other.json").write_text('{"hello": 1}')
    (folder / "LICENCES.toml").write_text(
        '[[asset]]\nfile = "character_full.svg"\nlicence = "claude-drawn"\nvideo_use = true\n'
        '[[asset]]\nfile = "atlas.png"\nlicence = "claude-drawn"\nvideo_use = true\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(assets_index, "ASSETS", tmp_path)
    page = assets_index.section(folder)
    assert "atlas manifest: 15 frames; animations: walk (8)" in page
    assert page.count('class="data"') == 1
    assert "claude-drawn, likeness not signed, video ok" in page  # the full figure
    assert "claude-drawn, video ok" in page  # the atlas picture needs no record of its own
    assert "no licence record" in page  # other.json is not an atlas, so it stays red
