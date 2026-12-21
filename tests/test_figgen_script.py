"""figgen Phase 7: story characters to specs, through a prompt and a checked reply."""

import copy
import datetime
import json
import tomllib
from pathlib import Path

import pytest
from figgen.script_prompt import (
    Character,
    ReplyError,
    ingest_reply,
    read_characters,
    render_prompt,
    slug,
    spec_toml,
    write_specs,
)
from figgen.spec import load_spec, parse_spec

SPEC_DIR = Path(__file__).resolve().parents[1] / "scripts" / "figgen" / "specs"
STORY = {
    "title": "A test story",
    "setting": "A small harbour bakery, the morning of a pie fair.",
    "suspects": [
        {
            "name": "Delia Trowbridge",
            "trait": "A rival baker who has lost the pie fair three years running.",
        },
        {"name": "Oscar Fennick", "trait": "A cheerful fisherman with a brass-buttoned coat."},
    ],
}


def _item(character: Character, source: str) -> dict:
    data = tomllib.loads((SPEC_DIR / f"{source}.toml").read_text(encoding="utf-8"))
    data["id"] = slug(character.name)
    return {"name": character.name, "basis": f"“{character.trait}”", "spec": data}


def _reply(characters) -> list[dict]:
    return [_item(characters[0], "delia-trowbridge"), _item(characters[1], "sample-jacket")]


def test_the_characters_come_from_the_story_and_names_must_differ():
    characters = read_characters(STORY)
    assert [character.name for character in characters] == ["Delia Trowbridge", "Oscar Fennick"]
    twin = copy.deepcopy(STORY)
    twin["suspects"][1]["name"] = "delia  trowbridge"
    with pytest.raises(ReplyError, match="same name"):
        read_characters(twin)
    with pytest.raises(ReplyError, match="suspects"):
        read_characters({"title": "x"})
    with pytest.raises(ReplyError, match="exactly"):
        read_characters({"suspects": [{"name": "A", "trait": "b", "extra": 1}]})


def test_the_prompt_has_the_text_the_vocabulary_and_nothing_personal():
    prompt = render_prompt(read_characters(STORY), STORY["setting"])
    for needed in (
        "Delia Trowbridge",
        "brass-buttoned coat",
        "pie fair",
        "curly_long",
        "dress",
        "gloves",
        "#RRGGBB",
    ):
        assert needed in prompt
    assert "bare JSON" in prompt and "no code fence" in prompt
    assert "@" not in prompt  # no email or handle: the prompt holds the story and the rules only


def test_a_good_reply_is_accepted_and_every_spec_is_checked():
    characters = read_characters(STORY)
    drafted = ingest_reply(json.dumps(_reply(characters)), characters)
    assert [item.spec.id for item in drafted] == ["delia-trowbridge", "oscar-fennick"]
    assert drafted[0].spec.hair_style == "bun"


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (lambda reply: reply[0]["spec"].update(hair_style="mohawk"), "hair_style"),
        (lambda reply: reply[0]["spec"].update(surprise=1), "unknown spec keys"),
        (lambda reply: reply[0]["spec"].update(id="../evil"), "spec id must be"),
        (lambda reply: reply[0].update(basis="  "), "basis"),
        (lambda reply: reply[0].update(extra=1), "keys must be"),
        (lambda reply: reply[1].update(name="Someone Else"), "in order"),
        (lambda reply: reply.pop(), "in order"),
        (lambda reply: reply[0]["spec"]["palette"].update(skin="red"), "palette.skin"),
        (lambda reply: reply[0]["spec"].update(features=["gloves"]), "gloves"),
    ],
)
def test_a_bad_reply_is_refused_with_the_reason_and_never_repaired(mutate, message):
    characters = read_characters(STORY)
    reply = _reply(characters)
    mutate(reply)
    with pytest.raises(ReplyError, match=message):
        ingest_reply(json.dumps(reply), characters)


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("```json\n[]\n```", "code fence"),
        ("not json", "not valid JSON"),
        ('{"name": "x"}', "JSON array"),
    ],
)
def test_a_reply_must_be_bare_json(text, message):
    with pytest.raises(ReplyError, match=message):
        ingest_reply(text, read_characters(STORY))


def test_the_written_toml_round_trips_to_the_same_spec(tmp_path):
    characters = read_characters(STORY)
    drafted = ingest_reply(json.dumps(_reply(characters)), characters)
    paths = write_specs(
        drafted, tmp_path, "pasted chatbot reply", "A test story", datetime.date(2026, 12, 21)
    )
    for item, path in zip(drafted, paths, strict=True):
        assert load_spec(path) == item.spec
        assert parse_spec(tomllib.loads(spec_toml(item))) == item.spec


def test_provenance_is_written_and_a_drafter_is_required(tmp_path):
    characters = read_characters(STORY)
    drafted = ingest_reply(json.dumps(_reply(characters)), characters)
    with pytest.raises(ReplyError, match="who drafted"):
        write_specs(drafted, tmp_path, "  ", "A test story")
    write_specs(drafted, tmp_path, "Claude Code", "A test story", datetime.date(2026, 12, 21))
    record = json.loads((tmp_path / "delia-trowbridge.provenance.json").read_text(encoding="utf-8"))
    assert record["drafted_by"] == "Claude Code" and record["ingested_on"] == "2026-12-21"
    assert "AI-generated" in record["note"] and record["trait"].startswith("A rival baker")


def test_nothing_is_overwritten_and_a_clash_writes_nothing(tmp_path):
    characters = read_characters(STORY)
    drafted = ingest_reply(json.dumps(_reply(characters)), characters)
    (tmp_path / "oscar-fennick.toml").write_text("keep me\n", encoding="utf-8")
    with pytest.raises(ReplyError, match="refusing to overwrite"):
        write_specs(drafted, tmp_path, "Claude Code", "A test story")
    assert (tmp_path / "oscar-fennick.toml").read_text(encoding="utf-8") == "keep me\n"
    assert not (tmp_path / "delia-trowbridge.toml").exists()  # all or nothing


def test_the_command_line_refuses_a_bad_reply_and_writes_a_good_one(tmp_path):
    import figgen_from_script

    story = tmp_path / "story.json"
    story.write_text(json.dumps(STORY), encoding="utf-8")
    reply = tmp_path / "reply.json"
    reply.write_text("```[]```", encoding="utf-8")
    out = tmp_path / "specs"
    argv = [
        "x",
        "ingest",
        "--story",
        str(story),
        "--reply",
        str(reply),
        "--drafted-by",
        "t",
        "--out-dir",
        str(out),
    ]
    import sys

    sys.argv = argv
    assert figgen_from_script.main() == 1 and not out.exists()
    reply.write_text(json.dumps(_reply(read_characters(STORY))), encoding="utf-8")
    assert figgen_from_script.main() == 0
    assert sorted(path.name for path in out.glob("*.toml")) == [
        "delia-trowbridge.toml",
        "oscar-fennick.toml",
    ]
