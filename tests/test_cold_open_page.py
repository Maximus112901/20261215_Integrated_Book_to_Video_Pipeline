"""The cold open's HyperFrames project, runner command, motion check maths and command errors."""

import json
import re
import shutil
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.character import Character, CharacterPart, RigPose
from kdp_longform.domain.cold_open_timeline import (
    location_card_line,
    place_lines,
    pov_beats,
    pov_length_s,
)
from kdp_longform.domain.settings import Rect
from kdp_longform.infrastructure.cold_open_layers import (
    DARK_FILL,
    LIT_MOUTH,
    hidden_indices,
    part_svg,
    posed_layer,
    puppet_frames,
)
from kdp_longform.infrastructure.cold_open_page import ColdOpenArt, write_cold_open_project
from kdp_longform.infrastructure.hyperframes_runner import HyperFramesRunner
from kdp_longform.infrastructure.motion_check import (
    changed_shares,
    motion_pairs,
    sample_args,
    still_pairs,
)
from kdp_longform.main import main

ROOT = Path(__file__).resolve().parents[1]
LINES = (
    (1, "Still walking the halls... at this hour?"),
    (2, "No. Not down here. Not now."),
    (3, "I didn't mean..."),
    (5, "Breathe. Think. What now?"),
    (6, "Road shut. Nobody leaves."),
    (7, "Unless... the keys point elsewhere."),
)
# name, parent, pivot, z, rest, swap
PARTS = [
    ("torso", None, (512, 800), 20, True, None),
    ("hair_back", "head", (512, 395), 5, True, None),
    ("head", "torso", (512, 395), 40, True, None),
    ("eyes_open", "head", (512, 395), 50, True, "eyes"),
    ("brows_neutral", "head", (512, 395), 50, True, "brows"),
    ("arm_left", "torso", (650, 520), 30, True, None),
    ("arm_right", "torso", (380, 520), 30, True, None),
    ("forearm_left", "arm_left", (740, 690), 32, True, None),
    ("forearm_right", "arm_right", (290, 690), 32, True, None),
    ("hand_left_open", "forearm_left", (850, 860), 31, True, "hand_left"),
    ("hand_left_fist", "forearm_left", (850, 860), 31, False, "hand_left"),
    ("hand_right_open", "forearm_right", (175, 860), 31, True, "hand_right"),
    ("hand_right_fist", "forearm_right", (175, 860), 31, False, "hand_right"),
    *[
        (f"mouth_{shape}", "head", (512, 395), 50, shape == "closed", "mouth")
        for shape in ("closed", "open", "side", "sneer", "smile")
    ],
]


@pytest.fixture
def rig(tmp_path):
    folder = tmp_path / "rig"
    folder.mkdir()
    parts = []
    for i, (name, parent, (x, y), z, rest, swap) in enumerate(PARTS):
        top = y - 20 if name.startswith("mouth") else y - 60
        shape = f"M {x - 40} {top} L {x + 40} {top} L {x + 40} {y + 60} L {x - 40} {y + 60} Z"
        fill = f"#{i:02X}{i:02X}A0"
        (folder / f"{name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg"><path d="{shape}" fill="{fill}"/></svg>',
            encoding="utf-8",
        )
        parts.append(CharacterPart(name, parent, f"{name}.svg", "", "", (x, y), z, rest, swap))
    poses = (RigPose("stand", (), (), ()), RigPose("startled", (("arm_left", -40.0),), (), ()))
    character = Character(
        "suspect-1",
        "Clerk",
        "owner",
        (0, 0, 1024, 1536),
        "",
        "",
        "",
        tuple(parts),
        "suspect",
        3,
        poses,
    )
    return CharacterRig(character, str(folder))


@pytest.fixture
def pov(settings):
    return settings.pov_cold_open


def write(tmp_path, rig, settings, project_name="page"):
    pov = settings.pov_cold_open
    room = tmp_path / "room.png"
    room.write_bytes(b"png")
    font = ROOT / "input" / "fonts" / "AtkinsonHyperlegible-Regular.ttf"
    gsap = tmp_path / "gsap.min.js"
    gsap.write_text("/* gsap */", encoding="utf-8")
    project = tmp_path / project_name
    write_cold_open_project(
        project,
        ColdOpenArt(rig, rig, room, font, font, gsap, "#FFCF70"),
        place_lines(LINES, pov),
        location_card_line("Grain Loft · around 3:40 AM", pov),
        pov,
        settings.stage,
    )
    return project


def case_data(project: Path) -> dict:
    text = (project / "case.js").read_text(encoding="utf-8")
    return json.loads(text.removeprefix("window.CASE = ").rstrip().removesuffix(";"))


# ----- the project -----


