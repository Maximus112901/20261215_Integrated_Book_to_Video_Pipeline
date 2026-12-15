"""The stages from a book design to a release kit, and when a stage is out of date.

The factory never opens the book database, so a stage is judged only by the files it leaves.
A stage is stale when a file of an earlier stage is newer than its own newest file, or when an
earlier stage is itself stale. Owner steps (upload to KDP or YouTube) leave no file here.
"""

from dataclasses import dataclass
from enum import Enum


class StageState(Enum):
    DONE = "done"
    STALE = "stale"
    MISSING = "missing"


@dataclass(frozen=True)
class StageSpec:
    name: str
    flow: str  # "book" or "video", used only to filter what is shown
    patterns: tuple[str, ...]  # From the repository root. `{slug}` is the book slug.
    after: tuple[str, ...] = ()


@dataclass(frozen=True)
class StageResult:
    name: str
    flow: str
    state: StageState


STAGES = (
    # The print design: everything in the design folder except the video art, which feeds the pack.
    StageSpec(
        "design",
        "book",
        (
            "assets/books/{slug}/*.toml",
            "assets/books/{slug}/*.svg",
            "assets/books/{slug}/interior/**/*",
            "assets/books/{slug}/companion/**/*",
            "book/designs/{slug}/case_notes/**/*",
            "book/designs/{slug}/cold_open/**/*",
        ),
    ),
    StageSpec("video-art", "book", ("assets/books/{slug}/video/**/*",)),
    StageSpec(
        "build",
        "book",
        ("book/out/{slug}/interior.pdf", "book/out/{slug}/cover.pdf", "book/out/{slug}/listing.md"),
        after=("design",),
    ),
    StageSpec(
        "pack",
        "book",
        ("book/out/{slug}/video_pack.json", "book/out/{slug}/video_pack/*.json"),
        after=("build", "video-art"),
    ),
    StageSpec(
        "import",
        "video",
        ("video/input/books/{slug}/video_pack.json", "video/input/books/{slug}/video_pack/*.json"),
        after=("pack",),
    ),
    StageSpec("render", "video", ("video/output/{slug}/*/video.mp4",), after=("import",)),
    StageSpec("release", "video", ("video/output/{slug}/*/release/upload.md",), after=("render",)),
)


def judge_stages(
    specs: tuple[StageSpec, ...], newest: dict[str, float | None]
) -> list[StageResult]:
    """`newest` maps a stage name to the modified time of its newest file, or None if it has none.

    A spec lists its earlier stages in `after`, and the list order puts them first.
    """
    results: dict[str, StageResult] = {}
    for spec in specs:
        own = newest.get(spec.name)
        if own is None:
            state = StageState.MISSING
        elif any(_is_newer_or_stale(newest, results, earlier, own) for earlier in spec.after):
            state = StageState.STALE
        else:
            state = StageState.DONE
        results[spec.name] = StageResult(spec.name, spec.flow, state)
    return list(results.values())


def _is_newer_or_stale(
    newest: dict[str, float | None], results: dict[str, StageResult], earlier: str, own: float
) -> bool:
    earlier_time = newest.get(earlier)
    # A missing earlier stage does not make this one stale: a book may skip a stage.
    if earlier_time is not None and earlier_time > own:
        return True
    return earlier in results and results[earlier].state is StageState.STALE
