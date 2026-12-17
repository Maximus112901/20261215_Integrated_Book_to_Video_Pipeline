"""A cruise book with twenty saved lists and a brief, and replies that pass (ADR 0019).

The facts come from the spike's generator, so a reply is a real mystery with one answer, not a
hand-checked sample. Twenty puzzles make two mysteries plus the finale; ten would round up to a
book with room for 11 lists, which no mystery size divides."""

import json
from pathlib import Path
from random import Random

from briefs import add_brief
from sqlmodel import Session, select

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.books import book_content_spec
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ContentItem
from puzzlebook.puzzles.base import REGISTRY
from tests import story_spike as spike
from tests.demo_words import word_lists

SUSPECTS = ["Purser", "Captain", "Chef", "Pianist", "Steward"]
PLACES = ["Galley", "Library", "Ballroom", "Casino", "Bridge"]
ITEMS = ["Candlestick", "Rope", "Wrench", "Trophy", "Umbrella"]
MISSING_WORDS = [*SUSPECTS, *PLACES]
PHRASE = "THE CAPTAIN HID THE ROPE"  # twenty letters, one per puzzle


def make_book(tmp_path: Path, *extra: str, puzzles: int = 20) -> Path:
    """A book with a brief and its lists saved; returns the database path."""
    database = tmp_path / "t.db"
    new = ["new-book", "--slug", "cruise", "--title", "Cruise Mystery", "--author", "Test Author"]
    args = [*new, "--theme", "Cruise", "--seed", "7", "--puzzles", str(puzzles), *extra]
    assert main(["--db", str(database), *args]) == 0
    engine = open_db(database)
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        add_brief(session, book)
        # A large print book takes fewer words a puzzle (ADR 0035).
        count = book_content_spec(load_config(), book, REGISTRY["wordsearch"].content_spec)
        for number, words in enumerate(word_lists(puzzles), start=1):
            session.add(
                ContentItem(
                    book_id=book.id,
                    position=number,
                    subtheme=f"Camp {number}",
                    subtheme_key=f"camp {number}",
                    value=words[: count.per_puzzle],
                )
            )
        session.commit()
    engine.dispose()
    return database


def mystery_reply(port: str = "Lisbon", seed: int = 4) -> dict:
    """Ten true facts that leave one answer, and the rest of what a mystery needs."""
    mystery = spike.Mystery(SUSPECTS, PLACES, ITEMS)
    rng = Random(seed)
    truth, facts = spike.true_facts(mystery, rng)
    chosen = spike.greedy_clue_set(mystery, truth, facts)
    spare = [fact for fact in facts if fact not in chosen]
    rng.shuffle(spare)
    clues = (chosen + spare)[:10]
    culprit, place, item = truth
    return {
        "port": port,
        # Copies: a test that edits the reply must not edit the next test's board.
        "suspects": list(SUSPECTS),
        "places": list(PLACES),
        "items": list(ITEMS),
        "solution": {"culprit": culprit, "place": place, "item": item},
        "clues": [{"fact": fact[0], "names": list(fact[1:])} for fact in clues],
        "missing_words": list(MISSING_WORDS),
        "hints": [
            "Look at who could not have been in the room.",
            f"The {item} was not where it started.",
            f"The {culprit} did it in the {place} with the {item}.",
        ],
    }


def finale_reply(phrase: str = PHRASE) -> dict:
    return {"phrase": phrase, "confession": "I did it, and I would do it again."}


def narrative_finale_reply(phrase: str = PHRASE) -> dict:
    return finale_reply(phrase) | {
        "detective": "Inspector Rose",
        "prologue": "The liner leaves at dusk, and Inspector Rose has a feeling about the trip.",
        "epilogue": "The liner sails home, and the last secret comes out.",
    }


def narrative_mystery_reply(port: str = "Lisbon", seed: int = 4) -> dict:
    """A v2 reply: each beat names only the board names its own clue names."""
    reply = mystery_reply(port, seed)
    beats = [
        "Something is noticed about " + " and ".join(clue["names"]) + "." for clue in reply["clues"]
    ]
    return reply | {
        "opening": "The ship docks at dawn and a quiet unease spreads along the deck.",
        "beats": beats,
        "reveal": "Rose lays the clues side by side, and one answer is left standing.",
        "place_tags": ["kitchen", "books", "dance", "cards", "helm"],
        "item_tags": ["plain", "rope", "tool", "trophy", "plain"],
    }


def eras_mystery_reply(port: str = "Lisbon", seed: int = 4) -> dict:
    """The narrative mystery for an eras pack, which has no ship tags."""
    return narrative_mystery_reply(port, seed) | {
        "place_tags": ["kitchen", "books", "dance", "cards", "plain"]
    }


def outline_finale_reply(settings: tuple[str, ...] = ("Lisbon", "Rome")) -> dict:
    """A v4 reply: the narrative finale plus the story outline, one entry per mystery."""
    return narrative_finale_reply() | {
        "thread": "Someone has been taking pages from the old logbook.",
        "payoff": "The last case shows who took the pages and why.",
        "outline": [
            {
                "case": number,
                "setting": setting,
                "premise": f"A prized thing goes missing in {setting}.",
                "step": f"Another torn page turns up in {setting}.",
            }
            for number, setting in enumerate(settings, start=1)
        ],
    }


def write_reply(folder: Path, name: str, data: dict | str) -> Path:
    path = folder / name
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    return path


def cold_open_sheet(number: int, value: dict) -> str:
    """A cold open sheet that passes every check for this saved case (ADR 0043). Every suspect
    gets the same outline, so no trait points at the POV figure."""
    from puzzlebook.cold_open import is_fake_out

    solution = value["solution"]
    place = solution["place"]

    def free(suspect: str) -> bool:
        # No clue keeps this suspect away from the room where the body is found.
        return not any(
            (clue["fact"] == "not_at" and clue["names"] == [suspect, place])
            or (clue["fact"] == "at" and clue["names"][0] == suspect and clue["names"][1] != place)
            for clue in value["clues"]
        )

    innocent = [name for name in value["suspects"] if name != solution["culprit"] and free(name)]
    fake_out = is_fake_out(number)
    pov = innocent[0] if fake_out else solution["culprit"]
    target = next(name for name in innocent if name != pov)
    plan = "Hide the torn letter and stay out of it." if fake_out else f"Point at the {target}."
    outline = "average height, medium build, short hair, no hat, long coat, no prop"
    lines = [
        f"TYPE: {'fake_out' if fake_out else 'culprit'}",
        "VICTIM: ship's doctor (added)",
        f"LOCATION: {place}",
        "TIME: around 11:40 PM (added)",
        f"WEAPON_OR_OBJECT: {solution['item']}",
        f"CULPRIT: {solution['culprit']}",
        f"POV_FIGURE: {pov}",
        f"FRAME_TARGET: {target} (added)",
        "MOTIVE_MOMENT: The doctor caught them reading a private letter. (added)",
        "REACTION_SHOCK: They stand frozen in the dark. (added)",
        "REACTION_CURSE: The storm keeps every passenger on board tonight. (added)",
        f"REACTION_PLAN: {plan} (added)",
        "SUSPECT_SILHOUETTES:",
        *[f"- {name}: {outline}" for name in value["suspects"]],
        "SHARED_TRAITS: average height, medium build, no hat",
        "PLANTED_CLUE: none",
    ]
    return "\n".join(lines) + "\n"