def test_the_project_has_one_variables_file_per_look(tmp_path, rig, settings):
    project = write(tmp_path, rig, settings)
    looks = {
        name: json.loads((project / f"variables-{name}.json").read_text(encoding="utf-8"))
        for name in ("masked", "unmasked", "qa")
    }
    assert looks == {
        "masked": {"mode": "masked", "qa": "off"},
        "unmasked": {"mode": "unmasked", "qa": "off"},
        "qa": {"mode": "masked", "qa": "on"},
    }
    html = (project / "index.html").read_text(encoding="utf-8")
    declared = json.loads(re.search(r"data-composition-variables='([^']+)'", html).group(1))
    assert {item["id"] for item in declared} == {"mode", "qa"}
    assert f'data-duration="{pov_length_s(settings.pov_cold_open):g}"' in html
    assert "{{" not in html
    # GSAP comes from the pinned install, never from a CDN: no page asks the network.
    assert not re.search(r"https?://", html + (project / "cold-open.js").read_text("utf-8"))
    assert (project / "gsap.min.js").read_text(encoding="utf-8") == "/* gsap */"


def test_the_page_carries_the_timeline_numbers(tmp_path, rig, settings, pov):
    data = case_data(write(tmp_path, rig, settings))
    assert data["beats"] == [[round(b.start_s, 4), round(b.end_s, 4)] for b in pov_beats(pov)]
    assert [line["text"] for line in data["lines"]] == [text for _beat, text in LINES]
    assert all(len(line["chars"]) == len(line["text"]) for line in data["lines"])
    assert data["card"]["text"] == "Grain Loft · around 3:40 AM"
    puppet = data["puppet"]
    beats = pov_beats(pov)
    assert puppet["first"] == round(beats[5].start_s * settings.stage.fps)
    assert len(puppet["frames"]) == round(beats[7].end_s * 30) - puppet["first"] + 1
    names = [part[0] for part in PARTS]
    assert {names[i] for i in puppet["hidden"]} == {"hair_back", "eyes_open", "brows_neutral"}


def test_the_same_inputs_write_the_same_files(tmp_path, rig, settings):
    one = write(tmp_path, rig, settings, "one")
    two = write(tmp_path, rig, settings, "two")
    files = sorted(path.relative_to(one) for path in one.rglob("*") if path.is_file())
    assert files == sorted(path.relative_to(two) for path in two.rglob("*") if path.is_file())
    for name in files:
        assert (one / name).read_bytes() == (two / name).read_bytes(), name


def test_the_void_beats_share_one_box_in_the_page(tmp_path, rig, settings):
    puppet = case_data(write(tmp_path, rig, settings))["puppet"]
    # One box and one scale for every frame of beats 5 to 7: only the parts move inside it.
    assert set(puppet["box"]) == {"x", "y"} and puppet["scale"] > 0


# ----- the layers -----


def test_the_dark_look_is_near_black_with_a_lit_mouth(rig):
    parts = {part.name: part for part in rig.character.parts}
    assert DARK_FILL in part_svg(rig, parts["torso"], "dark", "#FFCF70")
    assert LIT_MOUTH in part_svg(rig, parts["mouth_open"], "dark", "#FFCF70")
    assert "#FFCF70" in part_svg(rig, parts["torso"], "rim", "#FFCF70")
    assert "#00" + "00A0" in part_svg(rig, parts["torso"], "colour", "#FFCF70")


def test_a_dark_layer_never_draws_hair_eyes_or_brows(rig):
    every = posed_layer(rig, "stand", "colour", "#FFCF70", lambda part: True).svg
    dark = posed_layer(rig, "stand", "dark", "#FFCF70", lambda part: True).svg
    assert every.count("<path") == dark.count("<path") + 3


def test_the_masked_hidden_parts_are_the_hair_eyes_and_brows(rig):
    names = [rig.character.parts[i].name for i in hidden_indices(rig.character.parts)]
    assert sorted(names) == ["brows_neutral", "eyes_open", "hair_back"]


# ----- beat 1: the generic oblong head on the shoulder layers -----


def _ellipse(svg: str) -> tuple[float, float, float, float, str]:
    match = re.search(
        r'<ellipse cx="([-\d.]+)" cy="([-\d.]+)" rx="([-\d.]+)" ry="([-\d.]+)" fill="([^"]+)"/>',
        svg,
    )
    assert match is not None, svg[:200]
    centre_x, centre_y, radius_x, radius_y, fill = match.groups()
    return float(centre_x), float(centre_y), float(radius_x), float(radius_y), fill


