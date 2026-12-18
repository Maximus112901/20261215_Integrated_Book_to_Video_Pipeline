"""Strict parser for the case file episode spec (ADR 0009). The spec is untrusted input.

It holds only new text: title, hook, outro line, the narration lines (Q5 plan) and the spoken
sound words. All story text comes from the pack.
"""

import re

from pack_contract.book import Book, Grid, Puzzle
from pack_contract.character import Character
from pack_contract.errors import PackError
from pack_contract.story import Mystery, says_name
from pack_contract.strict_json import ObjectReader, loads_strict

from kdp_longform.application.acts_block import check_acts_rounds, read_acts, read_lines
from kdp_longform.application.case_break import odd_one_out_index
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.episode_spec import (
    AUDIENCES,
    ID_PATTERN,
    check_placeholders,
    check_repeated_lines,
    read_line,
    spoken_line,
)
from kdp_longform.application.mini_games import CLUE_GAMES, WORD_GAMES, build_game, check_placed
from kdp_longform.application.moment_block import read_moments
from kdp_longform.application.pov_cold_open_block import read_pov_cold_open
from kdp_longform.domain.case_episode import (
    BEAT_RETOLD_PREFIX,
    BREAK_LINE_KEYS,
    BREAK_TYPES,
    EPISODE_LINE_KEYS,
    RETOLD_FIXED_KEYS,
    ROUND_LINE_KEYS,
    SPOTLIGHT_LINE_KEYS,
    BreakChoice,
    CaseEpisodeSpec,
    CaseRoundChoice,
    Hunch,
    RevealChoice,
    SceneChoice,
    SpotlightChoice,
)
from kdp_longform.domain.moment import Moment, MomentRules
from kdp_longform.domain.narration import FOLEY_SOUNDS

MODE = "case_file"
PROFILE = "case_file"
# A sound word replaces a short effect. A sentence would run into the next event.
MAX_SOUND_WORD_LENGTH = 20
# A retelling replaces pack text, which is longer than a host line (the solution story).
MAX_RETOLD_LENGTH = 600
# A reveal line says one deduction. The retelling limit is too long for it.
MAX_REVEAL_LINE_LENGTH = 300
# A caption shows over the scene for a few seconds, so it must be short (ADR 0023).
MAX_CAPTION_LENGTH = 70
# A countdown longer than this leaves the picture waiting.
MAX_TIMER_S = 60
# A made_for_kids video has no comment prompt (CLAUDE.md, audience rule).
COMMENT_PROMPT = re.compile(r"\bcomment", re.IGNORECASE)


def parse_case_spec(
    text: str,
    book: Book,
    *,
    allow_placeholders: bool = False,
    moment_rules: MomentRules | None = None,
) -> CaseEpisodeSpec:
    reader = ObjectReader(loads_strict(text), "$")
    if reader.integer("format_version") != 1:
        raise PackError("$.format_version", "only format_version 1 is supported")
    if reader.text("mode") != MODE:
        raise PackError("$.mode", f"must be {MODE}")
    book_slug = reader.text("book_slug")
    if book_slug != book.slug:
        raise PackError("$.book_slug", f"the spec is for {book_slug!r}, the book is {book.slug!r}")
    episode_id = reader.text("episode_id", pattern=ID_PATTERN)
    profile = reader.choice("profile", (PROFILE,))
    audience = reader.choice("audience", AUDIENCES)
    style_id = reader.text("style_id", pattern=ID_PATTERN)  # it names a file in config/themes/
    seed = reader.integer("seed", minimum=0)
    mystery = reader.integer("mystery", minimum=1)
    title = read_line(reader, "title")
    hook = read_line(reader, "hook", styled=True)
    found, puzzles = find_mystery(book, mystery)
    rounds = _parse_rounds(reader, puzzles, book.detective)
    breaks = _parse_breaks(reader, rounds, puzzles, book, found, seed)
    hunch = _read_hunch(reader, found, puzzles)
    lines = reader.object("lines")
    outro_line = read_line(lines, "outro", styled=True)
    host_lines = _read_lines(lines, EPISODE_LINE_KEYS)
    lines.finish()
    sound_words = _read_sound_words(reader)
    retold = _read_retold(reader, found, puzzles)
    if reader.has("cold_open"):
        raise PackError(
            "$.cold_open",
            "the ADR 0022 silhouette cold open is removed (ADR 0023 Run B); "
            "write a pov_cold_open block and a case fact sheet instead",
        )
    pov_cold_open = read_pov_cold_open(reader, found)
    reveal = _read_reveal(reader, found)
    acts = read_acts(reader, found, puzzles)
    moments = _read_moments(reader, book, found, host_lines, moment_rules)
    # A line that a moment says is said, so the acts structure does not refuse it as unused.
    in_moments = {key for moment in moments for key in moment.lines}
    screen_lines = {key: line for key, line in host_lines.items() if key not in in_moments}
    check_acts_rounds(acts, rounds, screen_lines, retold, pov_cold_open, reveal)
    reader.finish()
    if pov_cold_open is not None and "discovery" in host_lines:
        # The cold open is the opening. A discovery line would open a second time.
        raise PackError("$.lines.discovery", "a spec with a pov_cold_open block has no discovery")
    if pov_cold_open is not None and "opening" in retold:
        # The POV cold open replaces the told story opening (ADR 0023).
        raise PackError("$.retold.opening", "a spec with a pov_cold_open block has no told opening")
    spec = CaseEpisodeSpec(
        book_slug=book_slug,
        episode_id=episode_id,
        profile=profile,
        audience=audience,
        style_id=style_id,
        seed=seed,
        mystery=mystery,
        title=title,
        hook=hook,
        rounds=rounds,
        outro_line=outro_line,
        lines=host_lines,
        sound_words=sound_words,
        breaks=breaks,
        retold=retold,
        hunch=hunch,
        pov_cold_open=pov_cold_open,
        reveal=reveal,
        moments=moments,
        acts=acts,
    )
    if audience == "made_for_kids":
        for line in spec.all_lines():
            if COMMENT_PROMPT.search(line):
                raise PackError("$", f"a made_for_kids episode has no comment prompt: {line!r}")
    check_repeated_lines(spec.all_lines())
    if not allow_placeholders:
        check_placeholders((spec.title, *spec.all_lines()))
    return spec


