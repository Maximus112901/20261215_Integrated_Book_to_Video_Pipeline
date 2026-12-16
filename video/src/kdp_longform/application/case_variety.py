"""The rules that keep one case video unlike the last, and a book's own cases in the book
(ADR 0016). `generate` checks the book rules. `release` checks all of them.

`history` is the release log without this video, oldest first.
"""

import re

from pack_contract.book import Book
from pack_contract.story import says_name

from kdp_longform.application.case_theme import BookTheme, ContrastResult
from kdp_longform.application.release_qa import FAIL, PASS, WARN, Check
from kdp_longform.domain.case_episode import BEAT_RETOLD_PREFIX, CaseEpisodeSpec

NUMBER_WORDS = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen", "twenty",
)  # fmt: skip
GAMES_PER_VIDEO = (3, 4)  # how many different game types one video has
MAX_SHARED_GAMES = 2
GAME_LOOKBACK = 3


def games_of(spec: CaseEpisodeSpec) -> list[str]:
    """The game types in the order the video plays them."""
    order = {choice.puzzle: index for index, choice in enumerate(spec.rounds)}
    return [item.type for item in sorted(spec.breaks, key=lambda item: order[item.after_puzzle])]


def book_only_count(book: Book, book_theme: BookTheme) -> int:
    if book.book_only_remaining is not None:
        return book.book_only_remaining
    return max(0, book.total_mysteries - book_theme.max_video_cases)


def cap_problems(
    slug: str, mystery: int, book_theme: BookTheme, history: list[dict[str, str]]
) -> list[str]:
    filmed = {row.get("mystery", "") for row in history if row["slug"] == slug} - {""}
    problems = []
    if book_theme.video_mysteries and mystery not in book_theme.video_mysteries:
        problems.append(f"case {mystery} of this book is book-only")
    if len(filmed | {str(mystery)}) > book_theme.max_video_cases:
        problems.append(f"the book is over its cap of {book_theme.max_video_cases} filmed cases")
    return problems


def _says(text: str, phrase: str) -> bool:
    return (
        re.search(rf"(?<![A-Za-z]){re.escape(phrase)}(?![A-Za-z])", text, re.IGNORECASE) is not None
    )


def _filmed_mysteries(spec: CaseEpisodeSpec, book_theme: BookTheme) -> set[int]:
    return set(book_theme.video_mysteries) | {spec.mystery}


def leak_problems(
    book: Book, spec: CaseEpisodeSpec, book_theme: BookTheme, said: list[str]
) -> list[str]:
    """Words and solutions of book-only cases that would reach this video. `said` is every text
    the video speaks or shows that the spec supplies."""
    if book.story is None:
        return []
    filmed = _filmed_mysteries(spec, book_theme)
    if not book_theme.video_mysteries:  # not chosen yet: only this case counts as filmed
        filmed = {spec.mystery}
    shown = {
        placed.word
        for puzzle in book.puzzles
        if puzzle.case and puzzle.case.mystery in filmed
        for grid in puzzle.grids
        for placed in grid.placements
    }
    hidden = {
        placed.word
        for puzzle in book.puzzles
        if puzzle.case and puzzle.case.mystery not in filmed
        for grid in puzzle.grids
        for placed in grid.placements
    } - shown
    problems = []
    for item in spec.breaks:
        for option in item.options:
            if "".join(c for c in option.upper() if c.isalpha()) in hidden:
                problems.append(f"{option!r} is a word of a book-only case")
    ours = book.story.mystery(spec.mystery)
    if ours is None:
        return [*problems, f"the book has no mystery {spec.mystery}"]
    known = {name.casefold() for name in (*ours.suspects, *ours.places, *ours.items)}
    for mystery in book.story.mysteries:
        if mystery.number in filmed:
            continue
        solution = mystery.solution
        for name in (solution.culprit, solution.place, solution.item):
            if name.casefold() not in known and any(_says(text, name) for text in said):
                problems.append(f"the script says {name!r}, from the solution of a book-only case")
    return problems


