from pathlib import Path

import pytest
from briefs import add_brief_to_file
from fastapi.testclient import TestClient
from markupsafe import escape
from pypdf import PdfReader

from puzzlebook.config import load_config
from puzzlebook.web.app import create_app

REPLIES = Path(__file__).parent / "fixtures" / "replies"
BASE = "http://127.0.0.1:8000"
NEW_BOOK = {
    "slug": "garden",
    "title": "Garden Word Search",
    "author": "A",
    "theme": "Garden",
    "seed": "1",
    "puzzles": "2",
    "size": "15",
}


@pytest.fixture
def client(tmp_path):
    app = create_app(load_config(), tmp_path / "t.db", tmp_path / "out")
    # What the owner's browser sends from this app's own pages.
    web = TestClient(app, base_url=BASE, headers={"origin": BASE})
    web.database = tmp_path / "t.db"  # so a test can give a book its research brief
    return web


def reply(name: str) -> str:
    return (REPLIES / f"{name}.txt").read_text(encoding="utf-8")


def make_book(client, brief=True, **overrides):
    created = client.post("/books", data={**NEW_BOOK, **overrides}, follow_redirects=False)
    if brief and created.status_code == 303:
        add_brief_to_file(client.database, overrides.get("slug", NEW_BOOK["slug"]))
    return created


def paste(client, action, text, slug="garden"):
    data = {"subthemes": "Fruit\nVegetables", "reply": text, "chatbot": "Bot"}
    return client.post(f"/books/{slug}/content/{action}", data=data)


def test_book_page_says_whether_a_submitted_book_is_close(client):
    from puzzlebook.cli import main

    make_book(client)
    assert "No submitted book is close" in client.get("/books/garden").text
    make_book(client, slug="shed", title="Shed Word Search")  # same theme
    db = ["--db", str(client.database)]
    assert main([*db, "mark-published", "--book", "shed", "--on", "2026-11-16"]) == 0
    page = client.get("/books/garden").text
    assert "Similarity warning: close to submitted book shed" in page


def test_create_and_open_a_book(client):
    assert "No books yet" in client.get("/").text
    created = make_book(client)
    assert created.status_code == 303 and created.headers["location"] == "/books/garden"
    assert "Garden Word Search" in client.get("/books/garden").text
    assert "Garden Word Search" in client.get("/").text


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"slug": "../evil"}, "lowercase letters"),
        ({"slug": "Bad Slug"}, "lowercase letters"),
        ({"title": " "}, "all needed"),
        ({"puzzles": "many"}, "whole numbers"),
        ({"seed": "99999999999999999999"}, "seed must be between"),
        ({"size": "3"}, "at least 4 cells"),
    ],
)
def test_bad_new_book_is_shown_not_saved(client, overrides, message):
    response = make_book(client, **overrides)
    assert response.status_code == 200 and message in response.text
    assert "No books yet" in client.get("/").text


def test_duplicate_slug_is_refused(client):
    make_book(client)
    assert "already exists" in make_book(client).text


def test_unknown_book_and_odd_slug_are_404(client):
    assert client.get("/books/nothing").status_code == 404
    assert client.get("/books/..%2Fetc").status_code == 404


def test_prompt_then_paste_saves_with_a_chatbot_origin(client):
    make_book(client)
    page = paste(client, "prompt", "")
    assert "Fruit" in page.text and "data-copy" in page.text
    checked = paste(client, "check", reply("valid"))
    assert "would be saved" in checked.text and "Nothing saved yet" in checked.text
    saved = paste(client, "save", reply("valid"))
    assert "Saved: Fruit, Vegetables" in saved.text
    assert "model reply: Bot" in saved.text and "YES, AI-generated" in saved.text


def test_a_bad_list_shows_its_error_and_a_follow_up(client):
    make_book(client)
    page = paste(client, "save", reply("off_spec"))
    assert "Fruit</strong> was not saved" in page.text and "Saved: Vegetables" in page.text
    assert 'id="follow-up-text"' in page.text
    # The next paste is pre-filled to answer the follow-up prompt only.
    assert ">Fruit</textarea>" in page.text


def test_a_sub_theme_already_saved_gets_no_follow_up(client):
    make_book(client)
    paste(client, "save", reply("valid"))
    page = paste(client, "save", reply("valid")).text
    assert "already saved" in page and 'id="follow-up-text"' not in page


