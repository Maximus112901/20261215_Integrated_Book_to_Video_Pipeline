"""The release checks of the killer's POV cold open (ADR 0023, Run B).

They read the round list and the spec, never a file. The round list holds no name of the figure:
the masked entries carry only counts, so the fairness check is `fits` — how many suspects a
masked frame cannot tell apart from the figure in the parts it shows. Whether the scene looks
violent is the owner's call: the human checklist asks for it.
"""

from collections.abc import Sequence

from kdp_longform.application.release_qa import FAIL, PASS, Check
from kdp_longform.domain.case_episode import PovColdOpenChoice
from kdp_longform.domain.cold_open import VIOLENCE_WORDS, banned_words
from kdp_longform.domain.cold_open_plan import FLASH, MASKED, UNMASKED
from kdp_longform.domain.settings import PovColdOpenSettings

CHECKLIST_LINE = (
    "Cold open: only the POV figure's mouth, hands and shared outline show; no harm is shown "
    "or said, and nothing is blurred or pixelated (ADR 0023)"
)


def scene_entry(rounds: Sequence[dict]) -> dict | None:
    """The round-list entry of the masked cold open, or None for a video without one."""
    scenes = _entries(rounds, MASKED)
    return scenes[0] if scenes else None


def _entries(rounds: Sequence[dict], mode: str) -> list[dict]:
    return [
        entry for entry in rounds if entry.get("type") == "cold_open" and entry.get("mode") == mode
    ]


def cold_open_checks(
    choice: PovColdOpenChoice,
    rounds: Sequence[dict],
    suspects: int,
    rules: PovColdOpenSettings,
    first_puzzle_deadline_s: float,
) -> list[Check]:
    """FAIL on each fault the brief lists: a missing or mistimed masked open, a mask that would
    single the figure out, a violence word, a missing board card, flash or replay (and its
    caption for a fake-out), and a late first puzzle."""
    scenes = _entries(rounds, MASKED)
    if len(scenes) != 1:
        found = f"{len(scenes)} masked cold opens"
        return [Check("Cold open", FAIL, f"the round list has {found}: run `generate` again")]
    scene = scenes[0]
    timing = []
    if not rules.min_s <= scene["duration_s"] <= rules.max_s:
        timing.append(
            f"the masked cold open lasts {scene['duration_s']:g} s, not "
            f"{rules.min_s:g} to {rules.max_s:g} s"
        )
    if scene["first_motion_s"] > rules.beat_s[0]:
        timing.append(f"first motion at {scene['first_motion_s']:g} s, after beat 0")
    unfair = ""
    if scene.get("fits", 0) < 2:
        unfair = (
            f"a masked frame fits {scene.get('fits', 0)} of {suspects} suspects: "
            "it would single the figure out"
        )
    violent = banned_words(choice.texts(), VIOLENCE_WORDS)
    visits = []
    if not any(
        entry.get("cold_open_card") for entry in rounds if entry.get("type") == "case_board"
    ):
        visits.append("the case board has no cold open card")
    if not _entries(rounds, FLASH):
        visits.append("no flash at the middle puzzle")
    if not _entries(rounds, UNMASKED):
        visits.append("no unmasked replay before the solution")
    if scene.get("kind") == "fake_out" and not any(
        entry.get("type") == "cold_open_caption" for entry in rounds
    ):
        visits.append("a fake-out replay has no caption screen")
    puzzle = next((entry for entry in rounds if entry.get("type") == "puzzle"), None)
    late = puzzle is None or puzzle["start_s"] > first_puzzle_deadline_s
    started = "never" if puzzle is None else f"at {puzzle['start_s']:.0f} s"
    return [
        Check(
            "Cold open timing",
            FAIL if timing else PASS,
            "; ".join(timing) or f"{scene['duration_s']:g} s, typing from the first beat",
        ),
        Check(
            "Cold open mask is fair",
            FAIL if unfair else PASS,
            unfair
            or f"masked frames fit {scene['fits']} of {suspects} suspects "
            f"({scene.get('kind', '')} cold open)",
        ),
        Check(
            "Cold open words",
            FAIL if violent else PASS,
            f"violence words: {', '.join(violent)}" if violent else "no violence word",
        ),
        Check(
            "Cold open return visits",
            FAIL if visits else PASS,
            "; ".join(visits) or "board card, flash and replay",
        ),
        Check(
            "First puzzle in time",
            FAIL if late else PASS,
            f"puzzle 1 starts {started}, deadline {first_puzzle_deadline_s:g} s",
        ),
    ]
