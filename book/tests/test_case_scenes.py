"""Case scenes with the series character (ADR 0029): the pack, the `scene` reply, the build."""

import json
import shutil
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from sqlmodel import Session, select
from story_fixtures import eras_mystery_reply, make_book, narrative_finale_reply, write_reply
from test_interior_art import _export_cruise
from test_narrative_pages import WIDEST, narrative_shape
from test_story_pages import CONFIG, RULES, SOLUTIONS

from puzzlebook.cli import main
from puzzlebook.compliance import book_disclosure, book_events
from puzzlebook.content import (
    HumanOnlyBook,
    case_prompt,
    case_scene_jobs,
    case_scene_prompt,
    save_case_scene_reply,
    saved_case_scenes,
    saved_cases,
    saved_illustrations,
)
from puzzlebook.content.llm import PROMPT_DIR
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import page_geometry
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.core.pdf import register_fonts
from puzzlebook.core.scene.svg_art import parse_art
from puzzlebook.core.story_pages import (
    SCENE_MAX_HEIGHT_PT,
    SCENE_MAX_WIDTH_PT,
    SCENE_MIN_WIDTH_PT,
    draw_opening,
)
from puzzlebook.design import (
    DesignError,
    character,
    interior_art,
    load_character,
    load_interior_art,
)
from puzzlebook.stage import EXPORT_CURRENT, EXPORT_STALE, book_stage
from puzzlebook.story import load_pack

TOTAL = 20
WRITER = "Claude Code (test)"
PACK = "eras.v2"
SLEUTH = "auburn-curls"
DESCRIPTION = load_character(SLEUTH).spec.description


def _book_db(tmp_path: Path, pack: str = PACK, finale: dict | None = None) -> Path:
    """A two-mystery book on `pack`, every case saved."""
    database = make_book(tmp_path)
    replies = {
        "finale": finale or narrative_finale_reply(),
        "1": eras_mystery_reply(),
        "2": eras_mystery_reply("Rome", 5),
    }
    assert main(["--db", str(database), "set-story", "--book", "cruise", "--pack", pack]) == 0
    for part, reply in replies.items():
        path = write_reply(tmp_path, f"reply{part}.json", reply)
        save = ["save-cases", "--book", "cruise", "--chatbot", WRITER, "--part", part]
        assert main(["--db", str(database), *save, "--file", str(path)]) == 0
    return database


@pytest.fixture
def session(tmp_path):
    engine = open_db(_book_db(tmp_path))
    with Session(engine) as session:
        yield session
    engine.dispose()


def _book(session: Session) -> Book:
    return session.exec(select(Book).where(Book.slug == "cruise")).one()


def reply(*entries: tuple[int, str]) -> str:
    return json.dumps({"scenes": [{"case": case, "description": text} for case, text in entries]})


FIRST = "She stands beside a tall stone gate and two wall torches."
SECOND = "She sits at a wide wooden desk next to an oil lamp."
GOOD = reply((1, FIRST), (2, SECOND))


def _save(session: Session, raw: str):
    return save_case_scene_reply(session, _book(session), raw, WRITER, TOTAL, RULES)


# --- The pack and its case prompts ---


def test_the_new_pack_is_the_old_one_plus_the_character():
    old, new = load_pack("eras.v1").pack, load_pack(PACK).pack
    assert new.character == SLEUTH and old.character is None
    assert new.model_dump(exclude={"id", "character"}) == old.model_dump(
        exclude={"id", "character"}
    )


@pytest.mark.parametrize("part", [0, 1])
def test_a_pack_with_a_character_gets_prompts_that_describe_her(tmp_path, part):
    engine = open_db(_book_db(tmp_path))
    with Session(engine) as session:
        prompt = case_prompt(session, _book(session), part, TOTAL)
    engine.dispose()
    name = "finale" if part == 0 else "mystery"
    assert prompt.template_id == f"cases-{name}.v3+voice-style.v1"
    assert DESCRIPTION in prompt.text and "adult woman" in prompt.text


# The templates every earlier pack renders from, as committed before ADR 0029 was built.
OLD_TEMPLATES = ("cases-finale.v1", "cases-finale.v2", "cases-mystery.v1", "cases-mystery.v2")


