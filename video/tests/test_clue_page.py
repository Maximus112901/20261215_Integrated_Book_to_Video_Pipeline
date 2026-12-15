"""The clue scene page (ADR 0024): assets, page data, safe boxes. No Chrome here."""

import json
import re
from pathlib import Path

import pytest
from PIL import Image

from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.episode_plan import SegmentSpec
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import build_screen_layout
from kdp_longform.domain.pose import Pose
from kdp_longform.infrastructure.clue_page import write_clue_project
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.segment_renderer import is_clue_segment

PLAN = CaseScreenPlan(
    kind="clue",
    title="The Clue",
    subtitle="Case 4",
    duration_s=6.0,
    lead="A muddy boot by the door.",
    text="The note says the kettle was still warm.",
    subjects=(("suspect", "Ada"), ("item", "Key"), ("place", "Hall")),
    item_tags=("key",),
    pose=Pose("neutral", "left", False, "full", "stand"),
    motif=True,
    speaking=(1.0, 3.0),
)


class FakeLook:
    detective = None  # no rig: the static figure path


class FakeScenery:
    """The pictures of a themed case, as solid blocks. Only their sizes and files matter."""

    def __init__(self):
        self.look = FakeLook()

    def backdrop(self, size):
        return Image.new("RGB", size, (40, 30, 20))

    def figure(self, expression, height):
        picture = Image.new("RGBA", (200, height), (0, 0, 0, 0))
        picture.paste((200, 100, 50, 255), (20, 10, 180, height - 10))
        return picture

    def portrait(self, name, side, state=""):
        shade = (len(name) * 37 + len(state) * 91) % 200
        return Image.new("RGBA", (side, side), (shade, 120, 60, 255))

    def motif(self, side, state=""):
        return Image.new("RGBA", (side, side), (80, 80, 80, 255))


def clue_data(project: Path) -> dict:
    text = (project / "clue-data.js").read_text(encoding="utf-8")
    return json.loads(re.search(r"window\.CLUE_DATA = (\{.*\});", text).group(1))


@pytest.fixture
def gsap_file(tmp_path):
    path = tmp_path / "gsap.min.js"
    path.write_text("/* gsap */", encoding="utf-8")
    return path


def write_page(tmp_path, settings, theme, font_folder, gsap_file, plan=PLAN, frames=90, first=0):
    project = tmp_path / "page"
    write_clue_project(
        project,
        plan,
        frames=frames,
        first_frame=first,
        settings=settings,
        theme=theme,
        fonts=FontRegistry(font_folder),
        scenery=FakeScenery(),
        layout=build_screen_layout(settings, with_cover=False),
        badge_text="A Book",
        gsap=gsap_file,
    )
    return project


def test_clue_page_writes_its_assets_and_per_frame_states(
    tmp_path, settings, theme, font_folder, gsap_file
):
    project = write_page(tmp_path, settings, theme, font_folder, gsap_file)
    data = clue_data(project)
    assert data["frames"] == 90 and len(data["detective"]["frames"]) == 90
    assert set(data["detective"]["frames"]) == {0}  # one static figure, no rig
    assets = project / "assets"
    for name in (
        "backdrop.png",
        "heading.ttf",
        "body.ttf",
        "detective-0.png",
        "subject-1.png",
        "subject-2.png",
    ):
        assert (assets / name).is_file(), name
    suspect, item, place = data["subjects"]
    assert len(suspect["frames"]) == 90 and len(set(suspect["frames"])) >= 2
    assert "frames" not in item and "frames" not in place
    assert data["dog"]["frames"] and len(data["dog"]["frames"]) == 90
    assert len(data["bar"]["shares"]) == 90
    assert data["bar"]["shares"][0] == 1.0 and data["bar"]["shares"][-1] < 0.6
    assert (project / "gsap.min.js").read_text(encoding="utf-8") == "/* gsap */"
    page = (project / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"https?://", page.replace("http://www.w3.org", ""))
    assert 'data-width="1920"' in page and "assets/detective-0.png" in page
    script = (project / "clue.js").read_text(encoding="utf-8")
    assert 'window.__timelines["root"] = tl' in script and "Math.random" not in script


def test_clue_boxes_stay_inside_the_safe_area_and_the_panel(
    tmp_path, settings, theme, font_folder, gsap_file
):
    project = write_page(tmp_path, settings, theme, font_folder, gsap_file)
    data = clue_data(project)
    layout = build_screen_layout(settings, with_cover=False)
    panel = data["panel"]["box"]
    for key in ("title", "subtitle", "lead", "note"):
        x, y, width, height = data[key]["box"]
        assert panel[0] <= x and panel[1] <= y
        assert x + width <= panel[0] + panel[2] and y + height <= panel[1] + panel[3]
    for subject in data["subjects"]:
        x, y, width, height = subject["box"]
        assert panel[0] <= x and x + width <= panel[0] + panel[2]
        assert y + height <= panel[1] + panel[3]
    assert data["badge"]["box"] == [
        round(layout.badge.x),
        round(layout.badge.y),
        round(layout.badge.w),
        round(layout.badge.h),
    ]
    assert data["bar"]["box"] == [
        round(layout.timer_bar.x),
        round(layout.timer_bar.y),
        round(layout.timer_bar.w),
        round(layout.timer_bar.h),
    ]
    area = settings.safe_zone.area(settings.stage)
    badge_x, badge_y, badge_w, badge_h = data["badge"]["box"]
    assert badge_x >= area.x and badge_y + badge_h <= area.bottom + 1e-9


def test_a_one_frame_clue_page_shows_its_moment(tmp_path, settings, theme, font_folder, gsap_file):
    project = write_page(tmp_path, settings, theme, font_folder, gsap_file, frames=1, first=45)
    data = clue_data(project)
    assert data["camera"]["staticScale"] > 1.0  # the backdrop is pushed in at 1.5 s
    assert data["enter"] is False
    assert data["bar"]["shares"] == [0.75]
    assert len(data["detective"]["frames"]) == 1


def test_clue_text_that_cannot_fit_stops_the_page(
    tmp_path, settings, theme, font_folder, gsap_file
):
    from dataclasses import replace

    plan = replace(PLAN, lead="word " * 300)
    with pytest.raises(PlanError, match="does not fit"):
        write_page(tmp_path, settings, theme, font_folder, gsap_file, plan=plan)


def test_a_missing_gsap_stops_the_clue_page(tmp_path, settings, theme, font_folder, gsap_file):
    with pytest.raises(FileNotFoundError, match="GSAP is not installed"):
        write_page(tmp_path, settings, theme, font_folder, tmp_path / "nope.min.js")


def test_only_a_clue_screen_is_a_clue_segment():
    clue = SegmentSpec(0, "case_screen", 10, "C", round_plan=PLAN)
    assert is_clue_segment(clue)
    other = SegmentSpec(0, "case_screen", 10, "C", round_plan=CaseScreenPlan("board", "B", "", 1.0))
    assert not is_clue_segment(other)
    assert not is_clue_segment(SegmentSpec(0, "character_scene", 10, "S"))