def test_a_grid_that_cannot_hold_its_words_is_shown_not_a_500(client):
    make_book(client, size="4")
    crowded = ", ".join(letter * 4 for letter in "ABCDEFGHIJKLMNO")
    client.post("/books/garden/typed", data={"subtheme": "Crowded", "words": crowded})
    response = client.post("/books/garden/build")
    assert response.status_code == 200 and "Could not place" in response.text


def test_every_response_refuses_to_be_framed(client):
    for response in (client.get("/"), client.post("/books", data={}, headers={"origin": "x"})):
        assert response.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert response.headers["x-content-type-options"] == "nosniff"


def test_a_broken_reply_is_rejected_and_kept_in_the_box(client):
    make_book(client)
    raw = reply("truncated")
    page = paste(client, "save", raw)
    assert "Nothing saved yet" in page.text and 'class="error"' in page.text
    assert str(escape(raw.strip()[:30])) in page.text  # autoescaped, still there


def test_human_only_book_takes_no_prompt_or_reply(client):
    make_book(client, human_only="1")
    page = client.get("/books/garden").text
    assert "no model reply is taken" in page and 'id="content-form"' not in page
    assert "human-only" in paste(client, "save", reply("valid")).text
    assert "Nothing saved yet" in client.get("/books/garden").text


def test_typed_list_is_human_and_can_be_edited(client):
    make_book(client)
    words = (
        "ROSE, TULIP, DAISY, LILY, ORCHID, PEONY, IRIS, POPPY, "
        "ASTER, LILAC, PANSY, VIOLET, DAHLIA, CLOVER, FERN"
    )
    page = client.post("/books/garden/typed", data={"subtheme": "Flowers", "words": words}).text
    assert "typed by hand" in page and "Saved list: Flowers" in page
    bad = client.post("/books/garden/typed", data={"subtheme": "Short", "words": "CAT"}).text
    assert 'role="alert"' in bad and ">CAT</textarea>" in bad
    edited = client.post(
        "/books/garden/lists/1", data={"words": words.replace("FERN", "MARIGOLD")}
    ).text
    assert "Updated." in edited and "MARIGOLD" in edited
    assert client.post("/books/garden/lists/9", data={"words": "X"}).status_code == 404


def test_build_and_export_then_download(client, tmp_path):
    make_book(client)
    assert "has no saved word lists" in client.post("/books/garden/build").text
    paste(client, "save", reply("valid"))
    assert "8 pages, 2 puzzles" in client.post("/books/garden/build").text
    assert len(PdfReader(tmp_path / "out" / "garden" / "interior.pdf").pages) == 8

    form = client.get("/books/garden").text
    assert 'value="edge:story"' in form and 'value="reportlab:band"' in form
    assert 'value="edge:full"' not in form  # it needs a design folder
    assert 'value="design"' not in form  # no designs/garden folder, so no design choice
    fields = {
        "cover": "reportlab:band",
        "palette": "navy",
        "keyword": "Garden",
        "related": "Plants\nFlowers",
    }
    page = client.post("/books/garden/export", data=fields).text
    assert "Exported." in page
    for name in ("interior.pdf", "cover.pdf", "listing.md", "disclosure.md", "book.json"):
        assert f"/books/garden/files/{name}" in page
    download = client.get("/books/garden/files/listing.md")
    assert download.status_code == 200 and "Garden" in download.text

    # The upload checklist: two files to upload, copy boxes, the disclosure, and files to keep.
    upload = page.split('id="upload"')[1]
    assert "Upload paperback manuscript" in upload and "Upload your cover file" in upload
    listing_title = (tmp_path / "out" / "garden" / "listing.md").read_text("utf-8").splitlines()[0]
    assert 'id="kdp-step-2"' in upload and listing_title[2:] in upload  # "# Title" heading
    assert 'id="kdp-step-18"' in upload
    assert "<strong>text</strong>: Yes" in upload
    assert upload.index("provenance.json") > upload.index("do not upload")
    # Pages are stateless, so a reload has no listing to copy and points to listing.md instead.
    assert 'id="kdp-step-2"' not in client.get("/books/garden").text
    assert "Export again to get copy buttons" in client.get("/books/garden").text

    bad = client.post("/books/garden/export", data={**fields, "keyword": "Fishing"}).text
    assert "does not contain the keyword" in bad
    # Only the listed covers are accepted; "design" is not one when the folder does not exist.
    for value in ("design", "reportlab:../../x", "nonsense"):
        assert (
            "Pick a cover."
            in client.post("/books/garden/export", data={**fields, "cover": value}).text
        )