def test_a_pack_without_a_character_keeps_its_prompts(tmp_path):
    engine = open_db(_book_db(tmp_path, "eras.v1"))
    with Session(engine) as session:
        prompts = [case_prompt(session, _book(session), part, TOTAL) for part in (0, 1)]
    engine.dispose()
    assert [prompt.template_id for prompt in prompts] == [
        "cases-finale.v2+voice-style.v1",
        "cases-mystery.v2+voice-style.v1",
    ]
    assert all(DESCRIPTION not in prompt.text for prompt in prompts)
    for name in OLD_TEMPLATES:
        assert "$character" not in (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8")


def test_a_character_that_fails_its_gate_stops_the_prompts(tmp_path, monkeypatch):
    engine = open_db(_book_db(tmp_path))
    monkeypatch.setattr(character, "CHARACTERS_DIR", tmp_path / "nobody")
    with Session(engine) as session:
        for build in (
            lambda: case_prompt(session, _book(session), 1, TOTAL),
            lambda: case_scene_prompt(session, _book(session), TOTAL),
        ):
            with pytest.raises(DesignError, match="Missing"):
                build()
    engine.dispose()


# --- The `scene` reply ---


def test_the_scene_prompt_holds_the_openings_and_neither_a_solution_nor_an_owner_detail(session):
    book = _book(session)
    prompt = case_scene_prompt(session, book, TOTAL)
    assert prompt.template_id == "scenes.v1"
    for item in saved_cases(session, book.id)[1:]:
        assert (
            f"Case {item.position} ({item.value['port']}): {item.value['opening']}" in prompt.text
        )
        assert item.value["hints"][2] not in prompt.text
    assert book.author not in prompt.text and book.title not in prompt.text


def test_a_good_reply_saves_each_description_with_an_llm_event(session):
    check = _save(session, f"```json\n{GOOD}\n```")
    book = _book(session)
    assert check.errors == [] and check.descriptions == {1: FIRST, 2: SECOND}
    items = saved_case_scenes(session, book.id)
    assert [(item.position, item.category, item.value) for item in items] == [
        (1, "text", {"description": FIRST}),
        (2, "text", {"description": SECOND}),
    ]
    events = [event for event in book_events(session, book.id) if event["item_kind"] == "scene"]
    assert [(event["source"], event["model"], event["template_id"]) for event in events] == [
        ("llm", WRITER, "scenes.v1")
    ] * 2
    assert all(event["prompt"] and event["raw_reply"] for event in events)
    assert "Case scene 1 (first draft: llm)" in book_disclosure(session, book.id)["text"].evidence
    assert saved_illustrations(session, book.id) == [] and len(saved_cases(session, book.id)) == 3


def test_a_correction_is_a_new_item_and_the_latest_counts(session):
    _save(session, GOOD)
    corrected = "She walks along a long stone hall past a row of tall windows."
    check = _save(session, reply((2, corrected)))
    book = _book(session)
    assert check.errors == []
    assert [item.value["description"] for item in saved_case_scenes(session, book.id)] == [
        FIRST,
        corrected,
    ]
    events = [event for event in book_events(session, book.id) if event["item_kind"] == "scene"]
    assert len(events) == 3


def test_a_description_of_240_characters_passes(session):
    longest = "She waits " + "x" * 230
    assert len(longest) == 240
    assert _save(session, reply((1, longest), (2, SECOND))).errors == []


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("no json here", "no JSON object"),
        ('{"scenes": []}', "no entry"),
        (reply((1, FIRST)), "case 2 has no entry"),
        (reply((1, FIRST), (2, SECOND), (3, SECOND)), "case 3 is not a mystery"),
        (reply((1, FIRST), (1, SECOND), (2, SECOND)), "case 1 has more than one entry"),
        (reply((1, FIRST), (2, "  ")), "case 2: description is empty"),
        (reply((1, FIRST), (2, "She waits " + "x" * 231)), "the limit is 240"),
        (reply((1, FIRST), (2, "She waits\nby a door")), "one line of plain text"),
        (reply((1, FIRST), (2, "She waits by a do​or")), "hidden or control character"),
        (reply((1, FIRST), (2, "She waits\u009b31m")), "hidden or control character"),
        (GOOD.replace('"case": 1', '"case": "1"'), "not in the requested shape"),
        (GOOD.replace('"case": 1', '"case": 1, "note": "x"'), "not in the requested shape"),
        (GOOD.replace('"case": 1', '"case": 1, "case": 1'), "duplicate key"),
        (GOOD[:-1] + ', "extra": 1}', "not in the requested shape"),
        (GOOD[:-5], "JSON"),
    ],
)
def test_a_bad_scene_reply_is_refused_and_nothing_is_saved(session, raw, message):
    check = _save(session, raw)
    assert check.descriptions is None
    assert any(message in error for error in check.errors), check.errors
    assert saved_case_scenes(session, _book(session).id) == []


