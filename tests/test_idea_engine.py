"""Research in claude.ai and the niche pair engine (ADR 0039)."""

import json
import re
from datetime import date
from pathlib import Path

import pytest
from briefs import brief_json

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.content import (
    HumanOnlyBook,
    check_snapshot_reply,
    check_themes_reply,
    load_screens,
    research_brief_prompt,
    research_snapshot_prompt,
    research_themes_prompt,
    save_themes_reply,
)
from puzzlebook.core.models import Book
from puzzlebook.research import (
    BookSignal,
    Snapshot,
    Theme,
    collect_themes,
    draw_pairs,
    stored_theme_files,
)

ROOT = Path(__file__).resolve().parent.parent
CONFIG = load_config()
RULES, RESEARCH = CONFIG.content, CONFIG.research
SCREENS = load_screens(ROOT, RULES)
TODAY = date(2026, 12, 7)
NAMES = ["dog", "ghost", "dragon", "harbor", "journal", "school", "pirate", "quiz show"]


def book(**fields) -> Book:
    values = {"slug": "g", "title": "T", "author": "Pat Example", "theme": "lighthouse keepers"}
    return Book(**{**values, **fields}, seed=1, page_count=24)


def themes_reply(entries=None, **overrides) -> str:
    if entries is None:
        entries = [entry(name, position) for position, name in enumerate(NAMES, 1)]
    data = {"schema_version": 1, "captured": "2026-12-04", "themes": entries, **overrides}
    return json.dumps(data)


def entry(theme="dog", position=1, **overrides) -> dict:
    values = {"theme": theme, "chart": "best_sellers", "category": "Books", "position": position}
    return {**values, **overrides}


def themes(*names: str) -> list[Theme]:
    return [Theme(name, "BS 1 Books (2026-12-04)") for name in names]


# --- Prompts ---


def test_the_brief_prompt_holds_the_theme_and_limits_and_no_owner_detail():
    rules = RULES.model_copy(update={"research_forbidden_terms": ["owner@example.org"]})
    text = research_brief_prompt(book(), rules).text
    assert "lighthouse keepers" in text and str(rules.research_min_vocabulary) in text
    assert "Pat" not in text and "owner@example.org" not in text and "$" not in text


def test_a_human_only_book_gets_no_brief_prompt():
    with pytest.raises(HumanOnlyBook):
        research_brief_prompt(book(human_only=True), RULES)


def test_the_snapshot_prompt_names_every_field_and_its_example_passes_the_import():
    text = research_snapshot_prompt('cozy "mystery" search', RESEARCH).text
    for name in [*Snapshot.model_fields, *BookSignal.model_fields]:
        assert name in text
    example = re.search(r"```json\n(.*?)```", text, re.DOTALL).group(1)
    reply = "Here it is:\n```json\n" + example.replace("YYYY-MM-DD", "2026-12-04") + "```"
    snapshot, problems = check_snapshot_reply(reply, RULES, RESEARCH, TODAY)
    assert problems == [] and snapshot.keyword == 'cozy "mystery" search'


def test_the_themes_prompt_is_the_same_every_time_so_its_hash_holds():
    first, second = (research_themes_prompt(RULES, RESEARCH) for _ in range(2))
    assert first == second and str(RESEARCH.max_theme_entries) in first.text


# --- Themes reply ---


def check(raw: str) -> list[str]:
    return check_themes_reply(raw, RULES, RESEARCH, SCREENS, TODAY)[1]


def test_a_fenced_themes_reply_passes():
    assert check(f"Sure.\n```json\n{themes_reply()}\n```") == []


@pytest.mark.parametrize(
    "raw, word",
    [
        ("no json here", "no JSON"),
        (themes_reply([entry(title="A Book")]), "title"),  # no field can hold a book's title
        (themes_reply([entry("the dog who solved a case")]), "more than 3 words"),
        (themes_reply([entry("lego castle")]), "lego"),
        (themes_reply([entry(position=0)]), "position"),
        (themes_reply([entry(position="2")]), "position"),
        (themes_reply([entry(chart="most_loved")]), "chart"),
        (themes_reply([entry(category="Books | Kids")]), "category"),
        (themes_reply([entry(), entry()]), "twice"),
        (themes_reply([]), "theme entries"),
        (themes_reply(captured="2027-01-01"), "future"),
        (themes_reply(captured="last week"), "captured"),
        (themes_reply(captured="20261101"), "captured"),
        (themes_reply([entry(category="Lego Friends")]), "category word"),
    ],
)
def test_a_bad_themes_reply_is_refused(raw, word):
    problems = check(raw)
    assert problems and word.lower() in " ".join(problems).lower()


