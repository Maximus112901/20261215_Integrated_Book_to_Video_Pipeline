"""Strict parser for the quiz episode spec (ADR 0006). The spec is untrusted input.

Built so far: the `standard_word_search` round. The other five round types are rejected by name,
so a spec that uses them fails loudly instead of rendering something wrong.
"""

import re
from collections.abc import Iterable

from pack_contract.book import Book
from pack_contract.errors import PackError
from pack_contract.strict_json import ObjectReader, loads_strict

from kdp_longform.domain.delivery_markers import MarkerError, has_markers, marked_line
from kdp_longform.domain.episode import ActSpec, EpisodeSpec, RoundSpec
from kdp_longform.domain.narration import Line
from kdp_longform.domain.round_plan import LEVELS

AUDIENCES = ("general", "made_for_kids")
ENGAGEMENT_KINDS = ("comment_score", "vote_next_theme")
KNOWN_ROUND_TYPES = (
    "standard_word_search",
    "clue_word_find",
    "anagram_scramble",
    "odd_word_out",
    "mirror_word_find",
    "speed_blitz",
)
BUILT_ROUND_TYPES = ("standard_word_search",)
ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]*")
WORD_PATTERN = re.compile(r"[A-Z]+")
LINE_KEYS = ("intro", "encourage", "reveal")
MAX_LINE_LENGTH = 200
# Limits of the line format. Kokoro reads speeds from 0.5 to 2.0. A longer pause would look like
# a stalled video, and the picture must keep moving (ADR 0008).
MIN_LINE_SPEED, MAX_LINE_SPEED = 0.5, 2.0
MAX_PAUSE_MS = 5000
# The planner writes this marker where text must come from a model or the owner (ADR 0005).
PLACEHOLDER_PREFIX = "TODO:"


def parse_episode_spec(text: str, book: Book, *, allow_placeholders: bool = False) -> EpisodeSpec:
    reader = ObjectReader(loads_strict(text), "$")
    if reader.integer("format_version") != 1:
        raise PackError("$.format_version", "only format_version 1 is supported")
    if reader.text("mode") != "quiz_challenge":
        raise PackError("$.mode", "must be quiz_challenge")
    book_slug = reader.text("book_slug")
    if book_slug != book.slug:
        raise PackError("$.book_slug", f"the spec is for {book_slug!r}, the book is {book.slug!r}")
    spec = EpisodeSpec(
        book_slug=book_slug,
        episode_id=reader.text("episode_id", pattern=ID_PATTERN),
        profile=reader.text("profile"),
        audience=reader.choice("audience", AUDIENCES),
        style_id=reader.text("style_id"),
        seed=reader.integer("seed", minimum=0),
        title=read_line(reader, "title"),
        hook=read_line(reader, "hook"),
        acts=_parse_acts(reader, book),
    )
    reader.finish()
    _check_levels(spec)
    _check_engagement(spec)
    check_repeated_lines(spec.all_lines())
    if not allow_placeholders:
        check_placeholders((spec.title, *spec.all_lines()))
    return spec


def read_line(
    reader: ObjectReader, key: str, *, styled: bool = False, limit: int = MAX_LINE_LENGTH
) -> str:
    """A line of new text. With `styled` it is spoken: it may hold inline markers, or be an object
    with `text`, `speed` and `pause_after_ms`, which give a `Line`. A plain string with no marker
    stays a plain string, so a spec without markers reads as it always did."""
    if styled and reader.is_object(key):
        return _read_styled_line(reader.object(key), limit)
    value = reader.text(key)
    if len(value) > limit:
        raise PackError(f"{reader.path}.{key}", f"must be at most {limit} characters")
    return spoken_line(value, f"{reader.path}.{key}") if styled else value


def spoken_line(value: str, where: str) -> str:
    """A spoken line with its inline markers read (domain/delivery_markers.py). A line with no
    marker stays a plain string."""
    return _marked(value, where) if has_markers(value) else value


def _marked(raw: str, where: str, speed: float | None = None, pause_after_ms: int = 0) -> Line:
    try:
        return marked_line(raw, speed, pause_after_ms)
    except MarkerError as error:
        raise PackError(where, str(error)) from error


def _read_styled_line(item: ObjectReader, limit: int) -> Line:
    text = item.text("text")
    if len(text) > limit:
        raise PackError(f"{item.path}.text", f"must be at most {limit} characters")
    speed = (
        item.number("speed", minimum=MIN_LINE_SPEED, maximum=MAX_LINE_SPEED)
        if item.has("speed")
        else None
    )
    pause = (
        item.integer("pause_after_ms", minimum=0, maximum=MAX_PAUSE_MS)
        if item.has("pause_after_ms")
        else 0
    )
    item.finish()
    return _marked(text, f"{item.path}.text", speed, pause)


