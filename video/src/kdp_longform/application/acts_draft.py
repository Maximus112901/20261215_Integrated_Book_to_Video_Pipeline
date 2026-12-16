"""Turns a themed case draft into an acts draft with `TODO:` lines (`plan --structure acts`).

The themed draft already picks printed grids, placed words and games from the pack, so only the
shape of the spec changes here.
"""

import json

from pack_contract.story import Mystery, says_name

from kdp_longform.application.acts_block import STRUCTURE, UNUSED_LINES
from kdp_longform.application.episode_spec import PLACEHOLDER_PREFIX
from kdp_longform.domain.deduction import latest_cleared, reveal_order

DRAFT_WORDS = 3
DRAFT_TIMER_S = 12
DRAFT_BOARD_CHECK_AFTER = 2  # the act break, as a puzzle number of the video


def _todo(what: str) -> str:
    return f"{PLACEHOLDER_PREFIX} {what}"


def acts_draft(themed_text: str, mystery: Mystery) -> str:
    document = json.loads(themed_text)
    for number, entry in enumerate(document["rounds"], start=1):
        entry.pop("leftover_guess", None)
        entry["timer_s"] = DRAFT_TIMER_S
        entry["lines"] = {"intro": _todo(f"puzzle {number} intro, one sentence")}
        entry["evidence"] = [_todo(f"puzzle {number} evidence beat: where, what, what it clears")]
        entry["spotlights"] = [
            {"word": item["word"], "lines": {"prompt": f"Find {item['word'].lower()}."}}
            for item in entry["spotlights"][:DRAFT_WORDS]
        ]
    positions = [entry["puzzle"] for entry in document["rounds"]]
    lines = {key: line for key, line in document["lines"].items() if key not in UNUSED_LINES}
    lines.pop("hint_2", None)
    lines["outro"] = "Case closed. Mind how you go, detective."
    steps = reveal_order(mystery)
    names = (*mystery.suspects, *mystery.places, *mystery.items)
    said = ", ".join(name for name in names if says_name(mystery.reveal or "", name))
    act_break = positions[min(DRAFT_BOARD_CHECK_AFTER, len(positions)) - 1]
    document.update(
        structure=STRUCTURE,
        hunch={"suspect": latest_cleared(mystery), "after_puzzle": act_break},
        lines=lines,
        shape={
            "hook_form": "todo",
            "turn_type": "todo",
            "call_style": "plain",
            "evidence_styles": ["todo"] * len(positions),
        },
        acts={
            "opening": [_todo("first line: a stake or question, at most 12 words")],
            "promise": _todo("the promise"),
            "persona": _todo("persona line, new every episode"),
            "contract": [_todo("proof and plan, at most 3 short lines")],
            "meet": [_todo("suspects, places and items")],
            "checks": [
                {
                    "after_puzzle": act_break,
                    "lines": [_todo("act break: what is crossed off, then the hunch")],
                }
            ],
            "your_turn": [_todo("the board is full")],
            "reveal": [_todo(f"deduction: {' '.join(step.deduction)}") for step in steps],
        },
        # The parser refuses a retelling that drops a name, so the placeholder names them. The
        # whole pack text could be longer than a retelling may be.
        retold={"reveal": _todo(f"retell the pack reveal in first person, with: {said}")},
    )
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"
