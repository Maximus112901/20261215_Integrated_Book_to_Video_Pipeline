"""The script and the round list that sit beside `chapters.txt`. Both are read from the plan, so
they show what the video says and does, with the timings of the render.

The round list names no clue sentence, no missing word and no answer, so it is safe to open while
the solution is still a secret. For the final case board and the solution screen it holds only
times and a clue count, which `release` checks and takes keyframes from.
"""

import json
from collections.abc import Iterable, Iterator

from pack_contract.book import Placement

from kdp_longform.application.chapters import format_timestamp
from kdp_longform.domain.case_round import CaseRoundPlan
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.cold_open_plan import MASKED, PovColdOpenPlan
from kdp_longform.domain.coordinate_round import CoordinateRoundPlan, answer_text
from kdp_longform.domain.episode_plan import EpisodePlan, SegmentSpec
from kdp_longform.domain.narration import Line, pause_after_s, speed_of


def script_text(plan: EpisodePlan) -> str:
    """Every spoken line in video order: id, start, speed, pause and text. A line with no own
    speed says `default`, which is the voice speed in `config/audio.toml`."""
    rows = []
    for number, cue in enumerate(plan.cues, start=1):
        speed = speed_of(cue.text)
        pause_ms = round(pause_after_s(cue.text) * 1000) if isinstance(cue.text, Line) else 0
        rows.append(
            f"L{number:03d} | {format_timestamp(cue.start_s)} | "
            f"speed {speed if speed else 'default'} | pause {pause_ms} ms | {cue.text}"
        )
    return "\n".join(rows) + "\n"


def music_block(credits: Iterable[str]) -> str:
    """The "Music" part of `description.md`: one line per distinct credit, in the order given.
    A file with no credit text adds no line. Returns "" when no line is left."""
    lines = list(dict.fromkeys(credit.strip() for credit in credits if credit.strip()))
    if not lines:
        return ""
    return "Music and sound effects (YouTube Audio Library):\n" + "\n".join(lines) + "\n"


def _placement(item: Placement) -> dict[str, int]:
    return {"row": item.row, "col": item.col, "dr": item.dr, "dc": item.dc}


def _timed_segments(plan: EpisodePlan) -> Iterator[tuple[float, object]]:
    """Every segment that begins a plan, with its start in seconds. A long screen is cut into
    parts that share one plan object, so only the part at frame 0 counts. A POV cold open
    segment is never cut, so each one counts."""
    elapsed = 0
    for segment in plan.segments:
        if segment.kind == "pov_cold_open":
            yield elapsed / plan.fps, segment
        elif segment.start_frame == 0 and segment.round_plan is not None:
            yield elapsed / plan.fps, segment.round_plan
        elapsed += segment.frames


def cold_open_scene(plan: EpisodePlan) -> tuple[float, PovColdOpenPlan] | None:
    """The masked POV cold open of the plan and its start in seconds, or None (ADR 0023)."""
    for start_s, segment in _timed_segments(plan):
        if (
            isinstance(segment, SegmentSpec)
            and segment.pov_cold_open is not None
            and segment.pov_cold_open.mode == MASKED
        ):
            return start_s, segment.pov_cold_open
    return None
    return None


def _full_screen(item: CaseScreenPlan) -> str:
    """ "case_board" for the board that sums up the case, "solution" for the reveal, else ""."""
    if item.kind == "solution":
        return "solution"
    # The board after a puzzle highlights its new clue. The summing up highlights none.
    if item.kind == "board" and item.clues and not item.highlight_new:
        return "case_board"
    return ""