def test_the_shoulder_layers_carry_one_generic_oblong_each(tmp_path, rig, settings, pov):
    project = write(tmp_path, rig, settings)
    # The fixture torso is one path, x 472-552 with its top at y=740, and the head pivot x is 512.
    expected_width = pov.head_width_frac * 80
    expected_height = expected_width * pov.head_aspect
    expected_bottom = 740 + (1 - pov.head_overlap_frac) * expected_height
    for name, expected_fill in (
        ("shoulder.svg", DARK_FILL),
        ("shoulder-colour.svg", colour_of("head")),
    ):
        svg = (project / "assets" / name).read_text(encoding="utf-8")
        assert svg.count("<ellipse") == 1
        centre_x, centre_y, radius_x, radius_y, fill = _ellipse(svg)
        assert fill == expected_fill
        assert centre_x == pytest.approx(512)
        assert radius_x == pytest.approx(expected_width / 2, rel=1e-3)
        assert radius_y == pytest.approx(expected_height / 2, rel=1e-3)
        assert centre_y + radius_y == pytest.approx(expected_bottom, rel=1e-3)


def test_no_other_layer_carries_an_oblong(tmp_path, rig, settings):
    project = write(tmp_path, rig, settings)
    for name in (
        "hands2.svg",
        "hands2-colour.svg",
        "hand_left4.svg",
        "hand_right4-colour.svg",
        "target.svg",
    ):
        assert "<ellipse" not in (project / "assets" / name).read_text(encoding="utf-8")


def test_the_oblong_leaves_the_torso_on_the_same_stage_pixels(tmp_path, rig, settings):
    project = write(tmp_path, rig, settings)
    place = case_data(project)["layers"]["shoulder"]
    viewbox = (project / "assets" / "shoulder.svg").read_text(encoding="utf-8")
    box_x, box_y, _box_w, box_h = (
        float(value) for value in re.search(r'viewBox="([^"]+)"', viewbox).group(1).split()
    )
    scale = place["h"] / box_h
    # Without the oblong the fixture layer box is x 340-690, y 460-860 at (-430, 640), scale 3.75:
    # the torso corner (472, 740) lands at stage (65, 1690), and must still land there.
    assert place["x"] + (472 - box_x) * scale == pytest.approx(65, abs=0.5)
    assert place["y"] + (740 - box_y) * scale == pytest.approx(1690, abs=0.5)


def test_changing_the_head_drawn_size_does_not_change_the_oblong(rig, pov):
    def keep_shoulders(part):
        return part.name in ("torso", "arm_left", "arm_right")

    def oblong():
        layer = posed_layer(
            rig,
            "stand",
            "dark",
            "#FFCF70",
            keep_shoulders,
            add_head_oblong=True,
            settings=pov,
        )
        return _ellipse(layer.svg)

    before = oblong()
    head_path = Path(rig.book_folder) / "head.svg"
    head_path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><path d="M 392 335 L 632 335 '
        'L 632 455 L 392 455 Z" fill="#0202A0"/></svg>',
        encoding="utf-8",
    )
    assert oblong() == before


def test_the_puppet_frames_follow_the_acting(rig, pov):
    beats = pov_beats(pov)
    first = round(beats[6].start_s * 30)
    frames = puppet_frames(rig, pov, first, round(beats[6].length_s * 30), 30)
    names = [part.name for part in rig.character.parts]
    fist = names.index("hand_right_fist")
    assert fist not in frames[0]["s"] and fist in frames[-1]["s"]
    assert all(len(frame["m"]) == len(frame["s"]) for frame in frames)


# ----- beat 4: the candle in the hand (REACTION_SHOCK) -----


def colour_of(name: str) -> str:
    i = [part[0] for part in PARTS].index(name)
    return f"#{i:02X}{i:02X}A0"


def test_the_beat_4_right_hand_grips_the_candle_with_a_fist(tmp_path, rig, settings):
    project = write(tmp_path, rig, settings)
    hand = (project / "assets" / "hand_right4-colour.svg").read_text(encoding="utf-8")
    assert colour_of("hand_right_fist") in hand
    assert colour_of("hand_right_open") not in hand
    # Beat 2 still shows open hands.
    hands2 = (project / "assets" / "hands2-colour.svg").read_text(encoding="utf-8")
    assert colour_of("hand_right_open") in hands2


def test_a_rig_with_no_fist_keeps_its_open_hand_in_beat_4(tmp_path, rig, settings):
    character = rig.character
    parts = tuple(part for part in character.parts if part.name != "hand_right_fist")
    no_fist = replace(rig, character=replace(character, parts=parts))
    project = write(tmp_path, no_fist, settings)
    hand = (project / "assets" / "hand_right4-colour.svg").read_text(encoding="utf-8")
    assert colour_of("hand_right_open") in hand


