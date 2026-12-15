"""The default description, tags and pinned comment (config/upload.toml)."""

from dataclasses import replace
from pathlib import Path

import pytest

from kdp_longform.application.release_qa import FAIL, PASS, book_link_check
from kdp_longform.application.upload_text import (
    TAG_LIMIT,
    Listing,
    UploadSettings,
    description_text,
    pinned_comment_text,
    tags_text,
    with_book_link,
)
from kdp_longform.infrastructure.upload_config import UploadConfigError, load_upload_settings

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = UploadSettings(
    intro="Find every word.",
    comment_prompt="Comment who did it!",
    amazon_links={},
    pinned_comment="Who did it? More: {link}",
    ai_voice_line="AI voice.",
    tags=("word search", "cozy mystery"),
    adult_tags=("for adults",),
)
GENERAL = Listing("A hook.", "Book One", "general", narrated=True)
CHAPTERS = "00:00 Opening\n00:44 Puzzle 1\n"
LINK = "https://www.amazon.com/dp/B000000000"


def test_description_has_every_part_in_order():
    text = description_text(GENERAL, SETTINGS, CHAPTERS, "Music: X\n")
    positions = [
        text.index(part)
        for part in (
            "A hook.",
            "Find every word.",
            "Comment who did it!",
            "00:00 Opening",
            "From: Book One on Amazon",
            "Music: X",
            "AI voice.",
        )
    ]
    assert positions == sorted(positions)


def test_kids_description_has_no_comment_prompt_and_unvoiced_has_no_ai_line():
    kids = Listing("A hook.", "Book One", "made_for_kids", narrated=False)
    text = description_text(kids, SETTINGS, CHAPTERS, "")
    assert "Comment" not in text
    assert "AI voice." not in text


def test_a_link_set_after_the_render_goes_under_play_along_once():
    plain = description_text(GENERAL, SETTINGS, CHAPTERS, "Music: X\n")
    assert "http" not in plain
    assert book_link_check(plain, LINK).status == FAIL
    assert book_link_check(plain, "").status == FAIL
    linked = with_book_link(plain, LINK)
    assert f"From: Book One on Amazon\n{LINK}\n\nMusic: X" in linked
    assert book_link_check(linked, LINK).status == PASS
    assert with_book_link(linked, LINK) == linked
    other = "https://a.co/d/abc"
    changed = with_book_link(linked, other)
    assert LINK not in changed and other in changed
    rendered = replace(GENERAL, amazon_link=LINK)
    assert description_text(rendered, SETTINGS, CHAPTERS, "Music: X\n") == linked
    elsewhere = f"{LINK}\n\nPLAY ALONG\nFrom: x\n"
    assert book_link_check(elsewhere, LINK).status == FAIL


def test_the_pinned_comment_has_the_link_and_a_kids_video_has_none():
    assert pinned_comment_text(SETTINGS, LINK, "general") == f"Who did it? More: {LINK}"
    assert pinned_comment_text(SETTINGS, LINK, "made_for_kids") == ""
    assert pinned_comment_text(SETTINGS, "", "general") == ""


def test_tags_put_book_title_first_and_drop_adult_tags_for_kids():
    assert tags_text(GENERAL, SETTINGS) == "Book One, word search, cozy mystery, for adults\n"
    kids = Listing("h", "Book One", "made_for_kids", narrated=False)
    assert "for adults" not in tags_text(kids, SETTINGS)


def test_tags_stay_within_the_limit_and_keep_priority_order():
    many = tuple(f"tag number {i:03d}" for i in range(100))
    result = tags_text(GENERAL, replace(SETTINGS, tags=many, adult_tags=()))
    tags = result.strip().split(", ")
    assert tags[0] == "Book One"
    assert tags[1:] == list(many[: len(tags) - 1])
    assert sum(len(tag) + 2 for tag in tags) + len(tags) - 1 <= TAG_LIMIT


def test_default_config_loads():
    assert load_upload_settings(ROOT / "config" / "upload.toml").tags


def _config(tags="[]", link="", comment="{link}"):
    return (
        f'intro="i"\ncomment_prompt="c"\npinned_comment="{comment}"\nai_voice_line="a"\n'
        f'tags={tags}\nadult_tags=[]\n[amazon_links]\nbook="{link}"\n'
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"tags": '["a,b"]'},
        {"link": "http://amazon.com/dp/x"},
        {"link": "https://evil.test/amazon.com/"},
        {"comment": "no link"},
    ],
)
def test_config_rejects_a_bad_tag_link_or_comment(tmp_path, changes):
    path = tmp_path / "upload.toml"
    path.write_text(_config(**changes), encoding="utf-8")
    with pytest.raises(UploadConfigError):
        load_upload_settings(path)
    path.write_text(_config(link=LINK), encoding="utf-8")
    assert load_upload_settings(path).link_for("book") == LINK
