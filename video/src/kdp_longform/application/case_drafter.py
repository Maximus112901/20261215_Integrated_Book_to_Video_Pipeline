"""Drafts a case file episode spec. It picks one grid per puzzle and never writes text."""

import itertools
import json
import random
from dataclasses import dataclass

from pack_contract.book import Book, Placement, Puzzle
from pack_contract.story import Mystery

from kdp_longform.application.case_break import decoy_candidates
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.case_spec import MODE, PROFILE, parse_case_spec
from kdp_longform.application.episode_spec import PLACEHOLDER_PREFIX, count_placeholders
from kdp_longform.application.mini_games import CLUE_GAMES, WORD_GAMES, clue_answer
from kdp_longform.domain.case_episode import (
    BREAK_LINES,
    BREAK_TYPES,
    EPISODE_LINES,
    ROUND_LINES,
    SPOTLIGHT_LINES,
    TEASER_KEYS,
    CaseEpisodeSpec,
)
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import CaseEpisodeSettings, CaseRoundSettings, VideoSettings


@dataclass(frozen=True)
class CaseDraft:
    text: str  # the spec JSON to write
    spec: CaseEpisodeSpec
    plan: EpisodePlan
    placeholder_count: int
    within_length: bool  # inside the profile's length band


def pick_grid_id(puzzle: Puzzle, wanted: int) -> str:
    """The video grid of `wanted` cells. If it was skipped, the nearest smaller size, else the
    nearest larger one: the factory cannot always place every word in a small grid.
    """
    video = [grid for grid in puzzle.grids if grid.source == "video"]
    if not video:
        raise PlanError(f"puzzle {puzzle.position} has no video grid")
    smaller = [grid for grid in video if grid.size <= wanted]
    if smaller:
        return max(smaller, key=lambda grid: grid.size).grid_id
    return min(video, key=lambda grid: grid.size).grid_id


def pick_printed_grid_id(puzzle: Puzzle) -> str:
    printed = [grid for grid in puzzle.grids if grid.source == "print"]
    if not printed:
        raise PlanError(f"puzzle {puzzle.position} has no printed grid")
    return printed[0].grid_id


def pick_spotlights(
    puzzle: Puzzle, grid_id: str, count: int, seed: int, used: frozenset[str] = frozenset()
) -> list[str]:
    """`count` placed words of the grid, in listed order. They differ in direction and length
    where the grid allows. The same seed gives the same words, and every word is the pack's.
    A word in `used` is left out: two puzzles can hold the same word, and its call would repeat."""
    grid = next(item for item in puzzle.grids if item.grid_id == grid_id)
    candidates = list(grid.placements)
    random.Random(f"{seed}-{puzzle.position}").shuffle(candidates)
    candidates = [item for item in candidates if item.display not in used]
    chosen: list[Placement] = []
    while candidates and len(chosen) < count:
        directions = {(item.dr, item.dc) for item in chosen}
        lengths = {len(item.word) for item in chosen}
        # max() keeps the first of equal scores, so the shuffle breaks ties.
        best = max(
            candidates,
            key=lambda item: (
                ((item.dr, item.dc) not in directions) + (len(item.word) not in lengths)
            ),
        )
        candidates.remove(best)
        chosen.append(best)
    order = {word: i for i, word in enumerate(puzzle.words)}
    return sorted((item.display for item in chosen), key=order.__getitem__)


def _draft_odd_one_out(
    book: Book, puzzle: Puzzle, grid_id: str, seed: int, filmed: tuple[int, ...] = ()
) -> dict:
    """Three placed words of the puzzle and one decoy from another puzzle, in a seeded order.
    Raises `PlanError` when the book has no word that may be a decoy."""
    grid = next(item for item in puzzle.grids if item.grid_id == grid_id)
    rng = random.Random(f"{seed}-{puzzle.position}-odd")
    decoys = decoy_candidates(book, puzzle, filmed)
    if not decoys or len(grid.placements) < 3:
        raise PlanError(f"puzzle {puzzle.position}: no word is free to be an odd one out decoy")
    options = [item.display for item in rng.sample(list(grid.placements), 3)]
    options.insert(rng.randrange(4), rng.choice(decoys))
    return {
        "type": "odd_one_out",
        "after_puzzle": puzzle.position,
        "options": options,
        "lines": {
            key: f"{PLACEHOLDER_PREFIX} puzzle {puzzle.position} odd one out {purpose}"
            for key, purpose in BREAK_LINES.items()
        },
    }