@pytest.mark.parametrize("part", ["culprit", "place", "item"])
def test_a_description_naming_any_part_of_its_solution_is_refused(session, part):
    name = saved_cases(session, _book(session).id)[1].value["solution"][part]
    check = _save(session, reply((1, f"She looks at the {name.upper()} closely."), (2, SECOND)))
    assert check.errors == [f"case 1: description names {name}, which is part of the solution"]


def test_a_human_only_book_gets_no_scene_prompt_and_takes_no_reply(session):
    book = _book(session)
    book.human_only = True
    session.add(book)
    session.commit()
    events = len(session.exec(select(ProvenanceEvent)).all())
    for attempt in (
        lambda: case_scene_prompt(session, _book(session), TOTAL),
        lambda: _save(session, GOOD),
        lambda: case_scene_jobs(session, _book(session), TOTAL, 1, 1),
    ):
        with pytest.raises(HumanOnlyBook):
            attempt()
    assert len(session.exec(select(ProvenanceEvent)).all()) == events


def test_a_pack_without_a_character_takes_no_scenes(tmp_path):
    engine = open_db(_book_db(tmp_path, "eras.v1"))
    with Session(engine) as session:
        with pytest.raises(ValueError, match="names no series character"):
            case_scene_prompt(session, _book(session), TOTAL)
    engine.dispose()


def test_image_jobs_hold_the_style_the_character_and_the_latest_description_only(session):
    with pytest.raises(ValueError, match="No scene description"):
        case_scene_jobs(session, _book(session), TOTAL, 100, 2)
    _save(session, GOOD)
    corrected = "She points down a long empty corridor."
    _save(session, reply((2, corrected)))
    book = _book(session)
    jobs = case_scene_jobs(session, book, TOTAL, 100, 2)
    assert [(job["name"], job["seed"]) for job in jobs] == [
        ("scene_cruise_c1_r1_s100", 100),
        ("scene_cruise_c1_r1_s101", 101),
        ("scene_cruise_c2_r2_s102", 102),
        ("scene_cruise_c2_r2_s103", 103),
    ]
    assert all((job["width"], job["height"]) == (768, 576) for job in jobs)
    assert all(job["references"] == [f"{SLEUTH}_grey.png"] for job in jobs)
    template = (PROMPT_DIR / "scene-image.v1.txt").read_text(encoding="utf-8").strip()
    for job, description in zip(jobs, [FIRST, FIRST, corrected, corrected], strict=True):
        assert job["prompt"] == template.replace("$character", DESCRIPTION).replace(
            "$scene", description
        )
        assert book.author not in job["prompt"] and book.title not in job["prompt"]


def test_the_scene_commands_check_save_list_and_show_in_status(tmp_path, capsys):
    database = _book_db(tmp_path)

    def run(*arguments: str) -> int:
        return main(["--db", str(database), *arguments])

    status = ["status", "--book", "cruise", "--out", str(tmp_path / "out")]
    file = str(write_reply(tmp_path, "scenes.json", GOOD))
    capsys.readouterr()
    assert run(*status) == 0
    assert "scenes: 0 of 2 described, 0 drawn" in capsys.readouterr().out
    assert run("scene-prompt", "--book", "cruise") == 0
    assert "scenes.v1" in capsys.readouterr().err
    assert run("check-scenes", "--book", "cruise", "--file", file) == 0
    assert "Checked: the reply passes" in capsys.readouterr().out
    save = ["save-scenes", "--book", "cruise", "--chatbot", WRITER, "--file", file]
    assert run(*save) == 0
    assert f"Saved: case 1: {FIRST}" in capsys.readouterr().out
    assert run(*status) == 0
    assert "scenes: 2 of 2 described, 0 drawn" in capsys.readouterr().out
    assert run("scene-jobs", "--book", "cruise", "--first-seed", "7", "--seeds", "1") == 0
    assert [job["seed"] for job in json.loads(capsys.readouterr().out)] == [7, 8]
    bad = str(write_reply(tmp_path, "bad.json", reply((9, FIRST))))
    assert run("check-scenes", "--book", "cruise", "--file", bad) == 1


# --- The picture files and the page ---


