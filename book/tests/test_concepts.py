"""The concept handoff: a strict reply, one file per concept, and the gate on new-book."""

import json
from datetime import date

import pytest

from puzzlebook import cli
from puzzlebook.config import load_config
from puzzlebook.content import check_concept_reply, research_concept_prompt, save_concept_reply
from puzzlebook.research.concepts import find_concept, set_status, stored_concepts

RULES = load_config().content
TODAY = date(2026, 12, 16)


def _concept(**changes) -> dict:
    value = {
        "schema_version": 1,
        "id": "night-train",
        "title": "Night Train Word Search",
        "niche": "train mystery",
        "findings": [
            {
                "statement": "Case books sell beside plain ones.",
                "label": "observed",
                "url": "https://example.com/chart",
                "accessed": "2026-12-15",
            },
            {
                "statement": "Seniors may like it.",
                "label": "hypothesis",
                "url": None,
                "accessed": None,
            },
        ],
        "audience": "adults",
        "selling_point": "one crime per chapter",
        "mystery_direction": "a theft on a sleeper train",
        "patterns": ["a case file frame"],
        "puzzle_formats": ["word search"],
        "visual_direction": "flat art",
        "book_format": "6 x 9, 100 pages",
        "video_format": "one case file video",
        "differentiation": "the clues come from the grids",
        "feasibility": "art is the slow part",
        "risks": ["crowded niche"],
        "open_questions": [],
    }
    return value | changes


def _reply(**changes) -> str:
    return f"```json\n{json.dumps(_concept(**changes))}\n```"


def _problems(folder, **changes) -> str:
    return " | ".join(check_concept_reply(_reply(**changes), folder, RULES, [], TODAY)[1])


def _save(folder, **changes):
    return save_concept_reply(folder, _reply(**changes), "claude.ai (test)", "", RULES, [], TODAY)


def test_the_prompt_names_every_key_and_refuses_an_owner_detail():
    text = research_concept_prompt("train mystery", RULES).text
    for key in _concept():
        assert f'"{key}"' in text
    with pytest.raises(ValueError, match="owner detail"):
        research_concept_prompt("write to someone@example.com", RULES)


def test_a_good_reply_is_saved_as_proposed(tmp_path):
    path = _save(tmp_path)
    assert path.name == "night-train.json"
    record = find_concept(tmp_path, "night-train")
    assert (record.status, record.book_slug, record.writer) == (
        "proposed",
        None,
        "claude.ai (test)",
    )


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"status": "approved"}, "status"),
        ({"id": "../escape"}, "id"),
        ({"findings": []}, "findings"),
        (
            {"findings": [{"statement": "x", "label": "observed", "url": None, "accessed": None}]},
            "needs a url",
        ),
        (
            {
                "findings": [
                    {
                        "statement": "x",
                        "label": "hypothesis",
                        "url": "https://e.com",
                        "accessed": None,
                    }
                ]
            },
            "both url and accessed",
        ),
        (
            {"findings": [{"statement": "x", "label": "proven", "url": None, "accessed": None}]},
            "label",
        ),
    ],
)
def test_a_bad_reply_is_refused(tmp_path, changes, problem):
    assert problem in _problems(tmp_path, **changes)


def test_a_duplicate_id_or_title_is_refused(tmp_path):
    _save(tmp_path)
    assert "already stored" in _problems(tmp_path)
    assert "already has the title" in _problems(
        tmp_path, id="other", title="night  train word SEARCH"
    )
    with pytest.raises(ValueError):
        _save(tmp_path)


def test_status_moves_only_forward(tmp_path):
    _save(tmp_path)
    with pytest.raises(ValueError, match="not published"):
        set_status(tmp_path, "night-train", "published")
    assert set_status(tmp_path, "night-train", "approved").status == "approved"
    assert set_status(tmp_path, "night-train", "dropped").status == "dropped"
    with pytest.raises(ValueError, match="nothing"):
        set_status(tmp_path, "night-train", "approved")


def test_only_the_owners_terminal_approves(tmp_path, capsys):
    _save(tmp_path / "concepts")
    args = ["--db", str(tmp_path / "t.db"), "research", "concept", "--folder", str(tmp_path)]
    assert cli.main([*args, "--id", "night-train", "--status", "approved"]) != 0
    assert "interactive terminal" in capsys.readouterr().err
    assert stored_concepts(tmp_path / "concepts")[0].status == "proposed"


def _new_book(db, *extra):
    args = ["--db", str(db), "new-book", "--slug", "train", "--title", "Night Train"]
    return cli.main([*args, "--author", "A", "--theme", "Train", "--seed", "1", *extra])


def test_a_book_in_the_owners_database_starts_only_from_an_approved_concept(
    tmp_path, monkeypatch, capsys
):
    # Treat the scratch database as the owner's, and keep the concepts in a scratch folder.
    monkeypatch.setattr(cli, "_is_own_database", lambda path, config: True)
    monkeypatch.setattr(cli, "DEFAULT_CONFIG_PATH", tmp_path / "config.toml")
    monkeypatch.setattr(cli, "load_config", lambda *args: load_config())
    monkeypatch.setattr(cli, "load_screens", lambda *args: [])
    folder = tmp_path / "research" / "concepts"
    _save(folder)
    db = tmp_path / "t.db"
    assert _new_book(db) != 0
    assert _new_book(db, "--concept", "night-train") != 0
    assert "only an approved one" in capsys.readouterr().err
    set_status(folder, "night-train", "approved")
    assert _new_book(db, "--concept", "night-train") == 0
    record = find_concept(folder, "night-train")
    assert (record.status, record.book_slug) == ("in production", "train")