def test_the_candle_sits_inside_the_beat_4_hand(tmp_path, rig, settings):
    layer = case_data(write(tmp_path, rig, settings))["layers"]["handR4"]
    grip = layer["grip"]
    assert layer["x"] <= grip["x"] <= layer["x"] + layer["w"]
    # The hand hangs at the bottom of its layer, below the forearm.
    assert layer["y"] + layer["h"] / 2 < grip["y"] <= layer["y"] + layer["h"]


def test_the_candle_shakes_and_flickers_only_in_beat_4(tmp_path, rig, settings, pov):
    data = case_data(write(tmp_path, rig, settings))
    beat = pov_beats(pov)[4]
    for key in ("candleTremble", "candleFlicker"):
        times = [time for time, _value in data[key]]
        assert times, key
        assert times == sorted(times), key
        assert beat.start_s <= times[0] and times[-1] < beat.end_s, key
    assert {offset for _time, offset in data["candleTremble"]} <= {-4.0, -2.0, 2.0, 4.0}
    assert all(0.7 <= level <= 1.0 for _time, level in data["candleFlicker"])


# ----- the runner, the motion check -----


def test_the_cold_open_render_command(tmp_path):
    runner = HyperFramesRunner(tmp_path / "hf", 4)
    cli = str(tmp_path / "hf" / "node" / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs")
    plain = [
        "node",
        cli,
        "render",
        "page",
        "--workers",
        "4",
        "--output",
        "out.mp4",
    ]
    assert runner.command(Path("page"), Path("out.mp4")) == plain  # the character scenes
    assert runner.command(Path("page"), Path("out.mp4"), Path("v.json"), 30) == [
        *plain,
        "--variables-file",
        "v.json",
        "--strict-variables",
        "--fps",
        "30",
        "--no-browser-gpu",
        "--quiet",
    ]


def test_the_motion_check_samples_every_half_second():
    args = sample_args(Path("qa.mp4"), 0.5)
    assert "fps=1/0.5:round=down,scale=480:270,format=gray" in args


def test_changed_shares_count_pixels_over_the_level():
    frames = np.zeros((3, 4, 5), dtype=np.uint8)
    frames[1, 0, :] = 20  # 5 of 20 pixels change by 20
    frames[2] = frames[1]
    frames[2, 3, 0] = 25  # then 1 pixel changes by 25
    assert changed_shares(frames, 12) == [0.25, 0.05]
    assert changed_shares(frames, 22) == [0.0, 0.05]


def test_only_the_planned_stillness_may_be_still():
    pairs = motion_pairs([0.01, 0.0, 0.0, 0.02], 0.5, (1.0, 1.5))
    assert [pair.exempt for pair in pairs] == [False, False, True, False]
    failing = still_pairs(pairs, 0.002)
    assert [pair.start_s for pair in failing] == [0.5]


# ----- text inside the safe zone -----


def test_every_text_box_stays_inside_the_safe_zone(settings, pov):
    area = settings.safe_zone.area(settings.stage)
    keep_clear = settings.safe_zone.keep_clear(settings.stage)
    for x, y, w, h in (pov.text_box, pov.card_box, pov.title_box):
        assert area.x <= x and x + w <= area.x + area.w, (x, w)
        assert area.y <= y and y + h <= area.y + area.h, (y, h)
        box = Rect(x, y, w, h)
        for clear in keep_clear:
            overlaps = not (
                box.x + box.w <= clear.x
                or clear.x + clear.w <= box.x
                or box.y + box.h <= clear.y
                or clear.y + clear.h <= box.y
            )
            assert not overlaps, (box, clear)


# ----- the command -----


def test_a_missing_fact_sheet_names_the_file_and_the_factory_commands(tmp_path, capsys):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    book = tmp_path / "input" / "books" / "synthetic-case"
    book.mkdir(parents=True)
    shutil.copy(
        ROOT / "tests" / "fixtures" / "video_pack" / "story_v2.video_pack.json",
        book / "video_pack.json",
    )
    episodes = tmp_path / "input" / "episodes" / "synthetic-case"
    episodes.mkdir(parents=True)
    spec = {
        "format_version": 1,
        "mode": "case_file",
        "book_slug": "synthetic-case",
        "episode_id": "case-009",
        "mystery": 1,
        "pov_cold_open": {
            "lines": [{"beat": beat, "text": text} for beat, text in LINES[:5]],
            "detective_line": "Someone here tried to frame an innocent person.",
        },
    }
    (episodes / "case-009.json").write_text(json.dumps(spec), encoding="utf-8")
    code = main(["--root", str(tmp_path), "cold-open", "synthetic-case", "case-009"])
    error = capsys.readouterr().err
    assert code == 1
    assert "case-001-cold-open.md is missing" in error
    assert "`cold-open`" in error and "`video-pack`" in error
