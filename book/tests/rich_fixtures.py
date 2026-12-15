"""A mystery on the richer board of ADR 0009, made by the shared solver, not hand-checked.

It has ten clues of one or two facts, one herring, and two deduction steps. The answer is unique,
no clue names the culprit alone, and every clue fits the 48 letter cap of cruise.v4."""

from functools import cache
from random import Random

from pack_contract.mystery_solver import Answer, Board, culprits, solve
from story_fixtures import ITEMS, MISSING_WORDS, PLACES, SUSPECTS

from puzzlebook.content.cases import clue_letters
from puzzlebook.story import load_pack, render_clue

MOTIVES = ["Debt", "Envy", "Fear", "Greed", "Spite"]
WINDOWS = ["Dawn", "Noon", "Dusk", "Night", "Midnight"]
METHODS = ["Poison", "Strike", "Choke", "Stab", "Drown"]
BOARD = Board(SUSPECTS, PLACES, ITEMS, MOTIVES, WINDOWS, METHODS)


def true_facts(rng: Random) -> tuple[Answer, list[tuple[str, ...]]]:
    """A random world and every true fact about it."""
    world = {
        "place": rng.sample(PLACES, 5),
        "item": rng.sample(ITEMS, 5),
        "motive": rng.sample(MOTIVES, 5),
        "window": rng.sample(WINDOWS, 5),
    }
    method_of = dict(zip(ITEMS, rng.sample(METHODS, 5), strict=True))
    culprit = rng.choice(range(5))
    answer = Answer(
        SUSPECTS[culprit],
        world["place"][culprit],
        world["item"][culprit],
        world["motive"][culprit],
        world["window"][culprit],
        method_of[world["item"][culprit]],
    )
    facts: list[tuple[str, ...]] = []
    for kind, plural, names in (
        ("at", "place", PLACES),
        ("carried", "item", ITEMS),
        ("motive", "motive", MOTIVES),
        ("in_window", "window", WINDOWS),
    ):
        for who, truth in zip(SUSPECTS, world[plural], strict=True):
            facts.append((kind, who, truth))
            facts += [(f"not_{kind}", who, other) for other in names if other != truth]
    for item, method in method_of.items():
        facts.append(("method", item, method))
        facts += [("not_method", item, other) for other in METHODS if other != method]
    facts += [("not_scene", place) for place in PLACES if place != answer.place]
    facts += [("not_weapon", item) for item in ITEMS if item != answer.item]
    facts += [("not_culprit", who) for who in SUSPECTS if who != answer.suspect]
    facts += [("not_crime_window", window) for window in WINDOWS if window != answer.window]
    return answer, facts


def sentence_letters(facts: tuple[tuple[str, ...], ...]) -> int:
    pack = load_pack("cruise.v4").pack
    return len(clue_letters(" ".join(render_clue(pack, fact) for fact in facts)))


@cache
def make_clues(seed: int) -> tuple[Answer, list[tuple[tuple[str, ...], ...]], int] | None:
    """Ten clues of one or two facts, and the number of the herring clue. None when this seed
    cannot be packed into the letter cap."""
    rng = Random(seed)
    answer, facts = true_facts(rng)
    pool = [fact for fact in facts if culprits(BOARD, [fact]) != {answer.suspect}]
    rng.shuffle(pool)
    chosen: list[tuple[str, ...]] = []
    while solve(BOARD, chosen) != {answer}:
        best = min(pool, key=lambda fact: len(solve(BOARD, [*chosen, fact])))
        chosen.append(best)
        pool.remove(best)
        if len(chosen) > 19:
            return None
    herring = next(
        (
            fact
            for fact in pool
            if fact[0] in ("at", "carried", "motive", "in_window") and fact[1] != answer.suspect
        ),
        None,
    )
    if herring is None:
        return None
    chosen = [herring, *chosen]
    while len(chosen) < 10:
        chosen.append(pool.pop())
    if len(chosen) > 20:
        return None
    # The herring stays a first fact. The rest are paired shortest with longest to meet the cap.
    firsts = chosen[:10]
    seconds = sorted(chosen[10:], key=lambda fact: -sentence_letters((fact,)))
    clues = [(first,) for first in firsts]
    order = sorted(range(1, 10), key=lambda i: sentence_letters((firsts[i],)))
    for slot, second in zip(order, seconds, strict=False):
        clues[slot] = (firsts[slot], second)
    if any(sentence_letters(clue) > 48 for clue in clues):
        return None
    return answer, clues, 1


# The first seed that packs into the cap, found by trying 0 to 3. A search costs about 8 seconds a
# seed, so the test fixes it. `test_the_fixture_seed_still_packs` fails if the generator changes.
SEED = 4


def _json_clue(clue: tuple[tuple[str, ...], ...]) -> dict:
    first = {"fact": clue[0][0], "names": list(clue[0][1:])}
    if len(clue) == 2:
        first["also"] = {"fact": clue[1][0], "names": list(clue[1][1:])}
    return first


def rich_mystery_reply(port: str = "Lisbon", seed: int | None = None) -> dict:
    """A reply for cruise.v4 that passes every check."""
    answer, clues, herring = make_clues(SEED if seed is None else seed)
    stored = [_json_clue(clue) for clue in clues]
    beats = []
    for clue in stored:
        names = list(clue["names"]) + list(clue.get("also", {}).get("names", []))
        beats.append("Something is noticed about " + " and ".join(names) + ".")
    everything = list(range(1, 11))
    return {
        "port": port,
        "suspects": list(SUSPECTS),
        "places": list(PLACES),
        "items": list(ITEMS),
        "motives": list(MOTIVES),
        "windows": list(WINDOWS),
        "methods": list(METHODS),
        "solution": {
            "culprit": answer.suspect,
            "place": answer.place,
            "item": answer.item,
            "motive": answer.motive,
            "window": answer.window,
            "method": answer.method,
        },
        "clues": stored,
        "herrings": [herring],
        "steps": [
            {"deduction": ["is", "item", answer.item], "clues": everything},
            {"deduction": ["is", "suspect", answer.suspect], "clues": everything},
        ],
        "missing_words": list(MISSING_WORDS),
        "hints": [
            "Look at who could not have been in the room.",
            f"The {answer.item} was not where it started.",
            f"The {answer.suspect} did it in the {answer.place} with the {answer.item}.",
        ],
        "opening": "The ship docks at dawn and a quiet unease spreads along the deck.",
        "beats": beats,
        "reveal": "Rose lays the clues side by side, and one answer is left standing.",
        "place_tags": ["kitchen", "books", "dance", "cards", "helm"],
        "item_tags": ["plain", "rope", "tool", "trophy", "plain"],
    }