def _parse_acts(reader: ObjectReader, book: Book) -> tuple[ActSpec, ...]:
    acts = []
    for act_reader in reader.objects("acts"):
        level = act_reader.choice("level", LEVELS)
        bumper_line = read_line(act_reader, "bumper_line")
        rounds = tuple(_parse_round(item, book) for item in act_reader.objects("rounds"))
        if not rounds:
            raise PackError(f"{act_reader.path}.rounds", "an act needs at least one round")
        kind, line = None, None
        engagement = act_reader.optional_reader("engagement")
        if engagement is not None:
            kind = engagement.choice("kind", ENGAGEMENT_KINDS)
            line = read_line(engagement, "line")
            engagement.finish()
        act_reader.finish()
        acts.append(ActSpec(level, bumper_line, rounds, kind, line))
    if not acts:
        raise PackError("$.acts", "an episode needs at least one act")
    return tuple(acts)


def _parse_round(reader: ObjectReader, book: Book) -> RoundSpec:
    round_id = reader.text("id", pattern=ID_PATTERN)
    round_type = reader.choice("type", KNOWN_ROUND_TYPES)
    if round_type not in BUILT_ROUND_TYPES:
        raise PackError(f"{reader.path}.type", f"{round_type} is not built yet")
    grid_reader = reader.object("grid")
    puzzle_position = grid_reader.integer("puzzle", minimum=1)
    grid_id = grid_reader.text("grid_id")
    grid_reader.finish()
    targets = tuple(reader.texts("targets"))
    lines = _parse_lines(reader)
    reader.finish()
    _check_targets(reader.path, book, puzzle_position, grid_id, targets)
    return RoundSpec(round_id, round_type, puzzle_position, grid_id, targets, lines)


def _parse_lines(reader: ObjectReader) -> dict[str, str]:
    lines_reader = reader.object("lines")
    lines = {}
    for key in LINE_KEYS:
        value = lines_reader.optional_text(key)
        if value is not None:
            if len(value) > MAX_LINE_LENGTH:
                raise PackError(f"{lines_reader.path}.{key}", "line is too long")
            lines[key] = value
    lines_reader.finish()
    return lines


def _check_targets(
    path: str, book: Book, puzzle_position: int, grid_id: str, targets: tuple[str, ...]
) -> None:
    puzzle = next((item for item in book.puzzles if item.position == puzzle_position), None)
    if puzzle is None:
        raise PackError(f"{path}.grid.puzzle", f"the book has no puzzle {puzzle_position}")
    grid = next((item for item in puzzle.grids if item.grid_id == grid_id), None)
    if grid is None or grid.source != "video":
        raise PackError(
            f"{path}.grid.grid_id", f"puzzle {puzzle_position} has no video grid {grid_id}"
        )
    if not targets:
        raise PackError(f"{path}.targets", "a round needs at least one target")
    if len(set(targets)) != len(targets):
        raise PackError(f"{path}.targets", "a target is listed twice")
    placed = {placement.word for placement in grid.placements}
    for i, word in enumerate(targets):
        if WORD_PATTERN.fullmatch(word) is None:
            raise PackError(f"{path}.targets[{i}]", "use the grid form: capital letters, no spaces")
        if word not in placed:
            raise PackError(f"{path}.targets[{i}]", f"{word} has no placement in grid {grid_id}")


def _check_levels(spec: EpisodeSpec) -> None:
    positions = [LEVELS.index(act.level) for act in spec.acts]
    if positions != sorted(set(positions)):
        raise PackError("$.acts", f"levels must rise in the order {', '.join(LEVELS)}, once each")


def _check_engagement(spec: EpisodeSpec) -> None:
    if spec.audience != "made_for_kids":
        return
    for i, act in enumerate(spec.acts):
        if act.engagement_kind is not None:
            raise PackError(
                f"$.acts[{i}].engagement", "a made_for_kids episode has no comment prompt"
            )


def check_repeated_lines(lines: Iterable[str]) -> None:
    seen: set[str] = set()
    for line in lines:
        key = " ".join(line.lower().split())
        if key in seen:
            raise PackError("$", f"the line {line!r} is used twice in one episode")
        seen.add(key)


def count_placeholders(lines: Iterable[str]) -> int:
    return sum(line.startswith(PLACEHOLDER_PREFIX) for line in lines)


def check_placeholders(lines: Iterable[str]) -> None:
    for line in lines:
        if line.startswith(PLACEHOLDER_PREFIX):
            raise PackError("$", f"the line {line!r} is still a placeholder: write the text first")