def _parse_rounds(
    reader: ObjectReader, puzzles: list[Puzzle], detective: Character | None
) -> tuple[CaseRoundChoice, ...]:
    """Exactly the puzzles of the mystery, in book order. So no other mystery can enter."""
    rounds = []
    for item in reader.objects("rounds"):
        position = item.integer("puzzle", minimum=1)
        grid_id = item.text("grid_id")
        lines = item.object("lines")
        spoken = _read_lines(lines, ROUND_LINE_KEYS)
        lines.finish()
        spotlights = _read_spotlights(item, position)
        leftover = item.boolean("leftover_guess") if item.has("leftover_guess") else False
        if "guess" in spoken and not leftover:
            raise PackError(f"{lines.path}.guess", "a guess line needs leftover_guess: true")
        if spotlights and "nudge" in spoken:
            # The nudge is said halfway through a free solve. A spotlight round has none.
            raise PackError(f"{lines.path}.nudge", "a round with spotlights has no nudge line")
        scene = _read_scene(item, detective)
        evidence = read_lines(item, "evidence", 1, 3) if item.has("evidence") else ()
        timer_s = item.integer("timer_s", minimum=1) if item.has("timer_s") else 0
        if timer_s > MAX_TIMER_S:
            raise PackError(f"{item.path}.timer_s", f"must be at most {MAX_TIMER_S}")
        item.finish()
        rounds.append(
            CaseRoundChoice(
                position, grid_id, spoken, spotlights, leftover, scene, evidence, timer_s
            )
        )
    wanted = [puzzle.position for puzzle in puzzles]
    given = [choice.puzzle for choice in rounds]
    if given != wanted:
        raise PackError("$.rounds", f"must be the puzzles {wanted} in order, got {given}")
    for i, (choice, puzzle) in enumerate(zip(rounds, puzzles, strict=True)):
        # A printed grid is allowed since 2026-12-07: the video then matches the book. The book
        # cap on printed grids is checked by `generate` (application/printed_grid_cap.py).
        grid = next((g for g in puzzle.grids if g.grid_id == choice.grid_id), None)
        if grid is None:
            raise PackError(
                f"$.rounds[{i}].grid_id",
                f"puzzle {puzzle.position} has no grid {choice.grid_id}",
            )
        _check_spotlights(choice, grid, f"$.rounds[{i}].spotlights")
    return tuple(rounds)


