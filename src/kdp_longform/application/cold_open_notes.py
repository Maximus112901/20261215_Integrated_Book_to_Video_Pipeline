"""The owner's notes on a POV cold open: `cases/<case_slug>/cold-open-notes.md` and the cold
open section of `fair-play.md` (ADR 0023). Both give the answer away. Pure text from the plan.
"""

from collections.abc import Sequence

from kdp_longform.application.chapters import format_timestamp
from kdp_longform.domain.case_episode import PovColdOpenChoice
from kdp_longform.domain.cold_open_facts import CULPRIT
from kdp_longform.domain.cold_open_plan import COLD_OPEN_TYPE, PovColdOpenPlan
from kdp_longform.domain.cold_open_timeline import pov_beats, sting_start_s
from kdp_longform.domain.settings import PovColdOpenSettings
from kdp_longform.domain.story import says_name


def planted_clue(planted: str, sentences: Sequence[str]) -> int | None:
    """The puzzle (1 is the first) whose clue names `planted`, or None. Kept for the notes of
    older cases; a POV cold open plants no detail of its own."""
    for index, sentence in enumerate(sentences):
        if says_name(sentence, planted):
            return index + 1
    return None


def fair_play_lines(cold: PovColdOpenPlan, sentences: Sequence[str]) -> list[str]:
    """The cold open section of `fair-play.md` that `generate` writes: who the POV is."""
    del sentences  # the mask's fairness needs no clue sentence: the traits are shared by design
    who = "the culprit" if cold.kind == CULPRIT else f"{cold.pov_figure}, a fake-out suspect"
    lines = [
        f"- The cold open is the POV of {who}: {cold.pov_figure}.",
        f"- Masked frames show only shared traits ({', '.join(cold.shared_traits)}), which fit "
        f"{cold.fits} suspects in the parts a frame shows.",
        f"- Beat 1 frames {cold.frame_target}, who is innocent.",
    ]
    if cold.caption:
        lines.append(f"- The replay's caption: {cold.caption}")
    return lines


def fair_play_lines_from_round(entry: dict) -> list[str]:
    """The same section from `rounds.json`, which `release` reads. It holds counts, no names."""
    return [
        f"- The masked POV cold open ({entry['kind']}) fits {entry['fits']} suspects "
        "in the parts its frames show.",
    ]


def cold_open_text(
    cold: PovColdOpenPlan,
    start_s: float,
    choice: PovColdOpenChoice,
    settings: PovColdOpenSettings,
) -> str:
    beats = pov_beats(settings)

    def at(seconds: float) -> str:
        return format_timestamp(start_s + seconds)

    rows = [
        (f"Beat 0: the location card ({cold.location} · {cold.time})", beats[0].start_s),
        *[(f"Beat {line.beat}: {line.text!r}", line.type_start_s) for line in cold.lines],
        ("The title sting", sting_start_s(settings)),
        ("End: the detective's first line follows on the roadmap", cold.duration_s),
    ]
    lines = [
        f"# Cold open: {cold.pov_figure}",
        "",
        "This file gives the answer away. Written by `kdp_longform generate` (ADR 0023).",
        "",
        f"- Type: {COLD_OPEN_TYPE} ({cold.kind}).",
        f"- Location and time: {cold.location} · {cold.time}.",
        f"- Frame target (blamed in beat 1, innocent): {cold.frame_target}.",
        f"- Shared traits a masked frame may show: {', '.join(cold.shared_traits)} "
        f"(they fit {cold.fits} suspects).",
        f"- Detective line: {choice.detective_line}",
    ]
    if cold.caption:
        lines.append(f"- Fake-out caption: {cold.caption}")
    lines += [
        "",
        "| Beat | At |",
        "|---|---|",
        *[f"| {name} | {at(seconds)} |" for name, seconds in rows],
    ]
    return "\n".join(lines) + "\n"
