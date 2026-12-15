"""A book companion in case scenes (ADR 0032): the pack, the gate, the prompts and the build."""

import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlmodel import Session
from story_fixtures import outline_finale_reply
from test_case_scenes import (
    FIRST,
    GOOD,
    LIKENESS,
    SECOND,
    SLEUTH,
    TOTAL,
    WRITER,
    _book,
    _book_db,
    _entry,
    _interior,
    reply,
)
from test_case_scenes import _scene_svg as scene_svg
from test_story_pages import RULES

from puzzlebook.compliance import book_events
from puzzlebook.content import (
    HumanOnlyBook,
    case_scene_jobs,
    case_scene_prompt,
    save_case_scene_reply,
    saved_case_scenes,
    saved_cases,
)
from puzzlebook.core.db import open_db
from puzzlebook.design import DesignError, load_character, load_companion, load_interior_art
from puzzlebook.design.design_folder import GREYS, has_cover_design
from puzzlebook.design.interior_art import write_opted_in_root
from puzzlebook.story import StoryPack, load_pack

PACK = "haunted.v1"
DOG = "ghost-dog"
DOG_SENTENCE = "A small ghost dog: a fluffy pale spitz with a curled tail."
ROLE = load_pack(PACK).pack.companion.role


def _svg(colour: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        f'<path d="M0 0 L100 0 L100 100 Z" fill="{colour}"/></svg>'
    )


def _art_entry(name: str, likeness: str = LIKENESS, companion: str = DOG) -> str:
    key = f'companion = "{companion}"\n' if companion else ""
    return (
        f'[[asset]]\nfile = "{name}.svg"\nsource = "test"\nlicence = "model-traced"\n'
        "commercial_use = true\n"
        f'[[asset.part]]\nname = "{name}"\nmodel = "Test Model"\nmodel_licence = "Apache-2.0"\n'
        f'seed = 1\nprompt = "a dog"\nreference = "dog.png"\ntracer = "test"\n{key}'
        f"{likeness}"
    )


def _companion(root: Path, *, entries: str | None = None, companion_id: str = DOG) -> Path:
    folder = root.parent / "assets" / "books" / "cruise" / "companion"
    (folder / "reference").mkdir(parents=True)
    (folder / "reference" / "dog.png").write_bytes(b"our own dog")
    features = json.dumps([f"feature {number}" for number in range(5)])
    (folder / "companion.toml").write_text(
        f'id = "{companion_id}"\ndescription = "{DOG_SENTENCE}"\nfeatures = {features}\n'
        'master_reference = "dog.png"\n'
        f'master_sha256 = "{hashlib.sha256(b"our own dog").hexdigest()}"\n'
        f'[grey_anchors]\n"#E4DCFC" = "{GREYS[3]}"\n[colour_anchors]\n"#CEC6E8" = "#CEC6E8"\n',
        encoding="utf-8",
    )
    (folder / "master.svg").write_text(_svg("#CEC6E8"), encoding="utf-8")
    (folder / "grey.svg").write_text(_svg(GREYS[3]), encoding="utf-8")
    both = _art_entry("master") + _art_entry("grey", likeness="")
    (folder / "LICENCES.toml").write_text(both if entries is None else entries, encoding="utf-8")
    return folder


# --- The pack ---


def test_the_haunted_pack_names_the_character_and_a_companion():
    pack = load_pack(PACK).pack
    assert (pack.character, pack.companion.id) == (SLEUTH, DOG)
    assert pack.outline is not None
    assert load_pack("eras.v3").pack.companion is None


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"character": None, "outline": None}, "companion needs a character"),
        ({"companion": {"id": "Ghost Dog", "role": "a dog"}}, "id"),
        ({"companion": {"id": DOG, "role": "two\nlines"}}, "one line"),
        ({"companion": {"id": DOG, "role": "x" * 201}}, "at most 200"),
    ],
)
def test_a_bad_companion_section_is_refused(change, message):
    data = load_pack(PACK).pack.model_dump() | change
    with pytest.raises(ValidationError, match=message):
        StoryPack.model_validate(data)


