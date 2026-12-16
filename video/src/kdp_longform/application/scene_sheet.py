"""`scenes.md`: what each scene says, and which keys of the episode spec change it.

The lines come from the plan, so they are what the video says. The keys of a spoken line are
found by its text in the spec. The keys that draw a screen follow from the chapter title.
"""

from collections.abc import Iterator, Mapping, Sequence

from pack_contract.strict_json import loads_strict

from kdp_longform.application.case_planner import (
    BOARD_TITLE,
    COORDINATE_TITLE,
    ODD_TITLE,
    REVEAL_TITLE,
    WHO_TITLE,
)
from kdp_longform.application.chapters import format_timestamp
from kdp_longform.application.episode_spec import spoken_line
from kdp_longform.application.scenes import Scene
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.line_id import line_id
from kdp_longform.domain.mini_game import GAME_TITLES

BREAK_OF_TITLE = {
    ODD_TITLE: "odd_one_out",
    COORDINATE_TITLE: "coordinate",
    **{title: kind for kind, title in GAME_TITLES.items()},
}
OPENING_KEYS = (
    "hook",
    "lines.cold_open",
    "lines.discovery",
    "lines.intro",
    "lines.proof",
    "lines.plan",
    "retold.opening",
)
# What follows the solution has no chapter of its own, so it belongs to the last scene.
CLOSING_KEYS = ("lines.teaser_book", "lines.ranks", "lines.verdict", "lines.outro")


def spec_lines(data: object, path: str = "") -> Iterator[tuple[str, str]]:
    """Every string of the spec with its key path. A line object counts as one line."""
    if isinstance(data, str):
        yield path, data
    elif isinstance(data, list):
        for number, item in enumerate(data):
            yield from spec_lines(item, f"{path}[{number}]")
    elif isinstance(data, dict):
        if isinstance(data.get("text"), str):
            yield path, data["text"]
            return
        for key, item in data.items():
            yield from spec_lines(item, f"{path}.{key}" if path else key)


def scene_keys(data: Mapping, scenes: Sequence[Scene], plan: EpisodePlan) -> list[list[str]]:
    """The spec keys that draw each scene, apart from those found by a spoken line."""
    rounds = data.get("rounds", [])
    breaks = data.get("breaks", [])
    hunch = data.get("hunch", {})
    pov = _scenes_with_pov(scenes, plan)
    puzzle = 0  # the number in the video of the last puzzle scene
    found = []
    for scene in scenes:
        title, keys = scene.title, []
        if title == "Opening":
            keys += OPENING_KEYS
        elif title.startswith("Puzzle "):
            puzzle = int(title.removeprefix("Puzzle "))
            keys += [f"rounds[{puzzle - 1}]", f"retold.beat_{puzzle}"]
            if hunch and hunch.get("after_puzzle") == rounds[puzzle - 1]["puzzle"]:
                keys.append("hunch")
        elif title in BREAK_OF_TITLE:
            keys += [
                f"breaks[{number}]"
                for number, item in enumerate(breaks)
                if item["type"] == BREAK_OF_TITLE[title]
                and item["after_puzzle"] == rounds[puzzle - 1]["puzzle"]
            ]
        elif title == BOARD_TITLE:
            keys.append("lines.board")
        elif title.startswith("Hint "):
            number = title.removeprefix("Hint ")
            keys += [f"lines.hint_{number}", f"retold.hint_{number}"]
        elif title == WHO_TITLE:
            keys += ["lines.who", "lines.solution"]
        elif title == REVEAL_TITLE:
            keys.append("reveal")
        elif title == "Solution":
            keys += ["lines.solution", "retold.answer", "retold.reveal", "reveal.rebuild"]
        if scene.number in pov:
            keys.append("pov_cold_open")
        if scene.number == len(scenes):
            keys += CLOSING_KEYS
        found.append(keys)
    return found


def _scenes_with_pov(scenes: Sequence[Scene], plan: EpisodePlan) -> set[int]:
    elapsed, found = 0, set()
    for segment in plan.segments:
        if segment.kind == "pov_cold_open":
            found |= {scene.number for scene in scenes if scene.holds(elapsed / plan.fps)}
        elapsed += segment.frames
    return found


def sheet_text(
    spec_text: str,
    plan: EpisodePlan,
    scenes: Sequence[Scene],
    pack_lines: Mapping[str, str],
) -> str:
    """`pack_lines` maps each `retold` key to the pack text that it replaces."""
    data = loads_strict(spec_text)
    by_text: dict[str, str] = {}
    for path, raw in spec_lines(data):
        by_text.setdefault(str(spoken_line(raw, path)), path)
    for key, source in pack_lines.items():
        by_text.setdefault(source, f"pack text, replaced by retold.{key}")
    parts = [
        "# Scenes",
        "",
        "A scene is one chapter. Name a scene and the change.",
        "`title`, `style_id`, `seed` and `sound_words` are not of one scene: a change there can "
        "change many scenes.",
    ]
    for scene, keys in zip(scenes, scene_keys(data, scenes, plan), strict=True):
        parts += [
            "",
            f"## {scene.number:02d}. {scene.title}",
            "",
            f"{format_timestamp(scene.start_s)} to {format_timestamp(scene.end_s)} · "
            f"[{scene.file_name}]({scene.file_name})",
            "",
            "Screen keys: " + (", ".join(f"`{key}`" for key in keys) or "none"),
            "",
        ]
        said = [cue for cue in plan.cues if scene.holds(cue.start_s)]
        if not said:
            parts.append("No spoken line.")
            continue
        parts += ["| Line ID | Spec key | Spoken line |", "|---|---|---|"]
        for cue in said:
            text = " ".join(str(cue.text).split()).replace("|", "\\|")
            key = by_text.get(str(cue.text), "written by the tool")
            parts.append(f"| `{line_id(cue.text)}` | {key} | {text} |")
    return "\n".join(parts) + "\n"
