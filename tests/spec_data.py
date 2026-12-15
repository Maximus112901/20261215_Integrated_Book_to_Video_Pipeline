"""A valid episode spec for tests, and helpers to break it."""

import copy
import json

VALID = {
    "format_version": 1,
    "mode": "quiz_challenge",
    "book_slug": "historical_murder_mystery_word_search",
    "episode_id": "quiz-001",
    "profile": "scanning_standard",
    "audience": "general",
    "style_id": "cozy_mystery",
    "seed": 7,
    "title": "Can You Clear The Castle?",
    "hook": "Three rounds. One castle. How many can you spot?",
    "acts": [
        {
            "level": "normal",
            "bumper_line": "Warm up your eyes.",
            "rounds": [
                {
                    "id": "r01",
                    "type": "standard_word_search",
                    "grid": {"puzzle": 1, "grid_id": "p1-v12-easy"},
                    "targets": ["BATTLEMENT", "SENTRY"],
                    "lines": {"intro": "Find them all."},
                }
            ],
            "engagement": {"kind": "comment_score", "line": "Comment your score."},
        },
        {
            "level": "hard",
            "bumper_line": "Now it gets tricky.",
            "rounds": [
                {
                    "id": "r02",
                    "type": "standard_word_search",
                    "grid": {"puzzle": 1, "grid_id": "p1-v15-hard"},
                    "targets": ["LANTERN"],
                    "lines": {},
                }
            ],
        },
    ],
}


def _text(mutate=None):
    spec = copy.deepcopy(VALID)
    if mutate:
        mutate(spec)
    return json.dumps(spec)