def _draft_coordinate(puzzle: Puzzle, grid_id: str, seed: int, shown: set[str]) -> dict:
    """A placed word of the grid for the coordinate round. A word that a spotlight already
    showed is the last choice, so the round adds a new word when the grid has one."""
    grid = next(item for item in puzzle.grids if item.grid_id == grid_id)
    fresh = [item.display for item in grid.placements if item.display not in shown]
    pool = fresh or [item.display for item in grid.placements]
    word = random.Random(f"{seed}-{puzzle.position}-coordinate").choice(pool)
    return {
        "type": "coordinate",
        "after_puzzle": puzzle.position,
        "word": word,
        "lines": {
            key: f"{PLACEHOLDER_PREFIX} puzzle {puzzle.position} coordinate {purpose}"
            for key, purpose in BREAK_LINES.items()
        },
    }


def pick_game_types(
    mystery: Mystery, slots: list[int], history: list[list[str]], seed: int
) -> list[str]:
    """One different game type per slot (a slot is a video puzzle index from 0). At most two
    types come from the previous video, and the order matches none of the last three. A clue
    game needs a usable clue that the viewer has seen. `history` is oldest first."""
    previous = set(history[-1]) if history else set()
    recent = [list(games) for games in history[-3:]]

    def fits(order: tuple[str, ...]) -> bool:
        if len(previous & set(order)) > 2 or list(order) in recent:
            return False
        return all(
            kind not in CLUE_GAMES or any(clue_answer(kind, mystery, i) for i in range(slot + 1))
            for kind, slot in zip(order, slots, strict=True)
        )

    choices = [order for order in itertools.permutations(BREAK_TYPES, len(slots)) if fits(order)]
    if not choices:
        raise PlanError("no set of mini games fits the variety rules for this mystery")
    return list(random.Random(f"{seed}-{mystery.number}-games").choice(choices))


def _draft_game(
    kind: str,
    book: Book,
    mystery: Mystery,
    puzzles: list[Puzzle],
    index: int,
    entry: dict,
    seed: int,
    filmed: tuple[int, ...],
) -> dict:
    puzzle, grid_id = puzzles[index], entry["grid_id"]
    shown = {item["word"] for item in entry.get("spotlights", [])}
    if kind == "odd_one_out":
        return _draft_odd_one_out(book, puzzle, grid_id, seed, filmed)
    if kind == "coordinate":
        return _draft_coordinate(puzzle, grid_id, seed, shown)
    item: dict = {"type": kind, "after_puzzle": puzzle.position}
    if kind in CLUE_GAMES:
        usable = [i for i in range(index + 1) if clue_answer(kind, mystery, i)]
        item["clue"] = puzzles[random.Random(f"{seed}-{kind}").choice(usable)].position
    if kind in WORD_GAMES:
        grid = next(g for g in puzzle.grids if g.grid_id == grid_id)
        pool = [p.display for p in grid.placements if len(p.word) >= 6 and p.display not in shown]
        pool = pool or [p.display for p in grid.placements]
        item["word"] = random.Random(f"{seed}-{puzzle.position}-{kind}").choice(pool)
    item["lines"] = {
        key: f"{PLACEHOLDER_PREFIX} puzzle {puzzle.position} {kind} {purpose}"
        for key, purpose in BREAK_LINES.items()
    }
    return item