def _scene_svg(width: int = 768, height: int = 576) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">'
        f'<path d="M0 0 L{width} 0 L{width} {height} L0 {height} Z" fill="#E5E5E5"/></svg>'
    )


LIKENESS = (
    "[asset.likeness]\nchecked_on = 2026-12-05\n"
    'checked_by = "owner"\ncompared_with = "a test record"\nresult = "unlike"\n'
)


def _entry(
    name: str,
    *,
    scope: str = "scene",
    who: str = SLEUTH,
    likeness: str = LIKENESS,
    companion: str = "",
) -> str:
    keys = f'scope = "{scope}"\n' if scope != "object" else ""
    keys += f'character = "{who}"\n' if who else ""
    keys += f'companion = "{companion}"\n' if companion else ""
    return (
        f'[[asset]]\nfile = "{name}.svg"\nsource = "test"\nlicence = "model-traced"\n'
        "commercial_use = true\n"
        f'[[asset.part]]\nname = "{name}"\nmodel = "Test Model"\nmodel_licence = "Apache-2.0"\n'
        f'seed = 1\nprompt = "a scene"\nreference = "{name}.png"\ntracer = "test"\n{keys}'
        f"{likeness}"
    )


def _interior(root: Path, files: dict[str, str], entries: str, slug: str = "cruise") -> Path:
    folder = root.parent / "assets" / "books" / slug / "interior"
    (folder / "reference").mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        (folder / f"{name}.svg").write_text(svg, encoding="utf-8")
        (folder / "reference" / f"{name}.png").write_bytes(name.encode())
    (folder / "LICENCES.toml").write_text(entries, encoding="utf-8")
    return folder


def _load(root: Path, pack: str = PACK):
    return load_interior_art(root, "cruise", pack, set(), root / "art", [1, 2])


def test_claude_may_sign_a_scene_and_the_build_report_says_so(tmp_path):
    signed = LIKENESS.replace('"owner"', '"claude"')
    _interior(tmp_path, {"scene-1": _scene_svg()}, _entry("scene-1", likeness=signed))
    assert "likeness checked by claude" in _load(tmp_path).licences[0]


def test_a_scene_loads_with_its_record_and_hashes_the_character(tmp_path, monkeypatch):
    folder = _interior(tmp_path, {"scene-2": _scene_svg()}, _entry("scene-2"))
    art = _load(tmp_path)
    assert list(art.scenes) == [2] and art.cases == {} and art.missing_cases == (1,)
    assert art.record == {"pack": PACK, "folder": "cruise", "hash": art.art_hash}
    assert "1 case scene(s)" in art.report()[0]
    assert "seed 1, scene" in art.licences[0] and "likeness checked by owner" in art.licences[0]
    (folder / "reference" / "scene-2.png").write_bytes(b"changed")
    changed = _load(tmp_path).art_hash
    assert changed != art.art_hash
    shutil.copytree(character.CHARACTERS_DIR / SLEUTH, tmp_path / "people" / SLEUTH)
    spec = tmp_path / "people" / SLEUTH / "character.toml"
    spec.write_bytes(spec.read_bytes() + b"# redrawn\n")
    monkeypatch.setattr(character, "CHARACTERS_DIR", tmp_path / "people")
    assert _load(tmp_path).art_hash != changed


@pytest.mark.parametrize(
    ("files", "entries", "message"),
    [
        (("scene-1",), _entry("scene-1", likeness=""), "likeness"),
        (("scene-1",), _entry("scene-1", scope="object"), 'scope = "scene"'),
        (("scene-1",), _entry("scene-1", who=""), "character"),
        (("scene-1",), _entry("scene-1", who="somebody-else"), "character"),
        (("scene-1",), _entry("scene-1", scope="composition"), "composition"),
        (("scene-1",), "", "no entry for the art file"),
        (("scene-3",), _entry("scene-3"), "no opening page"),
        (("case-1",), _entry("case-1"), "only scene-<n>.svg"),
        (
            ("case-1", "scene-1"),
            _entry("case-1", scope="object", who="", likeness="") + _entry("scene-1"),
            "both case-1.svg and scene-1.svg",
        ),
    ],
)
def test_a_scene_that_fails_the_gate_stops_the_build(tmp_path, files, entries, message):
    _interior(tmp_path, {name: _scene_svg() for name in files}, entries)
    with pytest.raises(DesignError, match=message):
        _load(tmp_path)


