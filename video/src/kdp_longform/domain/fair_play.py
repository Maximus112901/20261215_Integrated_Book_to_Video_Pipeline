"""Can a viewer work out the culprit from the clues alone? (ADR 0021)

The rules a viewer plays by: each suspect was in one place and carried one item, no two the same,
and the culprit is the suspect who was where it happened. Every possible story is tried, which is
cheap for five suspects.
"""

from collections.abc import Sequence
from itertools import permutations

from kdp_longform.domain.story import ClueFact


def possible_culprits(
    suspects: Sequence[str],
    places: Sequence[str],
    items: Sequence[str],
    facts: Sequence[ClueFact],
) -> frozenset[str]:
    """Every suspect who is the culprit in at least one story that fits all `facts`."""
    ruled_out: dict[str, set[str]] = {"not_scene": set(), "not_weapon": set(), "not_culprit": set()}
    pairs = []
    for fact in facts:
        if fact.kind in ruled_out:
            ruled_out[fact.kind].add(fact.names[0])
        else:
            pairs.append(fact)

    def assignments(names: Sequence[str], yes: str, no: str) -> list[dict[str, str]]:
        """Each way to give every suspect its own name that the `yes` and `no` facts allow."""
        return [
            owned
            for order in permutations(names, len(suspects))
            for owned in (dict(zip(suspects, order, strict=True)),)
            if all(
                (owned[fact.names[0]] == fact.names[1]) == (fact.kind == yes)
                for fact in pairs
                if fact.kind in (yes, no)
            )
        ]

    locations = assignments(places, "at", "not_at")
    carried = assignments(items, "carried", "not_carried")
    return frozenset(
        suspect
        for location in locations
        for suspect, place in location.items()
        if suspect not in ruled_out["not_culprit"]
        and place not in ruled_out["not_scene"]
        and any(owned[suspect] not in ruled_out["not_weapon"] for owned in carried)
    )


def needed_clues(
    suspects: Sequence[str],
    places: Sequence[str],
    items: Sequence[str],
    facts: Sequence[ClueFact],
    culprit: str,
) -> tuple[int, ...]:
    """Indices of a smallest set of clues that still gives only `culprit`, or () when all the
    clues together do not. Later clues are dropped first, so the viewer's earliest ones stay."""
    only = frozenset({culprit})
    kept = list(range(len(facts)))
    if possible_culprits(suspects, places, items, facts) != only:
        return ()
    for index in reversed(range(len(facts))):
        trial = [other for other in kept if other != index]
        if possible_culprits(suspects, places, items, [facts[i] for i in trial]) == only:
            kept = trial
    return tuple(kept)