def round_list(plan: EpisodePlan) -> list[dict]:
    entries: list[dict] = []
    for start_s, item in _timed_segments(plan):
        if isinstance(item, SegmentSpec):
            entries.append(_cold_open_entry(start_s, item, plan.fps))
        elif isinstance(item, CaseRoundPlan):
            entries.append(_case_round_entry(start_s, item))
        elif isinstance(item, CoordinateRoundPlan):
            entries.append(
                {
                    "type": "coordinate",
                    "start_s": round(start_s, 3),
                    "grid_id": item.grid.grid_id,
                    "target": item.target.display,
                    "placement": _placement(item.target),
                    "answer": answer_text(item.target),
                    "timing_s": {
                        "prompt": item.prompt_s,
                        "countdown": item.countdown_s,
                        "reveal": item.reveal_s,
                    },
                }
            )
        elif isinstance(item, CaseScreenPlan) and item.kind == "odd_one_out":
            entries.append(
                {
                    "type": "odd_one_out",
                    "start_s": round(start_s, 3),
                    "options": list(item.options),
                    "odd_one": item.options[item.odd_index],
                    "timing_s": {"answer_at": item.answer_at_s, "total": item.duration_s},
                }
            )
        elif isinstance(item, CaseScreenPlan) and item.kind == "game":
            entries.append(
                {
                    "type": "game",
                    "game": item.game.kind,
                    "start_s": round(start_s, 3),
                    "timing_s": {
                        "prompt": item.build_s,
                        "countdown": round(item.answer_at_s - item.build_s, 3),
                        "reveal": round(item.duration_s - item.answer_at_s, 3),
                    },
                }
            )
        elif isinstance(item, CaseScreenPlan) and item.kind == "clue":
            entries.append(
                {"type": "clue_scene", "start_s": round(start_s, 3), "pose": item.pose.label}
            )
        elif isinstance(item, CaseScreenPlan) and item.kind == "roadmap":
            entries.append(
                {
                    "type": "roadmap",
                    "start_s": round(start_s, 3),
                    "duration_s": round(item.duration_s, 3),
                    "parts": list(item.options),
                }
            )
        elif isinstance(item, CaseScreenPlan) and item.kind == "pov_caption":
            entries.append(
                {
                    "type": "cold_open_caption",
                    "start_s": round(start_s, 3),
                    "duration_s": round(item.duration_s, 3),
                    "caption": item.text,
                }
            )
        elif (
            isinstance(item, CaseScreenPlan)
            and item.kind == "board"
            and item.highlight_new
            and not item.recap
        ):
            entries.append(
                {"type": "board_update", "start_s": round(start_s, 3), "clues": len(item.clues)}
            )
        elif isinstance(item, CaseScreenPlan) and _full_screen(item):
            entry = {
                "type": _full_screen(item),
                "start_s": round(start_s, 3),
                "built_s": item.build_s,
                "duration_s": round(item.duration_s, 3),
            }
            if item.kind == "board":
                entry["clues"] = len(item.clues)
                if item.pov_cold_open is not None:  # the render fails when the card has no room
                    entry["cold_open_card"] = True
            if item.kind == "solution":
                entry["answer"] = [name for _, name in item.answer]
            entries.append(entry)
    return entries


def _cold_open_entry(start_s: float, segment: SegmentSpec, fps: int) -> dict:
    """Times and counts only: the figure's name is the answer, so it is left out (ADR 0023)."""
    cold = segment.pov_cold_open
    assert cold is not None
    entry: dict = {
        "type": "cold_open",
        "mode": cold.mode,
        "kind": cold.kind,
        "start_s": round(start_s, 3),
        "duration_s": round(segment.frames / fps, 3),
    }
    if cold.mode == MASKED:
        entry |= {
            "first_motion_s": cold.card.type_start_s,
            "fits": cold.fits,
            "shared_traits": list(cold.shared_traits),
        }
    return entry


def _case_round_entry(start_s: float, item: CaseRoundPlan) -> dict:
    entry: dict = {
        "type": "puzzle",
        "title": item.title,
        "start_s": round(start_s, 3),
        "grid_id": item.grid.grid_id,
        "size": item.grid.size,
        "spotlights": [
            {
                "target": spotlight.placement.display,
                "placement": _placement(spotlight.placement),
                "start_s": round(start_s + begin, 3),
                "timing_s": {
                    "prompt": spotlight.prompt_s,
                    "countdown": spotlight.countdown_s,
                    "reveal": spotlight.reveal_s,
                },
            }
            for begin, spotlight in zip(item.spotlight_starts_s, item.spotlights, strict=True)
        ],
        "sweep": [target.display for target in item.sweep_targets],
        "sweep_starts_s": round(start_s + item.reveal_start_s, 3),
    }
    if item.guess_s:
        entry["leftover_guess_s"] = {
            "starts": round(start_s + item.guess_start_s, 3),
            "length": item.guess_s,
        }
    if not item.spotlights:
        entry["free_solve_s"] = item.solve_s
    return entry


def round_list_text(plan: EpisodePlan) -> str:
    return json.dumps(round_list(plan), indent=2, ensure_ascii=False) + "\n"