def test_a_saved_file_keeps_no_raw_reply_and_the_same_reply_is_refused_twice(tmp_path):
    raw = f"The top book is The Secret Title.\n```json\n{themes_reply()}\n```"
    path, count = save_themes_reply(tmp_path, raw, "claude.ai", RULES, RESEARCH, SCREENS, TODAY)
    assert count == len(NAMES) and "Secret Title" not in path.read_text(encoding="utf-8")
    assert stored_theme_files(tmp_path)[0].writer == "claude.ai"
    with pytest.raises(ValueError, match="already stored"):
        save_themes_reply(tmp_path, raw, "claude.ai", RULES, RESEARCH, SCREENS, TODAY)


def test_a_theme_file_edited_to_hold_a_title_is_refused(tmp_path):
    path, _ = save_themes_reply(
        tmp_path, themes_reply(), "claude.ai", RULES, RESEARCH, SCREENS, TODAY
    )
    data = json.loads(path.read_text(encoding="utf-8"))
    data["themes"][0]["title"] = "A Book"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="no longer passes"):
        stored_theme_files(tmp_path)


def test_a_theme_keeps_the_positions_of_its_newest_capture(tmp_path):
    for raw in (
        themes_reply([entry("Dog", 9)], captured="2026-11-01"),
        themes_reply([entry("dog", 2), entry("dog", 5, chart="new_releases")]),
    ):
        save_themes_reply(tmp_path, raw, "claude.ai", RULES, RESEARCH, SCREENS, TODAY)
    (dog,) = collect_themes(stored_theme_files(tmp_path))
    assert dog == Theme("dog", "BS 2 Books, NR 5 Books (2026-12-04)")


# --- Pairs and the ledger ---


def pair_keys(draw) -> set[frozenset[str]]:
    return {frozenset((first.name, second.name)) for first, second in draw.pairs}


def test_the_same_input_and_seed_give_the_same_pairs(tmp_path):
    first = draw_pairs(tmp_path / "a.md", themes(*NAMES), 4, 7, "2026-12-07")
    second = draw_pairs(tmp_path / "b.md", themes(*NAMES), 4, 7, "2026-12-07")
    assert first.rows == second.rows and len(first.pairs) == 4
    used = [theme.name for pair in first.pairs for theme in pair]
    assert len(set(used)) == 8  # a theme appears once in a draw


def test_draws_never_repeat_a_pair_until_none_is_left(tmp_path):
    ledger = tmp_path / "pairs.md"
    seen: set[frozenset[str]] = set()
    for _ in range(20):
        draw = draw_pairs(ledger, themes("a", "b", "c", "d"), 2, 7, "2026-12-07")
        assert not pair_keys(draw) & seen
        seen |= pair_keys(draw)
        if not draw.pairs:
            break
    assert len(seen) == 6 and draw.left == 0


def test_a_theme_inside_another_is_not_paired_with_it(tmp_path):
    draw = draw_pairs(tmp_path / "p.md", themes("ghost", "ghost dog"), 1, 1, "2026-12-07")
    assert draw.pairs == []


def test_a_draw_keeps_hand_written_cells_notes_and_line_endings(tmp_path):
    ledger = tmp_path / "pairs.md"
    draw_pairs(ledger, themes(*NAMES), 2, 7, "2026-12-07")
    lines = ledger.read_text(encoding="utf-8").splitlines()
    lines[-1] = lines[-1].removesuffix("|  |  |") + r"| Strong \| funny | 40 results |"
    before = "\r\n".join([*lines, "", "A note under the table.", ""])
    ledger.write_bytes(before.encode())
    draw = draw_pairs(ledger, themes(*NAMES), 2, 8, "2026-12-08")
    after = ledger.read_bytes().decode()
    assert after == before.replace(
        "\r\n\r\nA note", "\r\n" + "\r\n".join(draw.rows) + "\r\n\r\nA note"
    )
    assert draw.rows[0].startswith("| 3 |")