# --- The gate ---


def test_a_complete_companion_folder_loads_and_is_no_cover_design(tmp_path):
    folder = _companion(tmp_path)
    companion = load_companion(folder, DOG)
    assert companion.spec.description == DOG_SENTENCE
    assert sorted(companion.art) == ["grey.svg", "master.svg"]
    assert not has_cover_design(folder.parent)


def test_a_missing_companion_folder_is_refused(tmp_path):
    with pytest.raises(DesignError, match="Missing the companion folder"):
        load_companion(tmp_path / "companion", DOG)


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        (_art_entry("master"), "no entry for the art file"),
        (_art_entry("master", likeness="") + _art_entry("grey"), "owner has"),
        (
            _art_entry("master", likeness=LIKENESS.replace('"owner"', '"claude"'))
            + _art_entry("grey"),
            "owner has",
        ),
        (_art_entry("master") + _art_entry("grey", companion=""), "must say"),
        (_art_entry("master") + _art_entry("grey", companion="a-cat"), "must say"),
        (_art_entry("master") + _art_entry("grey") + _art_entry("extra"), "lists other art"),
    ],
)
def test_a_companion_with_a_bad_record_is_refused(tmp_path, entries, message):
    with pytest.raises(DesignError, match=message):
        load_companion(_companion(tmp_path, entries=entries), DOG)


@pytest.mark.parametrize(
    ("breakage", "message"),
    [
        (lambda folder: (folder / "reference" / "dog.png").write_bytes(b"another"), "SHA-256"),
        (lambda folder: (folder / "grey.svg").unlink(), "Missing"),
        (lambda folder: (folder / "notes.txt").write_text("x"), "does not belong"),
    ],
)
def test_a_broken_companion_folder_is_refused(tmp_path, breakage, message):
    folder = _companion(tmp_path)
    breakage(folder)
    with pytest.raises(DesignError, match=message):
        load_companion(folder, DOG)


def test_a_companion_of_another_id_is_refused(tmp_path):
    with pytest.raises(DesignError, match="does not match"):
        load_companion(_companion(tmp_path, companion_id="a-cat"), DOG)


# --- The scene door ---


@pytest.fixture
def session(tmp_path):
    """A two-mystery book on the haunted pack, every case saved."""
    engine = open_db(_book_db(tmp_path, PACK, outline_finale_reply()))
    with Session(engine) as session:
        yield session
    engine.dispose()


def _save(session: Session, root: Path, raw: str):
    return save_case_scene_reply(session, _book(session), raw, WRITER, TOTAL, RULES, root=root)


def test_the_companion_prompt_names_the_dog_and_neither_a_solution_nor_an_owner_detail(
    session, tmp_path
):
    _companion(tmp_path)
    book = _book(session)
    prompt = case_scene_prompt(session, book, TOTAL, tmp_path)
    assert prompt.template_id == "scenes.v2"
    assert DOG_SENTENCE in prompt.text and ROLE in prompt.text and "$" not in prompt.text
    for item in saved_cases(session, book.id)[1:]:
        assert item.value["opening"] in prompt.text
        assert item.value["hints"][2] not in prompt.text
    assert book.author not in prompt.text and book.title not in prompt.text


def test_a_companion_scene_is_saved_as_llm_and_its_jobs_take_two_references(session, tmp_path):
    _companion(tmp_path)
    assert _save(session, tmp_path, GOOD).errors == []
    book = _book(session)
    events = [event for event in book_events(session, book.id) if event["item_kind"] == "scene"]
    assert [(event["source"], event["template_id"]) for event in events] == [
        ("llm", "scenes.v2")
    ] * 2
    jobs = case_scene_jobs(session, book, TOTAL, 100, 1, tmp_path)
    assert [job["references"] for job in jobs] == [
        [f"{SLEUTH}_grey.png", f"cruise_{DOG}_grey.png"]
    ] * 2
    for job, description in zip(jobs, [FIRST, SECOND], strict=True):
        assert load_character(SLEUTH).spec.description in job["prompt"]
        assert DOG_SENTENCE in job["prompt"] and job["prompt"].endswith(description)
        assert "exactly one dog" in job["prompt"].lower() and "$" not in job["prompt"]
        assert book.author not in job["prompt"] and book.title not in job["prompt"]