def test_only_the_six_export_files_can_be_downloaded(client, tmp_path):
    make_book(client)
    (tmp_path / "out" / "garden").mkdir(parents=True)
    (tmp_path / "out" / "garden" / "secret.txt").write_text("x")
    assert client.get("/books/garden/files/secret.txt").status_code == 404
    assert client.get("/books/garden/files/book.json").status_code == 404  # not exported yet


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": "http://evil.example"},
        {"origin": "null"},
        {"origin": BASE, "sec-fetch-site": "cross-site"},
    ],
)
def test_foreign_posts_are_refused_and_change_nothing(client, headers):
    response = client.post("/books", data=NEW_BOOK, headers=headers)
    assert response.status_code == 403
    assert "No books yet" in client.get("/").text


def test_a_wrong_host_is_refused_even_for_reads(client):
    assert client.get("/", headers={"host": "evil.example"}).status_code == 400


def test_size_gauge_and_change(client):
    make_book(client, puzzles="60")
    page = client.get("/books/garden").text
    assert "0 of 60 lists saved, 60 missing" in page and "80 pages" in page
    paste(client, "save", reply("valid"))
    assert "2 of 60 lists saved, 58 missing" in client.get("/books/garden").text
    client.post("/books/garden/size", data={"puzzles": "20"})
    assert "30 pages" in client.get("/books/garden").text
    assert "already saved" in client.post("/books/garden/size", data={"puzzles": "1"}).text
    assert "whole number" in client.post("/books/garden/size", data={"puzzles": "x"}).text


def test_slug_suggestion_and_reserved_book_url(client):
    assert (
        client.get("/slug", params={"title": "Camping Word Search!"}).text == "camping_word_search"
    )
    assert 'data-slug-url="/slug"' in client.get("/").text and "Advanced" in client.get("/").text
    assert client.get("/books/nul").status_code == 404


def test_chatbot_name_is_prefilled_and_build_links_the_pdf(client, tmp_path):
    make_book(client)
    assert 'name="chatbot" value=""' in client.get("/books/garden").text
    paste(client, "save", reply("valid"))
    make_book(client, slug="second")
    assert 'name="chatbot" value="Bot"' in client.get("/books/second").text
    built = client.post("/books/garden/build").text
    assert "/books/garden/files/interior.pdf" in built and "Open interior.pdf" in built
    pdf = client.get("/books/garden/files/interior.pdf")
    assert pdf.headers["content-disposition"].startswith("inline")


NAMES = Path(__file__).parent / "fixtures" / "names" / "valid.txt"


def names_post(client, action, **fields):
    data = {"count": "4", "reply": NAMES.read_text(encoding="utf-8"), "chatbot": "Bot", **fields}
    return client.post(f"/books/garden/subthemes/{action}", data=data)


def test_subtheme_names_prompt_check_save_and_hand_to_the_words_prompt(client):
    make_book(client)
    assert "Theme: Garden" in names_post(client, "prompt").text
    checked = names_post(client, "check").text
    assert "Tent Gear" in checked and "would be kept" in checked
    saved = names_post(client, "save", names="Tent Gear\nNight Sky").text
    assert "Stored 2 names" in saved and "Stored names with no list yet (2)" in saved
    assert "Tent Gear\nNight Sky" in names_post(client, "use").text
    assert (
        "already used" in names_post(client, "check").text
    )  # stored names are not suggested twice


def test_names_count_defaults_to_the_names_still_needed(client):
    make_book(client, puzzles="60")
    assert (
        'name="count" type="number" min="1" max="100" value="60"'
        in client.get("/books/garden").text
    )
    names_post(client, "save", names="Tent Gear\nNight Sky")
    assert 'value="58"' in client.get("/books/garden").text


def test_bad_names_are_shown_and_not_stored_and_odd_actions_are_404(client):
    make_book(client)
    refused = names_post(client, "save", names="Lego Sets")
    assert "trademark" in refused.text and "Stored names" not in refused.text
    assert "must be a whole number" in names_post(client, "prompt", count="x").text
    assert "must be a whole number" in names_post(client, "prompt", count="²").text
    assert names_post(client, "delete").status_code == 404


def test_check_keeps_names_the_owner_already_typed(client):
    make_book(client)
    kept = names_post(client, "check", names="My Own Name").text
    assert "My Own Name" in kept and "Tent Gear</textarea>" not in kept


def test_human_only_book_hides_the_names_door_and_refuses_it(client):
    make_book(client, human_only="on")
    assert 'id="names-door"' not in client.get("/books/garden").text
    assert "human-only" in names_post(client, "prompt").text
