"""Drafts a quiz episode spec from a book and a profile. It picks structure and never writes text.

Every line the owner will read is a `TODO:` marker. A model or the owner fills them in before
`approve`, so the domain rule on new text holds (ADR 0005).
"""

import json
import random
from dataclasses import dataclass

from kdp_longform.application.episode_spec import (
    PLACEHOLDER_PREFIX,
    count_placeholders,
    parse_episode_spec,
)
from kdp_longform.application.quiz_planner import plan_episode
from kdp_longform.domain.book import Book, Grid
from kdp_longform.domain.episode import EpisodeSpec
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.round_plan import LEVELS
from kdp_longform.domain.settings import ProfileSettings, VideoSettings


@dataclass(frozen=True)
class Draft:
    text: str  # the spec JSON to write
    spec: EpisodeSpec
    plan: EpisodePlan
    placeholder_count: int


@dataclass(frozen=True)
class _Candidate:
    puzzle: int
    grid: Grid
    targets: tuple[str, ...]


def draft_episode(
    book: Book,
    profile: ProfileSettings,
    settings: VideoSettings,
    *,
    episode_id: str,
    seed: int,
    audience: str,
    style_id: str,
) -> Draft:
    rng = random.Random(seed)
    used_words: set[str] = set()
    pools = {level: _candidates(book, profile, level, rng, used_words) for level in LEVELS}
    counts = dict.fromkeys(LEVELS, 1)
    while True:
        text = _spec_text(book, episode_id, profile, seed, audience, style_id, pools, counts)
        spec = parse_episode_spec(text, book, allow_placeholders=True)
        plan = plan_episode(spec, book, settings)
        if plan.duration_s >= profile.min_s:
            break
        # Grow the act with the fewest rounds, earliest first, so no act runs far ahead.
        growable = [level for level in LEVELS if counts[level] < len(pools[level])]
        if not growable:
            raise PlanError(
                f"the book has too few video grids: the draft is {plan.duration_s:.0f} s, "
                f"the profile needs at least {profile.min_s:.0f} s"
            )
        counts[min(growable, key=lambda level: counts[level])] += 1
    if plan.duration_s > profile.max_s:
        raise PlanError(
            f"the draft is {plan.duration_s:.0f} s, over the {profile.max_s:.0f} s limit"
        )
    placeholders = count_placeholders((spec.title, *spec.all_lines()))
    return Draft(text, spec, plan, placeholders)


def _candidates(
    book: Book, profile: ProfileSettings, level: str, rng: random.Random, used_words: set[str]
) -> list[_Candidate]:
    size, wanted = profile.grid_size[level], profile.targets[level]
    found = []
    for puzzle in book.puzzles:
        grid = next((g for g in puzzle.grids if g.source == "video" and g.size == size), None)
        if grid is not None:
            found.append((puzzle.position, grid))
    if not found:
        raise PlanError(f"the book has no video grid of {size} cells for the {level} act")
    rng.shuffle(found)
    candidates = []
    for position, grid in found:
        words = [placement.word for placement in grid.placements]
        if len(words) < wanted:
            raise PlanError(
                f"grid {grid.grid_id} has {len(words)} words, the {level} act needs {wanted}"
            )
        fresh = [word for word in words if word not in used_words]
        # Prefer words not yet asked in this episode. Reuse only when the grid has too few.
        targets = rng.sample(fresh if len(fresh) >= wanted else words, wanted)
        used_words.update(targets)
        candidates.append(_Candidate(position, grid, tuple(targets)))
    return candidates


def _spec_text(
    book: Book,
    episode_id: str,
    profile: ProfileSettings,
    seed: int,
    audience: str,
    style_id: str,
    pools: dict[str, list[_Candidate]],
    counts: dict[str, int],
) -> str:
    acts, round_number = [], 0
    for index, level in enumerate(LEVELS):
        rounds = []
        for candidate in pools[level][: counts[level]]:
            round_number += 1
            rounds.append(
                {
                    "id": f"r{round_number:02d}",
                    "type": "standard_word_search",
                    "grid": {"puzzle": candidate.puzzle, "grid_id": candidate.grid.grid_id},
                    "targets": list(candidate.targets),
                    "lines": {},
                }
            )
        act = {
            "level": level,
            "bumper_line": f"{PLACEHOLDER_PREFIX} bumper line for act {index + 1} ({level})",
            "rounds": rounds,
        }
        # A made_for_kids episode has no comment prompt (domain rule).
        if audience != "made_for_kids" and index in (0, len(LEVELS) - 1):
            kind = "comment_score" if index == 0 else "vote_next_theme"
            act["engagement"] = {
                "kind": kind,
                "line": f"{PLACEHOLDER_PREFIX} {kind} prompt for act {index + 1}",
            }
        acts.append(act)
    document = {
        "format_version": 1,
        "mode": "quiz_challenge",
        "book_slug": book.slug,
        "episode_id": episode_id,
        "profile": profile.name,
        "audience": audience,
        "style_id": style_id,
        "seed": seed,
        "title": f"{PLACEHOLDER_PREFIX} video title",
        "hook": f"{PLACEHOLDER_PREFIX} hook line",
        "acts": acts,
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"
