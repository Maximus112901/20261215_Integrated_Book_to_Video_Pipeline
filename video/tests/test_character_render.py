"""The HyperFrames side of a character scene (ADR 0011, ADR 0024): page, command, runner."""

import json
import re
from pathlib import Path

import pytest
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.adapters.ffmpeg_commands import encode_segment_args, transcode_clip_args
from kdp_longform.domain.character_scene import CharacterScenePlan
from kdp_longform.infrastructure.character_page import SceneLook, write_scene_project
from kdp_longform.infrastructure.hyperframes_runner import (
    OPT_OUTS,
    HyperFramesError,
    HyperFramesRunner,
)

FIXTURES = Path(__file__).parent / "fixtures"
TEMPLATES = Path(__file__).parent.parent / "src" / "kdp_longform" / "infrastructure" / "templates"


@pytest.fixture
def gsap_file(tmp_path):
    """A stand-in `gsap.min.js`. The page copies it; its bytes are the render's GSAP."""
    path = tmp_path / "gsap.min.js"
    path.write_text("/* gsap */", encoding="utf-8")
    return path


def scene_data(project: Path) -> dict:
    text = (project / "scene-data.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"window\.SCENE_DATA = (\{.*\});", text).group(1))


@pytest.fixture
def character():
    data = json.loads((FIXTURES / "pack" / "video_pack.json").read_text(encoding="utf-8"))
    data["assets"]["characters"] = json.loads(
        (PACKS / "characters_block.json").read_text(encoding="utf-8")
    )
    data["assets"] = dict(sorted(data["assets"].items()))
    book = parse_pack(json.dumps(data), video_grid_sizes=frozenset({12, 13, 15, 17}))
    return book.characters[0]


@pytest.fixture
def parts_root(tmp_path, character):
    root = tmp_path / "book"
    for part in character.parts:
        target = root / part.path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(f"<svg>{part.name}</svg>", encoding="utf-8")
    return root


def test_transcode_matches_the_pillow_encode_options(settings, tmp_path):
    pillow = encode_segment_args(settings.stage, settings.render, tmp_path / "a.mp4")
    other = transcode_clip_args(
        settings.stage, settings.render, tmp_path / "raw.mp4", tmp_path / "a.mp4", 240
    )
    # Everything from "-an" on is shared, so the concat demuxer can copy both kinds of clip.
    assert pillow[pillow.index("-an") :] == other[other.index("-an") :]
    assert other[other.index("-i") + 1] == str(tmp_path / "raw.mp4")
    assert other[other.index("-frames:v") + 1] == "240"


def test_page_holds_one_frame_of_numbers_per_stage_frame(
    character, parts_root, settings, tmp_path, gsap_file
):
    plan = CharacterScenePlan(2.0, (0.5, 1.5))
    write_scene_project(
        tmp_path / "page", character, parts_root, settings.character, settings.stage,
        settings.safe_zone.area(settings.stage), "#000", plan, 60, gsap=gsap_file,
    )  # fmt: skip
    data = scene_data(tmp_path / "page")
    assert len(data["frames"]) == 60
    assert all(len(frame["m"]) == len(character.parts) for frame in data["frames"])
    for part in character.parts:
        assert (tmp_path / "page" / "assets" / f"{part.name}.svg").is_file()
    assert (tmp_path / "page" / "gsap.min.js").read_text(encoding="utf-8") == "/* gsap */"
    assert (tmp_path / "page" / "shared.js").is_file()
    assert (tmp_path / "page" / "base.css").is_file()


def test_page_loads_only_local_files_and_runs_on_gsap(
    character, parts_root, settings, tmp_path, gsap_file
):
    write_scene_project(
        tmp_path / "page", character, parts_root, settings.character, settings.stage,
        settings.safe_zone.area(settings.stage), "#000", CharacterScenePlan(1.0), 30,
        gsap=gsap_file,
    )  # fmt: skip
    for name in ("index.html", "scene.js", "shared.js", "scene-data.js"):
        text = (tmp_path / "page" / name).read_text(encoding="utf-8")
        assert not re.search(r"https?://", text.replace("http://www.w3.org", "")), name
    page = (tmp_path / "page" / "index.html").read_text(encoding="utf-8")
    assert 'data-width="1920"' in page and "data-no-timeline" not in page
    assert '<script src="gsap.min.js"></script>' in page
    script = (tmp_path / "page" / "scene.js").read_text(encoding="utf-8")
    assert 'window.__timelines["root"] = tl' in script
    assert "Math.random" not in script


def test_the_templates_have_no_remote_url_and_the_shared_library_is_deterministic():
    for path in sorted(TEMPLATES.rglob("*")):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert not re.search(r"https?://", text.replace("http://www.w3.org", "")), path
    shared = (TEMPLATES / "stage" / "shared.js").read_text(encoding="utf-8")
    assert "Math.random" not in shared and "Date.now" not in shared


def test_a_missing_gsap_stops_the_page_with_the_setup_step_named(
    character, parts_root, settings, tmp_path
):
    with pytest.raises(FileNotFoundError, match="GSAP is not installed"):
        write_scene_project(
            tmp_path / "page", character, parts_root, settings.character, settings.stage,
            settings.safe_zone.area(settings.stage), "#000", CharacterScenePlan(1.0), 30,
            gsap=tmp_path / "nope" / "gsap.min.js",
        )  # fmt: skip


def test_the_card_and_motif_boxes_stay_inside_the_safe_area(
    character, parts_root, settings, tmp_path, gsap_file
):
    look = SceneLook(
        title="A Title", card_back="#111111", card_ink="#eeeeee", card_edge="#ffcc00", motif=""
    )
    plan = CharacterScenePlan(4.0, side="left", enters=True, card="A Title")
    write_scene_project(
        tmp_path / "page", character, parts_root, settings.character, settings.stage,
        settings.safe_zone.area(settings.stage), "#000", plan, 120, look=look, gsap=gsap_file,
    )  # fmt: skip
    area = settings.safe_zone.area(settings.stage)
    data = scene_data(tmp_path / "page")
    for box in (data["card"]["box"],):
        x, y, width, height = box
        assert x >= area.x and y >= area.y
        assert x + width <= area.right and y + height <= area.bottom


def test_a_still_page_shows_the_light_and_dust_of_its_moment(
    character, parts_root, settings, tmp_path, gsap_file
):
    """A one-frame page at 2 s stands where the video stands then: light held, motes placed."""
    write_scene_project(
        tmp_path / "page", character, parts_root, settings.character, settings.stage,
        settings.safe_zone.area(settings.stage), "#000", CharacterScenePlan(4.0), 1,
        first_frame=60, gsap=gsap_file,
    )  # fmt: skip
    data = scene_data(tmp_path / "page")
    assert data["lights"] and data["lights"][0]["at"] == 1.0
    assert data["dust"] and all(0 < mote["opacity"] <= 0.8 for mote in data["dust"])
    assert data["camera"]["staticScale"] > 1.0  # pushed in, as the video is at 2 s
    write_scene_project(
        tmp_path / "clip", character, parts_root, settings.character, settings.stage,
        settings.safe_zone.area(settings.stage), "#000", CharacterScenePlan(4.0), 120,
        gsap=gsap_file,
    )  # fmt: skip
    clip = scene_data(tmp_path / "clip")
    assert "at" not in clip["lights"][0] and "opacity" not in clip["dust"][0]
    assert clip["lights"][0]["x"] == data["lights"][0]["x"]


def test_speech_moves_the_mouth_only_inside_its_span(
    character, parts_root, settings, tmp_path, gsap_file
):
    write_scene_project(
        tmp_path / "page", character, parts_root, settings.character, settings.stage,
        settings.safe_zone.area(settings.stage), "#000", CharacterScenePlan(2.0, (1.0, 2.0)), 60,
        gsap=gsap_file,
    )  # fmt: skip
    frames = scene_data(tmp_path / "page")["frames"]
    parts = sorted(character.parts, key=lambda part: (part.z, part.name))
    open_index = next(i for i, part in enumerate(parts) if part.name == "mouth_open")
    before = {open_index in frame["s"] for frame in frames[:30]}
    during = {open_index in frame["s"] for frame in frames[30:]}
    assert before == {False} and True in during


def test_runner_sets_every_opt_out_and_keeps_its_files_in_home(tmp_path):
    runner = HyperFramesRunner(tmp_path / "hf", 4)
    env = runner.environment()
    assert all(env[name] == value for name, value in OPT_OUTS.items())
    assert env["HYPERFRAMES_CACHE_DIR"] == str(tmp_path / "hf" / "cache")
    command = runner.command(tmp_path / "p", tmp_path / "o.mp4")
    assert command[2:] == [
        "render", str(tmp_path / "p"), "--workers", "4", "--output", str(tmp_path / "o.mp4"),
    ]  # fmt: skip


def test_runner_accepts_the_browser_that_the_environment_names(tmp_path, monkeypatch):
    runner = HyperFramesRunner(tmp_path / "hf", 4)
    browser = tmp_path / "google-chrome"
    monkeypatch.setenv("PUPPETEER_EXECUTABLE_PATH", str(browser))
    assert not runner.has_chrome()  # the named file does not exist
    browser.write_text("", encoding="utf-8")
    assert runner.has_chrome()


def test_runner_refuses_when_the_tool_or_chrome_is_missing(tmp_path, monkeypatch):
    # A cloud container names its own Chrome here; this test is about the setup step's folder.
    monkeypatch.delenv("PUPPETEER_EXECUTABLE_PATH", raising=False)
    runner = HyperFramesRunner(tmp_path / "hf", 4)
    with pytest.raises(HyperFramesError, match="not installed"):
        runner.render(tmp_path / "p", tmp_path / "o.mp4")
    runner.cli.parent.mkdir(parents=True)
    runner.cli.write_text("", encoding="utf-8")
    with pytest.raises(HyperFramesError, match="never downloads"):
        runner.render(tmp_path / "p", tmp_path / "o.mp4")
    chrome = runner.home / "cache" / "chrome" / "chrome-headless-shell" / "v" / "x"
    chrome.mkdir(parents=True)
    (chrome / "chrome-headless-shell.exe").write_text("", encoding="utf-8")
    with pytest.raises(HyperFramesError, match="GSAP is not installed"):
        runner.render(tmp_path / "p", tmp_path / "o.mp4")


def test_the_rig_box_stays_inside_the_safe_area(settings):
    from kdp_longform.domain.character_scene import scene_placement

    area = settings.safe_zone.area(settings.stage)
    for viewbox in ((0, 0, 1024, 1536), (0, 0, 1000, 500), (50, 20, 400, 400)):
        scale, left, top = scene_placement(viewbox, area, settings.character.safe_area_share)
        view_x, view_y, view_w, view_h = viewbox
        box_left, box_top = left + view_x * scale, top + view_y * scale
        assert box_left >= area.x - 1e-9 and box_top >= area.y - 1e-9
        assert box_left + view_w * scale <= area.right + 1e-9
        assert box_top + view_h * scale <= area.bottom + 1e-9


@pytest.fixture
def page(character, parts_root, settings, tmp_path, gsap_file):
    """Write a scene project into a new folder and return its page data text."""

    def write(name, plan, character_settings=None, count=30, first_frame=0):
        write_scene_project(
            tmp_path / name, character, parts_root, character_settings or settings.character,
            settings.stage, settings.safe_zone.area(settings.stage), "#000", plan, count,
            first_frame, gsap=gsap_file,
        )  # fmt: skip
        return (tmp_path / name / "scene-data.js").read_text(encoding="utf-8")

    return write


def test_a_changed_pose_setting_or_rig_file_changes_the_scene_files(
    page, character, parts_root, settings, tmp_path
):
    """The scene is rebuilt on every render, so its page and part files are what decides the look.

    A change to the plan, a config value, a rig file or the start frame must change them.
    """
    from dataclasses import replace

    plan = CharacterScenePlan(2.0, (0.5, 1.5))
    base = page("base", plan)
    moved = replace(settings.character, sway_deg=settings.character.sway_deg + 3)
    assert page("cfg", plan, moved) != base
    assert page("plan", CharacterScenePlan(2.0, (1.0, 1.5))) != base
    assert page("later", plan, first_frame=7) != base
    first = character.parts[0]
    (parts_root / first.path).write_text("<svg>changed</svg>", encoding="utf-8")
    page("rig", plan)
    changed = (tmp_path / "rig" / "assets" / f"{first.name}.svg").read_bytes()
    assert changed != (tmp_path / "base" / "assets" / f"{first.name}.svg").read_bytes()


def test_a_one_frame_page_holds_the_pose_of_that_frame_of_the_scene(page):
    plan = CharacterScenePlan(2.0, (0.5, 1.5))
    whole = json.loads(
        re.search(r"window\.SCENE_DATA = (\{.*\});", page("whole", plan, count=60)).group(1)
    )
    one = json.loads(
        re.search(
            r"window\.SCENE_DATA = (\{.*\});", page("one", plan, count=1, first_frame=40)
        ).group(1)
    )
    assert one["frames"] == [whole["frames"][40]] and len(one["frames"]) == 1


def test_first_frame_png_command_takes_one_frame(tmp_path):
    from kdp_longform.adapters.ffmpeg_commands import first_frame_png_args

    assert first_frame_png_args(tmp_path / "a.mp4", tmp_path / "a.png") == [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(tmp_path / "a.mp4"), "-frames:v", "1", str(tmp_path / "a.png"),
    ]  # fmt: skip