def _read_scene(item: ObjectReader, detective: Character | None) -> SceneChoice | None:
    """The face and the pose must be ones that the pack's detective has."""
    scene = item.optional_reader("scene")
    if scene is None:
        return None
    faces = tuple(face.name for face in detective.expressions) if detective else ()
    poses = tuple(pose.name for pose in detective.poses) if detective else ()
    if not faces or not poses:
        raise PackError(scene.path, "the pack's detective has no poses and faces to choose from")
    chosen = SceneChoice(scene.choice("expression", faces), scene.choice("pose", poses))
    scene.finish()
    return chosen


def _read_reveal(reader: ObjectReader, mystery: Mystery) -> RevealChoice | None:
    """The reveal block. Its counts follow the pack, so a line always has a clue or a step to
    stand on, and a herring or a step never goes unexplained."""
    item = reader.optional_reader("reveal")
    if item is None:
        return None
    if not mystery.steps and not mystery.herrings:
        raise PackError(item.path, "the pack's mystery has no steps and no herrings to reveal")
    words = read_line(item, "words", styled=True)
    cleared = _read_counted(item, "cleared", len(mystery.herrings), "herring")
    steps = _read_counted(item, "steps", len(mystery.steps), "step")
    rebuild = read_line(item, "rebuild", styled=True)
    item.finish()
    return RevealChoice(words, cleared, steps, rebuild)


def _read_counted(item: ObjectReader, key: str, count: int, what: str) -> tuple[str, ...]:
    lines = tuple(item.texts(key)) if count or item.has(key) else ()
    if len(lines) != count:
        raise PackError(f"{item.path}.{key}", f"needs {count} lines, one per {what}")
    for line in lines:
        if len(line) > MAX_REVEAL_LINE_LENGTH:
            raise PackError(f"{item.path}.{key}", f"a line is over {MAX_REVEAL_LINE_LENGTH} chars")
    return tuple(spoken_line(line, f"{item.path}.{key}") for line in lines)


def _read_hunch(reader: ObjectReader, mystery: Mystery, puzzles: list[Puzzle]) -> Hunch | None:
    item = reader.optional_reader("hunch")
    if item is None:
        return None
    suspect = item.choice("suspect", mystery.suspects)
    after = item.integer("after_puzzle", minimum=1)
    item.finish()
    if after not in [puzzle.position for puzzle in puzzles]:
        raise PackError(f"{item.path}.after_puzzle", f"the mystery has no puzzle {after}")
    return Hunch(suspect, after)


def _parse_breaks(
    reader: ObjectReader,
    rounds: tuple[CaseRoundChoice, ...],
    puzzles: list[Puzzle],
    book: Book,
    mystery: Mystery,
    seed: int,
) -> tuple[BreakChoice, ...]:
    """Break games, in video order. One break of a type follows a puzzle at most once."""
    if not reader.has("breaks"):
        return ()
    breaks, seen = [], set()
    for i, item in enumerate(reader.objects("breaks")):
        where = f"$.breaks[{i}]"
        kind = item.choice("type", BREAK_TYPES)
        after = item.integer("after_puzzle", minimum=1)
        options = tuple(item.texts("options")) if kind == "odd_one_out" else ()
        named = kind in ("coordinate", *WORD_GAMES)
        spelled = kind == "spot_difference" and item.has("word")  # older specs have none
        word = item.text("word") if named or spelled else ""
        clue = item.integer("clue", minimum=1) if kind in CLUE_GAMES else 0
        lines = item.optional_reader("lines")
        spoken = {}
        if lines is not None:
            spoken = _read_lines(lines, BREAK_LINE_KEYS)
            lines.finish()
        item.finish()
        index = next((n for n, choice in enumerate(rounds) if choice.puzzle == after), None)
        if index is None:
            raise PackError(f"{where}.after_puzzle", f"the mystery has no puzzle {after}")
        if (kind, after) in seen:
            raise PackError(where, f"two {kind} breaks follow puzzle {after}")
        seen.add((kind, after))
        grid = next(g for g in puzzles[index].grids if g.grid_id == rounds[index].grid_id)
        spotlit = {spotlight.word for spotlight in rounds[index].spotlights}
        if kind == "spot_difference" and word in spotlit:
            raise PackError(f"{where}.word", f"{word!r} was already a timed word of puzzle {after}")
        if kind == "odd_one_out":
            odd_one_out_index(book, puzzles[index], grid, options, f"{where}.options")
        elif kind == "coordinate":
            check_placed(word, grid, where)
        else:
            build_game(
                kind,
                mystery,
                puzzles,
                index,
                grid,
                seed=seed,
                clue_puzzle=clue,
                word=word,
                where=where,
            )
        breaks.append(BreakChoice(kind, after, options, word, spoken, clue))
    return tuple(sorted(breaks, key=lambda choice: choice.after_puzzle))