def teaser_problems(book: Book, spec: CaseEpisodeSpec, book_theme: BookTheme) -> list[str]:
    count = book_only_count(book, book_theme)
    if not count:
        return []
    wanted = [str(count)]
    if count < len(NUMBER_WORDS):
        wanted.append(NUMBER_WORDS[count])
    problems = []
    # `teaser_book` is spoken at the mention. `teaser_close` is the description's own line.
    for key in ("teaser_book", "teaser_close"):
        text = spec.lines.get(key, "")
        if key == "teaser_close" and not text:
            continue
        if not any(_says(text, word) for word in wanted):
            problems.append(f"lines.{key} must say that {count} cases are only in the book")
    return problems


def book_checks(
    book: Book,
    spec: CaseEpisodeSpec,
    book_theme: BookTheme,
    history: list[dict[str, str]],
    said: list[str],
) -> list[Check]:
    no_leak = "no word or solution of a book-only case"
    if book.filmed:
        # Case packs hold nothing of a book-only case, so there are no names to compare with.
        no_leak = "the packs hold no book-only case, so the script is not checked for their names"
    results = []
    for name, problems, good in (
        (
            "Book cap",
            cap_problems(book.slug, spec.mystery, book_theme, history),
            f"case {spec.mystery} may be filmed",
        ),
        ("Book-only cases", leak_problems(book, spec, book_theme, said), no_leak),
        ("Book teaser", teaser_problems(book, spec, book_theme), "names the count"),
    ):
        level = FAIL if problems else PASS
        results.append(Check(name, level, "; ".join(problems) or good))
    return results


def rotation_check(slug: str, history: list[dict[str, str]]) -> Check:
    if history and history[-1]["slug"] == slug:
        return Check("Book rotation", WARN, "the previous video is from the same book")
    return Check("Book rotation", PASS, "the previous video is from another book")


def palette_check(palette: str, history: list[dict[str, str]]) -> Check:
    previous = history[-1].get("palette", "") if history else ""
    if palette == previous:
        return Check("Palette variety", FAIL, f"{palette} is the palette of the previous video")
    return Check("Palette variety", PASS, f"{palette}, previous {previous or 'none'}")


def game_check(games: list[str], history: list[dict[str, str]]) -> Check:
    recent = [row.get("mini_games", "").split(";") for row in history[-GAME_LOOKBACK:]]
    problems = []
    low, high = GAMES_PER_VIDEO
    if not low <= len(set(games)) <= high:
        problems.append(f"{len(set(games))} game types: a video has {low} to {high}")
    if games in recent:
        problems.append(f"the same games in the same order as one of the last {GAME_LOOKBACK}")
    if recent and len(set(games) & set(recent[-1])) > MAX_SHARED_GAMES:
        problems.append(f"more than {MAX_SHARED_GAMES} game types of the previous video")
    detail = "; ".join(problems) or ", ".join(games)
    return Check("Mini game variety", FAIL if problems else PASS, detail)


def contrast_check(results: list[ContrastResult]) -> Check:
    failed = [item for item in results if not item.passes]
    detail = ", ".join(f"{item.pair} {item.ratio:.1f}:1 (needs {item.needed})" for item in results)
    return Check("Contrast", FAIL if failed else PASS, detail)


def leap_check(book: Book, spec: CaseEpisodeSpec) -> Check:
    """Clue leap (owner, 2026-12-09): the board states a clue about named people, places or
    items, but the narrator never said them. The viewer then sees a name that nothing placed.
    The spoken text of a clue is the told case note and the lines of its own round."""
    mystery = book.story.mystery(spec.mystery) if book.story else None
    if mystery is None:
        return Check("Clue leap", PASS, "the book has no story to compare")
    leaps = []
    for index, (fact, choice) in enumerate(zip(mystery.clues, spec.rounds, strict=False), 1):
        beat = mystery.beats[index - 1] if mystery.beats else ""
        told = spec.retold.get(f"{BEAT_RETOLD_PREFIX}{index}", beat)
        # An acts video says its evidence lines in place of the case note.
        notes = choice.evidence or (told,)
        spoken = " ".join(map(str, (*notes, *choice.lines.values())))
        unsaid = [name for name in fact.names if not says_name(spoken, name)]
        if unsaid:
            leaps.append(f"clue {index} shows {', '.join(unsaid)} but never says it")
    if leaps:
        return Check("Clue leap", WARN, "; ".join(leaps))
    return Check("Clue leap", PASS, "every name on a clue is also said")