@pytest.mark.parametrize("raw", [reply((1, FIRST), (2, "She waits " + "x" * 231)), GOOD[:-5]])
def test_a_bad_companion_scene_reply_saves_nothing(session, tmp_path, raw):
    _companion(tmp_path)
    assert _save(session, tmp_path, raw).errors
    assert saved_case_scenes(session, _book(session).id) == []


def test_a_companion_scene_naming_its_solution_is_refused(session, tmp_path):
    _companion(tmp_path)
    name = saved_cases(session, _book(session).id)[1].value["solution"]["item"]
    check = _save(session, tmp_path, reply((1, f"The dog sits by the {name}."), (2, SECOND)))
    assert check.errors == [f"case 1: description names {name}, which is part of the solution"]


def test_no_companion_folder_means_no_scene_prompt(session, tmp_path):
    for root, error, message in (
        (tmp_path, DesignError, "Missing the companion folder"),
        (None, ValueError, "need the project folder"),
    ):
        with pytest.raises(error, match=message):
            case_scene_prompt(session, _book(session), TOTAL, root)


def test_a_human_only_companion_book_takes_no_scene_reply(session, tmp_path):
    _companion(tmp_path)
    book = _book(session)
    book.human_only = True
    session.add(book)
    session.commit()
    with pytest.raises(HumanOnlyBook):
        _save(session, tmp_path, GOOD)


# --- The build ---

SCENE_ENTRY = _entry("scene-1", companion=DOG)


def test_a_companion_scene_loads_and_hashes_the_companion(tmp_path):
    folder = _companion(tmp_path)
    _interior(tmp_path, {"scene-1": scene_svg()}, SCENE_ENTRY)

    def load():
        return load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art", [1, 2])

    first = load()
    assert list(first.scenes) == [1]
    spec = folder / "companion.toml"
    spec.write_bytes(spec.read_bytes() + b"# redrawn\n")
    assert load().art_hash != first.art_hash


@pytest.mark.parametrize(
    ("pack", "entry", "message"),
    [
        (PACK, _entry("scene-1"), f'companion = "{DOG}"'),
        (PACK, SCENE_ENTRY.replace(DOG, "a-cat"), f'companion = "{DOG}"'),
        ("eras.v3", SCENE_ENTRY, "no companion"),
    ],
)
def test_a_scene_must_name_the_companion_of_its_pack(tmp_path, pack, entry, message):
    _companion(tmp_path)
    _interior(tmp_path, {"scene-1": scene_svg()}, entry)
    with pytest.raises(DesignError, match=message):
        load_interior_art(tmp_path, "cruise", pack, set(), tmp_path / "art", [1, 2])


def test_a_companion_pack_build_without_the_companion_folder_stops(tmp_path):
    _interior(tmp_path, {"scene-1": scene_svg()}, SCENE_ENTRY)
    with pytest.raises(DesignError, match="Missing the companion folder"):
        load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art", [1, 2])


def test_a_preview_root_takes_the_companion_with_the_case_art(tmp_path):
    """`preview` builds from a scratch root; without the companion folder its scenes would stop."""
    root, scratch = tmp_path / "live" / "book", tmp_path / "scratch" / "book"
    _companion(root)
    candidates = _interior(tmp_path, {"scene-1": scene_svg()}, SCENE_ENTRY)
    write_opted_in_root(scratch, root, "cruise", candidates)
    art = load_interior_art(scratch, "cruise", PACK, set(), tmp_path / "art", [1, 2])
    assert list(art.scenes) == [1]


@pytest.fixture
def tmp_path(tmp_path):
    """A scratch book folder. Its parent holds `assets/`, as in the project (ADR 0008)."""
    book = tmp_path / "book"
    book.mkdir()
    return book