def _read_spotlights(item: ObjectReader, position: int) -> tuple[SpotlightChoice, ...]:
    if not item.has("spotlights"):
        return ()
    chosen = []
    for entry in item.objects("spotlights"):
        word = entry.text("word")
        lines = entry.optional_reader("lines")
        spoken = {}
        if lines is not None:
            spoken = _read_lines(lines, SPOTLIGHT_LINE_KEYS)
            lines.finish()
        entry.finish()
        chosen.append(SpotlightChoice(word, spoken))
    if not chosen:
        raise PackError(f"$.rounds[puzzle {position}].spotlights", "must list a word, or be absent")
    return tuple(chosen)


def _check_spotlights(choice: CaseRoundChoice, grid: Grid, where: str) -> None:
    """A spotlight answer must be a word that the pack placed in this grid. The missing word is
    in no grid, and the unused cells hide it, so it can never be one."""
    placed = {placement.display for placement in grid.placements}
    seen: set[str] = set()
    for i, spotlight in enumerate(choice.spotlights):
        if spotlight.word not in placed:
            raise PackError(
                f"{where}[{i}].word", f"{spotlight.word!r} is not a placed word of {grid.grid_id}"
            )
        if spotlight.word in seen:
            raise PackError(f"{where}[{i}].word", f"{spotlight.word!r} is listed twice")
        seen.add(spotlight.word)


def _read_sound_words(reader: ObjectReader) -> dict[str, str]:
    words = reader.optional_reader("sound_words")
    if words is None:
        return {}
    spoken = _read_lines(words, FOLEY_SOUNDS)
    words.finish()
    for sound, word in spoken.items():
        if len(word) > MAX_SOUND_WORD_LENGTH:
            raise PackError(
                f"$.sound_words.{sound}", f"must be at most {MAX_SOUND_WORD_LENGTH} characters"
            )
    return spoken


def retold_sources(mystery: Mystery, puzzles: list[Puzzle]) -> dict[str, str]:
    """The pack text that each retold key replaces, in the order the video says it."""
    sources = {"opening": mystery.opening or ""}
    sources.update(
        {f"{BEAT_RETOLD_PREFIX}{i}": beat for i, beat in enumerate(mystery.beats or (), 1)}
    )
    for number, hint in enumerate(mystery.hints[:2], start=1):
        sources[f"hint_{number}"] = hint
    sources["answer"] = mystery.hints[-1]
    sources["reveal"] = mystery.reveal or ""
    return {key: text for key, text in sources.items() if text}


def _read_retold(reader: ObjectReader, mystery: Mystery, puzzles: list[Puzzle]) -> dict[str, str]:
    """First-person narration for pack text (ADR 0014). A retelling must still say every name
    of the mystery that its source says. This catches a dropped fact. It cannot catch an added
    fact or a changed meaning: the owner's read of `story-review.md` does."""
    retold = reader.optional_reader("retold")
    if retold is None:
        return {}
    sources = retold_sources(mystery, puzzles)
    for key in RETOLD_FIXED_KEYS:
        if retold.has(key) and key not in sources:
            raise PackError(f"{retold.path}.{key}", "the pack has no text for this key")
    names = (*mystery.suspects, *mystery.places, *mystery.items)
    spoken = {}
    for key, source in sources.items():
        if not retold.has(key):
            continue
        line = read_line(retold, key, styled=True, limit=MAX_RETOLD_LENGTH)
        missing = [name for name in names if says_name(source, name) and not says_name(line, name)]
        if missing:
            raise PackError(f"{retold.path}.{key}", f"the retelling drops {', '.join(missing)}")
        spoken[key] = line
    retold.finish()
    return spoken


def _read_lines(reader: ObjectReader, keys: tuple[str, ...]) -> dict[str, str]:
    return {key: read_line(reader, key, styled=True) for key in keys if reader.has(key)}


def _read_moments(
    reader: ObjectReader,
    book: Book,
    found: Mystery,
    host_lines: dict[str, str],
    rules: MomentRules | None,
) -> tuple[Moment, ...]:
    if not reader.has("moments"):
        return ()
    if rules is None:
        raise PackError("$.moments", "the moment rules (config/moments.toml) were not given")
    moments = read_moments(reader, book, found, rules)
    for moment in moments:
        for key in moment.lines:
            if key not in host_lines:
                raise PackError("$.moments", f"{moment.moment_id}: line {key!r} is not in $.lines")
    return moments