def test_a_scene_must_be_four_by_three(tmp_path):
    _interior(tmp_path, {"scene-1": _scene_svg(768, 768)}, _entry("scene-1"))
    with pytest.raises(DesignError, match="a scene is 4:3"):
        _load(tmp_path)


def test_a_pack_without_a_character_takes_no_scene_file(tmp_path):
    _interior(tmp_path, {"scene-1": _scene_svg()}, _entry("scene-1"))
    with pytest.raises(DesignError, match="names no series character"):
        _load(tmp_path, "eras.v1")


@pytest.mark.parametrize("missing", ["reference/master.png", "LICENCES.toml"])
def test_a_character_folder_that_fails_stops_a_build_with_scenes(tmp_path, monkeypatch, missing):
    shutil.copytree(character.CHARACTERS_DIR / SLEUTH, tmp_path / "people" / SLEUTH)
    (tmp_path / "people" / SLEUTH / missing).unlink()
    monkeypatch.setattr(character, "CHARACTERS_DIR", tmp_path / "people")
    _interior(tmp_path, {"scene-1": _scene_svg()}, _entry("scene-1"))
    with pytest.raises(DesignError, match="Missing"):
        _load(tmp_path)


def test_a_scene_sits_at_its_size_under_the_opening_or_the_page_is_refused():
    register_fonts(CONFIG)
    story = narrative_shape()
    geometry = page_geometry(CONFIG, 7, 100)
    scene = parse_art(_scene_svg())

    def draw(opening: str):
        mystery = story.mysteries[0].model_copy(update={"opening": opening})
        canvas = Canvas(BytesIO(), invariant=1)
        return draw_opening(canvas, geometry, mystery, 1, story.wording, scene=scene)

    text, placed = draw(WIDEST[:400])  # the longest opening a pack allows still leaves room
    assert SCENE_MIN_WIDTH_PT <= placed.width <= SCENE_MAX_WIDTH_PT
    assert placed.height <= SCENE_MAX_HEIGHT_PT
    assert placed.width / placed.height == pytest.approx(4 / 3)
    assert placed.x + placed.width / 2 == pytest.approx(geometry.center_x)
    assert geometry.content.y <= placed.y and placed.y + placed.height < text.y
    _, short = draw("The ship docks.")
    assert short.width == pytest.approx(min(SCENE_MAX_WIDTH_PT, geometry.content.width))
    with pytest.raises(ValueError, match=r"under 3\.5 in"):
        draw((WIDEST * 3)[:1100])  # the text fits, the scene no longer does


def test_export_places_scenes_records_them_and_leaves_the_page_count(tmp_path, monkeypatch):
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "no-pack-art")
    engine = open_db(_book_db(tmp_path))
    out = tmp_path / "out"
    with Session(engine) as session:
        book = _book(session)

        def stage():
            return book_stage(session, book, CONFIG, SOLUTIONS, out, tmp_path)

        _export_cruise(session, book, tmp_path / "plain", tmp_path)
        assert not book_disclosure(session, book.id)["images"].ai_generated
        _export_cruise(session, book, out, tmp_path)
        _interior(tmp_path, {"scene-1": _scene_svg()}, _entry("scene-1"))
        assert stage().export == EXPORT_STALE
        assert "scenes: 0 of 2 described, 1 drawn" in stage().case_pictures
        _export_cruise(session, book, out, tmp_path)
        assert stage().export == EXPORT_CURRENT
        assert book_disclosure(session, book.id)["images"].ai_generated
        events = [
            event for event in book_events(session, book.id) if event["item_kind"] == "interior_art"
        ]
    engine.dispose()
    assert [(event["source"], event["model"]) for event in events] == [("llm", "Test Model")]

    plain = PdfReader(tmp_path / "plain" / "interior.pdf").pages
    drawn = PdfReader(out / "interior.pdf").pages
    assert len(plain) == len(drawn)
    changed = [
        number
        for number, (before, after) in enumerate(zip(plain, drawn, strict=True))
        if before.get_contents().get_data() != after.get_contents().get_data()
    ]
    # Only the first mystery's opening page differs, and the scene is vector.
    assert len(changed) == 1 and "The ship docks" in drawn[changed[0]].extract_text()
    assert not drawn[changed[0]].images


@pytest.fixture
def tmp_path(tmp_path):
    """A scratch book folder. Its parent holds `assets/`, as in the project (ADR 0008)."""
    book = tmp_path / "book"
    book.mkdir()
    return book