def draft_case_episode(
    book: Book,
    mystery: int,
    timings: CaseRoundSettings,
    screens: CaseEpisodeSettings,
    settings: VideoSettings,
    *,
    episode_id: str,
    seed: int,
    audience: str,
    style_id: str,
    voiceover: Voiceover | None = None,
    promote: bool = False,
    scenes: bool = False,
    themed: bool = False,
    filmed: tuple[int, ...] = (),
    game_history: list[list[str]] | None = None,
) -> CaseDraft:
    """`voiceover` should estimate speech lengths, so the length check counts the narration.

    `promote` and `scenes` are the same flags as in `plan_case_episode`. Set them as `generate`
    will, so the length check counts the book mention, the end screen and the character scenes.

    A `themed` case (ADR 0016) uses the printed grids, so the video matches the book. It gets
    rotating mini games, a hunch and the two teaser lines. `filmed` limits the decoys.
    """
    sizes = screens.grid_by_puzzle
    spotlit = screens.spotlights_per_puzzle
    rounds = []
    called: set[str] = set()  # the timed words so far
    for i, puzzle in enumerate(find_mystery(book, mystery)[1]):
        if themed:
            grid_id = pick_printed_grid_id(puzzle)
        else:
            grid_id = pick_grid_id(puzzle, sizes[min(i, len(sizes) - 1)])
        # A spotlight round has no nudge: it comes halfway through a free solve. Only a round
        # with a leftover guess has a guess line.
        guessing = puzzle.position in screens.leftover_guess_puzzles
        keys = [
            key
            for key in ROUND_LINES
            if (spotlit == 0 or key != "nudge") and (guessing or key != "guess")
        ]
        entry: dict = {
            "puzzle": puzzle.position,
            "grid_id": grid_id,
            "lines": {
                key: f"{PLACEHOLDER_PREFIX} puzzle {puzzle.position} {ROUND_LINES[key]}"
                for key in keys
            },
        }
        if guessing:
            entry["leftover_guess"] = True
        if spotlit:
            entry["spotlights"] = [
                {
                    "word": word,
                    "lines": {
                        key: f"{PLACEHOLDER_PREFIX} puzzle {puzzle.position} {word} {purpose}"
                        for key, purpose in SPOTLIGHT_LINES.items()
                    },
                }
                for word in pick_spotlights(puzzle, grid_id, spotlit, seed, frozenset(called))
            ]
            called.update(item["word"] for item in entry["spotlights"])
        rounds.append(entry)
    puzzles = find_mystery(book, mystery)[1]
    found = find_mystery(book, mystery)[0]
    breaks = []
    if themed:
        # The same set `generate` checks: with no choice made yet, only this case is filmed.
        filmed = (*filmed, found.number) if filmed else (found.number,)
        slots = [number - 1 for number in screens.game_after_puzzles if number <= len(puzzles)]
        kinds = pick_game_types(found, slots, game_history or [], seed)
        breaks = [
            _draft_game(kind, book, found, puzzles, slot, rounds[slot], seed, filmed)
            for kind, slot in zip(kinds, slots, strict=True)
        ]
    for index, puzzle in enumerate([] if themed else puzzles):
        grid_id = rounds[index]["grid_id"]
        if puzzle.position in screens.odd_one_out_after_puzzles:
            breaks.append(_draft_odd_one_out(book, puzzle, grid_id, seed))
        if puzzle.position in screens.coordinate_after_puzzles:
            shown = {item["word"] for item in rounds[index].get("spotlights", [])}
            breaks.append(_draft_coordinate(puzzle, grid_id, seed, shown))
    document = {
        "format_version": 1,
        "mode": MODE,
        "book_slug": book.slug,
        "episode_id": episode_id,
        "profile": PROFILE,
        "audience": audience,
        "style_id": style_id,
        "seed": seed,
        "mystery": mystery,
        "title": f"{PLACEHOLDER_PREFIX} video title",
        "hook": f"{PLACEHOLDER_PREFIX} hook line",
        "rounds": rounds,
        **({"breaks": breaks} if breaks else {}),
        **(
            {
                "hunch": {
                    "suspect": random.Random(f"{seed}-hunch").choice(found.suspects),
                    "after_puzzle": puzzles[min(1, len(puzzles) - 1)].position,
                }
            }
            if themed
            else {}
        ),
        "lines": {
            **{
                key: f"{PLACEHOLDER_PREFIX} {purpose}"
                for key, purpose in EPISODE_LINES.items()
                if (key != "who" or screens.who_did_it_s > 0)
                and (themed or key not in (*TEASER_KEYS, "verdict"))
            },
            "outro": f"{PLACEHOLDER_PREFIX} line about the other mysteries in the book",
        },
    }
    text = json.dumps(document, indent=2, ensure_ascii=False) + "\n"
    spec = parse_case_spec(text, book, allow_placeholders=True)
    plan = plan_case_episode(
        spec,
        book,
        timings,
        screens,
        settings,
        voiceover,
        promote=promote,
        scenes=scenes,
        themed=themed,
    )
    placeholders = count_placeholders((spec.title, *spec.all_lines()))
    within = screens.length_min_s <= plan.duration_s <= screens.length_max_s
    return CaseDraft(text, spec, plan, placeholders, within)