def test_a_pair_written_by_hand_in_either_order_is_not_drawn(tmp_path):
    ledger = tmp_path / "pairs.md"
    draw_pairs(ledger, themes("a", "b"), 1, 1, "2026-12-07")
    ledger.write_text(ledger.read_text(encoding="utf-8").replace("a + b", "B + A"), "utf-8")
    assert draw_pairs(ledger, themes("a", "b"), 1, 2, "2026-12-07").pairs == []


@pytest.mark.parametrize(
    "damage",
    [
        lambda text: text.replace("a + b", "a and b"),
        lambda text: text.replace("|  |  |", "| has | a bar |  |"),
        lambda text: text.replace("| Verdict |", "| Opinion |"),
        lambda text: text + "\n| 9 | c + d | x | y |  |  |\n",
    ],
)
def test_a_ledger_that_cannot_be_read_is_refused_and_left_alone(tmp_path, damage):
    ledger = tmp_path / "pairs.md"
    draw_pairs(ledger, themes("a", "b"), 1, 1, "2026-12-07")
    ledger.write_text(damage(ledger.read_text(encoding="utf-8")), encoding="utf-8")
    before = ledger.read_bytes()
    with pytest.raises(ValueError, match="ledger"):
        draw_pairs(ledger, themes("a", "b", "c", "d"), 1, 2, "2026-12-07")
    assert ledger.read_bytes() == before


def test_a_tidied_table_and_a_hyphen_spelling_are_still_understood(tmp_path):
    ledger = tmp_path / "pairs.md"
    draw_pairs(ledger, themes("boarding school", "ghost"), 1, 1, "2026-12-07")
    tidied = ledger.read_text(encoding="utf-8").replace("|---|---|", "| :--- | --- |", 1)
    ledger.write_text(tidied, encoding="utf-8")
    again = themes("boarding-school", "ghost", "boarding school")
    assert draw_pairs(ledger, again, 3, 2, "2026-12-07").pairs == []


def test_a_snapshot_reply_with_a_repeated_key_is_refused():
    raw = '{"keyword": "a", "result_count": 748, "result_count": null}'
    assert check_snapshot_reply(raw, RULES, RESEARCH, TODAY) == (
        None,
        ["the JSON has the same key twice"],
    )


# --- CLI ---


def test_cli_goes_from_themes_to_pairs_and_from_brief_prompt_to_word_prompt(tmp_path, capsys):
    database = ["--db", str(tmp_path / "s.db")]
    folder = ["--folder", str(tmp_path / "research")]
    reply = tmp_path / "themes.txt"
    reply.write_text(themes_reply(), encoding="utf-8")
    assert main([*database, "research", "pairs", *folder]) == 1  # no themes yet
    save = [*database, "research", "themes", "--file", str(reply), *folder]
    assert main([*save, "--check"]) == 0 and not (tmp_path / "research").exists()
    assert main([*save, "--chatbot", "claude.ai"]) == 0
    assert main([*database, "research", "pairs", "--seed", "3", *folder]) == 0
    assert "Added 4 pairs" in capsys.readouterr().out

    book_args = ["--book", "g"]
    new = ["new-book", "--slug", "g", "--title", "T", "--author", "Pat Example"]
    assert main([*database, *new, "--theme", "garden", "--seed", "1", "--puzzles", "4"]) == 0
    capsys.readouterr()
    assert main([*database, "research", "prompt", "brief", *book_args]) == 0
    assert capsys.readouterr().out.startswith("Search the web")
    brief = tmp_path / "brief.txt"
    brief.write_text(f"```json\n{brief_json()}\n```", encoding="utf-8")
    saved = ["research-brief", *book_args, "--file", str(brief), "--chatbot", "claude.ai"]
    assert main([*database, *saved]) == 0
    assert main([*database, "prompt", *book_args, "--subtheme", "Tools"]) == 0
    assert "trowel" in capsys.readouterr().out
