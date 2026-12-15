"""Titles, thumbnail plan and packaging log of one video.

The owner approves the packaging file like a narration script: titles and the pinned comment are
new text. The code does not write them. It checks them against the title rules (ROADMAP run 14,
"title format update") and against the log of earlier videos.
"""

import csv
import io
import re
from dataclasses import dataclass

from pack_contract.errors import PackError
from pack_contract.story import gives_away, says_name
from pack_contract.strict_json import loads_strict

from kdp_longform.application.release_qa import FAIL, PASS, WARN, Check
from kdp_longform.application.release_settings import (
    LAYOUTS,
    SETTING_CUES,
    ThumbnailSettings,
    TitleSettings,
)

# 2: the thumbnail has a hue, a setting cue and an expression. 3: it names what it borrows from
# the swipe file (ADR 0020). Files of format 2 still read.
FORMAT_VERSION = 3
READ_VERSIONS = (2, 3)
BORROWED = (2, 3)  # how many swipe rows a format 3 file borrows from
OPTIONS = ("A", "B", "C")
OPENER_CAN_YOU_SOLVE = "can-you-solve"
HEAD_SEPARATOR = " | "

# Each approved challenge variant: the text that matches it and the opener it logs. A variant may
# end with " | tail" like option A.
_TAIL = r"(?: \| .+)?"
VARIANTS: dict[str, tuple[re.Pattern[str], str]] = {
    "genius": (re.compile(r"Only a Genius Can Solve the .+ Murder" + _TAIL), "only-genius"),
    "looks-easy": (re.compile(r"This Mystery Looks Easy \(But It Isn't\)" + _TAIL), "looks-easy"),
    "catch-killer": (
        re.compile(r"Can You Catch the Killer Before I Do\?" + _TAIL),
        "can-you-catch",
    ),
    "in-minutes": (
        re.compile(r"Solve the .+ Murder in (\d+) Minutes" + _TAIL),
        "solve-in-minutes",
    ),
    "find-clues": (re.compile(r"Find the Clues\. Name the Killer\." + _TAIL), "find-clues"),
    "who-is-killer": (re.compile(r"Who Is the Killer\?" + _TAIL), "who-is-killer"),
    "real-detectives": (
        re.compile(r"Only Real Detectives Can Solve This Case" + _TAIL),
        "only-detectives",
    ),
    "sharp-eyes": (
        re.compile(r"Only Sharp Eyes Can Solve This Case" + _TAIL),
        "only-sharp-eyes",
    ),
}

LOG_COLUMNS = (
    "date",
    "slug",
    "episode",
    "title_a",
    "title_b",
    "title_c",
    "default_option",
    "opener",
    "hook_a",
    "hook_b",
    "hook_c",
    "variant_b",
    "variant_c",
    "layout",
    "pose",
    "expression",
    "bg_hue",
    "overlay_text",
    "focal_object",
    "circled_word",
    "grid_size",
    "borrowed_from",
    "winner",  # of the video itself, from its views_7d
    "test_winner",  # the owner fills in this one and `notes` by hand
    "notes",
    "difficulty_word",  # of the default title
    "elite_tag",  # of the default title, "yes" or "no"
)
# Columns that older logs lack, oldest addition first: ADR 0020, then the flop-rate title rules.
LOG_GENERATIONS = (("borrowed_from", "winner"), ("difficulty_word", "elite_tag"))
NEW_LOG_COLUMNS = tuple(name for group in LOG_GENERATIONS for name in group)


@dataclass(frozen=True)
class TitleOption:
    option: str  # A, B or C
    text: str
    hook_type: str
    variant: str | None  # an id of VARIANTS, for B and C only


@dataclass(frozen=True)
class ThumbnailPlan:
    puzzle: int  # position of the puzzle whose grid is shown
    word: str  # a spotlight word of that puzzle, at most grid_cells letters, circled
    setting: str  # the cue at the edge, one of SETTING_CUES
    overlay_text: str  # "" for no text
    layout: str
    expression: str  # a key of the thumbnail expressions
    bg_hue: str  # a key of the thumbnail hues
    alt_bg_hue: str  # the hue of the first Test & Compare variant
    banner: str = ""  # a key of the thumbnail banners, "" for none


@dataclass(frozen=True)
class Borrowed:
    row: int  # of metadata/outlier-swipe.csv
    took: str  # the one piece taken, such as a title shape


@dataclass(frozen=True)
class Packaging:
    titles: tuple[TitleOption, ...]
    default_option: str
    pinned_comment: str
    thumbnail: ThumbnailPlan
    borrowed_from: tuple[Borrowed, ...] = ()
    remix: str = ""  # "slug/episode" of the winner that one option remixes

    def title(self, option: str) -> TitleOption:
        return next(item for item in self.titles if item.option == option)


@dataclass(frozen=True)
class TitleFacts:
    """Numbers and names a title may use. Anything else with digits in it is refused."""

    runtime_s: float
    puzzle_count: int
    suspect_count: int
    culprit: str
    item: str  # the murder weapon: a title never names the answer


def _object(
    value: object, where: str, keys: set[str], optional: frozenset[str] = frozenset()
) -> dict:
    if not isinstance(value, dict):
        raise PackError(where, "must be an object")
    if unknown := sorted(set(value) - keys - optional):
        raise PackError(where, f"unknown keys {unknown}")
    if missing := sorted(keys - set(value)):
        raise PackError(where, f"missing keys {missing}")
    return value


def _text(value: object, where: str, *, empty: bool = False) -> str:
    if not isinstance(value, str) or (not empty and not value.strip()):
        raise PackError(where, "must be a non-empty string")
    return value.strip()


def parse_packaging(text: str) -> Packaging:
    raw = loads_strict(text)
    version = raw.get("format_version") if isinstance(raw, dict) else None
    if version not in READ_VERSIONS:
        raise PackError("format_version", f"must be one of {list(READ_VERSIONS)}")
    keys = {"format_version", "titles", "default_option", "pinned_comment", "thumbnail"}
    if version == FORMAT_VERSION:
        keys |= {"borrowed_from"} | ({"remix"} & set(raw))
    data = _object(raw, "$", keys)
    raw_titles = data["titles"]
    if not isinstance(raw_titles, list) or len(raw_titles) != len(OPTIONS):
        raise PackError("titles", "must list options A, B and C")
    titles = []
    for index, raw in enumerate(raw_titles):
        where = f"titles[{index}]"
        optional = {"variant"} & set(raw) if isinstance(raw, dict) else set()
        item = _object(raw, where, {"option", "text", "hook_type"} | optional)
        if item["option"] != OPTIONS[index]:
            raise PackError(f"{where}.option", f"must be {OPTIONS[index]}")
        variant = item.get("variant")
        if variant is not None and variant not in VARIANTS:
            raise PackError(f"{where}.variant", f"must be one of {sorted(VARIANTS)}")
        if variant is not None and index == 0:
            raise PackError(f"{where}.variant", "option A uses the Can You Solve formula")
        titles.append(
            TitleOption(
                item["option"],
                _text(item["text"], f"{where}.text"),
                _text(item["hook_type"], f"{where}.hook_type"),
                variant,
            )
        )
    default = data["default_option"]
    if default not in OPTIONS:
        raise PackError("default_option", "must be A, B or C")
    raw_thumb = _object(
        data["thumbnail"],
        "thumbnail",
        {
            "puzzle",
            "word",
            "setting",
            "overlay_text",
            "layout",
            "expression",
            "bg_hue",
            "alt_bg_hue",
        },
        frozenset({"banner"}),
    )
    puzzle = raw_thumb["puzzle"]
    if not isinstance(puzzle, int) or isinstance(puzzle, bool) or puzzle < 1:
        raise PackError("thumbnail.puzzle", "must be a puzzle position, 1 or more")
    thumbnail = ThumbnailPlan(
        puzzle,
        _text(raw_thumb["word"], "thumbnail.word").upper(),
        _text(raw_thumb["setting"], "thumbnail.setting"),
        _text(raw_thumb["overlay_text"], "thumbnail.overlay_text", empty=True),
        _text(raw_thumb["layout"], "thumbnail.layout"),
        _text(raw_thumb["expression"], "thumbnail.expression"),
        _text(raw_thumb["bg_hue"], "thumbnail.bg_hue"),
        _text(raw_thumb["alt_bg_hue"], "thumbnail.alt_bg_hue"),
        _text(raw_thumb["banner"], "thumbnail.banner", empty=True) if "banner" in raw_thumb else "",
    )
    return Packaging(
        tuple(titles),
        default,
        _text(data["pinned_comment"], "pinned_comment", empty=True),
        thumbnail,
        _borrowed(data["borrowed_from"]) if "borrowed_from" in data else (),
        _text(data["remix"], "remix") if "remix" in data else "",
    )


def _borrowed(value: object) -> tuple[Borrowed, ...]:
    if not isinstance(value, list) or len(value) not in BORROWED:
        raise PackError("borrowed_from", "must list 2 or 3 swipe rows")
    borrowed = []
    for index, raw in enumerate(value):
        where = f"borrowed_from[{index}]"
        item = _object(raw, where, {"row", "took"})
        row = item["row"]
        if not isinstance(row, int) or isinstance(row, bool) or row < 1:
            raise PackError(f"{where}.row", "must be a swipe row number, 1 or more")
        took = _text(item["took"], f"{where}.took")
        if ";" in took:  # it separates the entries of the log cell
            raise PackError(f"{where}.took", "must not hold a semicolon")
        borrowed.append(Borrowed(row, took))
    if len({item.row for item in borrowed}) != len(borrowed):
        raise PackError("borrowed_from", "takes one piece from each row, so no row twice")
    return tuple(borrowed)


def borrowed_text(packaging: Packaging) -> str:
    """The log cell: what came from which row, and which winner was remixed."""
    parts = [f"row {item.row}: {item.took}" for item in packaging.borrowed_from]
    if packaging.remix:
        parts.append(f"winner {packaging.remix}")
    return "; ".join(parts)


def opener_of(title: TitleOption) -> str:
    if title.text.startswith("Can You Solve"):
        return OPENER_CAN_YOU_SOLVE
    if title.variant:
        return VARIANTS[title.variant][1]
    return "free"


# --- log -----------------------------------------------------------------------------------------


RELEASE_LOG_COLUMNS = (
    "date",
    "slug",
    "episode",
    "default_title",
    "runtime_s",
    "lufs",
    "true_peak_dbfs",
    "qa",
    # The case's look and its book (ADR 0016). Empty for a case with no theme.
    "book",
    "mystery",
    "palette",
    "setting_type",
    "mini_games",
    "pose_sequence",
    # The cold open (ADR 0023): its type and kind. Empty for a video without one.
    "cold_open_type",
    "cold_open_kind",
    "views_7d",
    "avg_view_duration",
    "retention_30s",  # the owner copies it from YouTube Studio
    "tv_watch_share",
    "hunch_suspect",
    "hunch_correct",
    "opinion_topic",
    "notes",
)
# Filled in by hand after `release`. A second run keeps them. The hunch and opinion columns
# follow config/detective-bible.md.
RELEASE_LOG_OWNER_COLUMNS = RELEASE_LOG_COLUMNS[RELEASE_LOG_COLUMNS.index("views_7d") :]


LOOK_COLUMNS = ("book", "mystery", "palette", "setting_type", "mini_games", "pose_sequence")
COLD_OPEN_COLUMNS = ("cold_open_type", "cold_open_kind", "retention_30s")


def parse_release_log(text: str | None) -> list[dict[str, str]]:
    """The release log. A log written before ADR 0016 lacks the look columns, and one written
    before ADR 0023 the cold open columns: they read as "".

    A log written under ADR 0022 named the outline's detail per row: its header word is read as
    `cold_open_kind`, so those rows still parse (their values are the old detail words)."""
    if text and text.strip():
        head, _, rest = text.partition("\n")
        if "silhouette_detail" in head:
            text = head.replace("silhouette_detail", "cold_open_kind") + "\n" + rest
    return parse_log(text, RELEASE_LOG_COLUMNS, generations=(LOOK_COLUMNS, COLD_OPEN_COLUMNS))


def parse_log(
    text: str | None,
    columns: tuple[str, ...] = LOG_COLUMNS,
    generations: tuple[tuple[str, ...], ...] = LOG_GENERATIONS,
) -> list[dict[str, str]]:
    """`generations` are the groups of columns added later, oldest first. An older log lacks the
    newest group, or the newest few."""
    if not text or not text.strip():
        return []
    reader = csv.DictReader(io.StringIO(text))
    found = tuple(reader.fieldnames or ())
    if found == columns:
        return list(reader)
    missing: tuple[str, ...] = ()
    for group in reversed(generations):
        missing += group
        if found == tuple(name for name in columns if name not in missing):
            empty = dict.fromkeys(missing, "")
            return [{**empty, **row} for row in reader]
    raise PackError("log", "the header is not the one this tool writes")


def log_row(
    date: str,
    slug: str,
    episode: str,
    packaging: Packaging,
    *,
    grid_size: int,
    rules: TitleSettings,
) -> dict[str, str]:
    thumb = packaging.thumbnail
    by_option = {item.option: item for item in packaging.titles}
    return {
        "date": date,
        "slug": slug,
        "episode": episode,
        "title_a": by_option["A"].text,
        "title_b": by_option["B"].text,
        "title_c": by_option["C"].text,
        "default_option": packaging.default_option,
        "opener": opener_of(by_option[packaging.default_option]),
        "hook_a": by_option["A"].hook_type,
        "hook_b": by_option["B"].hook_type,
        "hook_c": by_option["C"].hook_type,
        "variant_b": by_option["B"].variant or "",
        "variant_c": by_option["C"].variant or "",
        "layout": thumb.layout,
        "pose": f"{thumb.expression}-edit",  # the face is an edit of the one standing pose
        "expression": thumb.expression,
        "bg_hue": thumb.bg_hue,
        "overlay_text": thumb.overlay_text,
        "focal_object": thumb.setting,
        "circled_word": thumb.word,
        "grid_size": str(grid_size),
        "test_winner": "",
        "notes": "",
        "borrowed_from": borrowed_text(packaging),
        "winner": "",
        "difficulty_word": " ".join(
            difficulty_words(by_option[packaging.default_option].text, rules)
        ),
        "elite_tag": "yes" if is_elite(by_option[packaging.default_option].text, rules) else "no",
    }


def log_text(
    existing: list[dict[str, str]],
    row: dict[str, str],
    columns: tuple[str, ...] = LOG_COLUMNS,
    keep: tuple[str, ...] = ("test_winner", "notes"),
) -> str:
    """The log with this video's row. A row of the same slug and episode is replaced and keeps the
    columns in `keep`, which the owner fills in by hand, so a second `release` run loses nothing."""
    rows = list(existing)
    for index, old in enumerate(rows):
        if (old["slug"], old["episode"]) == (row["slug"], row["episode"]):
            # In its old place: the order of the log is the order of the videos.
            rows[index] = {**row, **{key: old[key] for key in keep}}
            break
    else:
        rows.append(row)
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def earlier_rows(existing: list[dict[str, str]], slug: str, episode: str) -> list[dict[str, str]]:
    """The rows before this video, newest last. A video that is not in the log yet comes after
    every row."""
    for index, old in enumerate(existing):
        if (old["slug"], old["episode"]) == (slug, episode):
            return existing[:index]
    return list(existing)


# --- checks --------------------------------------------------------------------------------------

_EMOJI = re.compile(r"[\U0001F000-\U0001FAFF☀-➿]")


def _ok(name: str, problems: list[str], good: str) -> Check:
    return Check(name, FAIL, "; ".join(problems)) if problems else Check(name, PASS, good)


def title_checks(title: TitleOption, rules: TitleSettings, facts: TitleFacts) -> list[Check]:
    label = f"Title {title.option}"
    text = title.text
    problems: list[str] = []
    length = len(text)
    if length > rules.hard_max_chars:
        problems.append(f"{length} characters, the hard limit is {rules.hard_max_chars}")
    if length < rules.min_chars:
        problems.append(f"{length} characters, at least {rules.min_chars}")
    if title.hook_type not in rules.hook_types:
        problems.append(f"hook type {title.hook_type!r} is not in {list(rules.hook_types)}")
    problems += _style_problems(text, rules, facts)
    problems += _difficulty_problems(text, rules)
    problems += _formula_problems(title, rules)
    problems += _number_problems(title, rules, facts)
    note = "" if rules.target_min_chars <= length <= rules.target_max_chars else " (off target)"
    checks = [_ok(label, problems, f"{length} characters{note}, {title.hook_type}")]
    return checks


def difficulty_words(text: str, rules: TitleSettings) -> list[str]:
    """Every difficulty word of a title, as the config spells it."""
    known = {word.casefold(): word for word in rules.difficulty_words}
    return [known[word] for word in re.findall(r"[a-z]+", text.casefold()) if word in known]


def is_elite(text: str, rules: TitleSettings) -> bool:
    folded = text.casefold()
    return any(tag.casefold() in folded for tag in rules.elite_tags)


def _difficulty_problems(text: str, rules: TitleSettings) -> list[str]:
    """The flop-rate rules: one difficulty word, no closing question mark, "word search" last."""
    problems = []
    found = difficulty_words(text, rules)
    if len(found) != 1:
        problems.append(
            f"needs exactly one difficulty word of {list(rules.difficulty_words)}, has {len(found)}"
        )
    bare = _EMOJI.sub("", text).rstrip()
    if bare.endswith("?"):
        problems.append("a title never ends on '?': add ' | ' and a tag with the difficulty word")
    elif "?" in bare:
        after = bare.rsplit("?", 1)[1]
        if not after.startswith(HEAD_SEPARATOR) or not difficulty_words(after, rules):
            problems.append("after a question come ' | ' and the tag with the difficulty word")
        if bare.index("?") >= rules.hook_chars:
            problems.append(f"the question must end inside the first {rules.hook_chars} characters")
    if "word search" in text.casefold().split(HEAD_SEPARATOR)[0]:
        problems.append("'word search' goes only in the tail, after ' | '")
    return problems


def _style_problems(text: str, rules: TitleSettings, facts: TitleFacts) -> list[str]:
    problems = []
    emoji = _EMOJI.findall(text)
    if len(emoji) > 1 or (emoji and not _EMOJI.fullmatch(text[-1])):
        problems.append("at most one emoji, and only at the end")
    if "#" in text:
        problems.append("no hashtag in a title")
    shouting = [word for word in re.findall(r"[A-Za-z]{3,}", text) if word.isupper()]
    if len(shouting) > 1:
        problems.append("at most one ALL-CAPS word")
    folded = text.casefold()
    for phrase in rules.banned_phrases:
        if re.search(rf"(?<![a-z]){re.escape(phrase)}(?![a-z])", folded):
            problems.append(f"avoid {phrase!r}")
    if folded in rules.bare_openers or any(
        folded.split(HEAD_SEPARATOR)[0] == bare for bare in rules.bare_openers
    ):
        problems.append("a bare 'Can You Solve This' has no mystery noun")
    for name in (facts.culprit, facts.item):
        if name and says_name(text, name):
            problems.append(f"names the answer ({name})")
    return problems


def _formula_problems(title: TitleOption, rules: TitleSettings) -> list[str]:
    text = title.text
    if title.option == "A":
        head, separator, tail = text.partition(HEAD_SEPARATOR)
        problems = []
        if not text.startswith("Can You Solve ") or not head.endswith("?"):
            return ["option A is 'Can You Solve ...?' then ' | ' and a tail"]
        word, _space, rest = tail.partition(" ")
        if not separator or word not in rules.difficulty_words or rest not in rules.tails:
            problems.append(f"the tail is a difficulty word and then one of {list(rules.tails)}")
        if not any(noun in head.casefold() for noun in rules.mystery_nouns):
            problems.append(f"the question needs a mystery noun: {list(rules.mystery_nouns)}")
        return problems
    if title.variant is None:
        return []
    if title.variant not in rules.variants:
        return [f"variant {title.variant!r} is switched off in config"]
    if VARIANTS[title.variant][0].fullmatch(text) is None:
        return [f"the text does not match the {title.variant!r} variant"]
    return []


def _number_problems(title: TitleOption, rules: TitleSettings, facts: TitleFacts) -> list[str]:
    """A number in a title must be one that the video makes true. An elite tag such as "Only 1%"
    has its own limit, and every case has "1 Killer"."""
    allowed = {facts.puzzle_count, facts.suspect_count}
    problems = []
    minutes = None
    if title.variant == "in-minutes":
        match = VARIANTS["in-minutes"][0].fullmatch(title.text)
        minutes = int(match.group(1)) if match else None
        real = facts.runtime_s / 60
        if minutes is not None and not (int(real) <= minutes <= int(real) + 1):
            problems.append(f"'{minutes} Minutes' but the video runs {real:.1f} minutes")
    counted = title.text.casefold()
    for phrase in (*rules.elite_tags, "1 killer"):
        counted = re.sub(rf"{re.escape(phrase.casefold())}(?![a-z0-9])", "", counted)
    for number in re.findall(r"\d+", counted):
        if int(number) not in allowed and int(number) != minutes:
            problems.append(f"the number {number} is not a fact of this video")
    return problems


def thumbnail_checks(
    packaging: Packaging,
    rules: ThumbnailSettings,
    answers: tuple[str, ...],
) -> list[Check]:
    """`answers` are the culprit, the weapon and the murder room of this case."""
    thumb = packaging.thumbnail
    problems = []
    words = thumb.overlay_text.split()
    if len(words) > rules.text_max_words:
        problems.append(f"{len(words)} words, at most {rules.text_max_words}")
    title_words = {
        word.casefold()
        for item in packaging.titles
        for word in re.findall(r"[A-Za-z']{3,}", item.text)
    }
    repeated = sorted(
        word
        for word in re.findall(r"[A-Za-z']{3,}", thumb.overlay_text)
        if word.casefold() in title_words
    )
    if repeated:
        problems.append(f"the text repeats the title: {', '.join(repeated)}")
    for name in ("bg_hue", "alt_bg_hue"):
        if getattr(thumb, name) not in rules.hues:
            problems.append(f"{name} {getattr(thumb, name)!r} is not in {sorted(rules.hues)}")
    if thumb.bg_hue == thumb.alt_bg_hue:
        problems.append("the test variant must use another hue")
    if thumb.expression not in rules.expressions:
        problems.append(f"expression {thumb.expression!r} is not in {sorted(rules.expressions)}")
    if thumb.setting not in SETTING_CUES:
        problems.append(f"setting {thumb.setting!r} is not in {list(SETTING_CUES)}")
    if thumb.layout not in LAYOUTS:
        problems.append(f"layout {thumb.layout!r} is not in {list(LAYOUTS)}")
    if thumb.banner and thumb.banner not in rules.banners:
        problems.append(f"banner {thumb.banner!r} is not in {sorted(rules.banners)}")
    if thumb.banner and not thumb.overlay_text:
        problems.append("a banner needs the thumbnail text")
    if any(gives_away(thumb.word, answer) for answer in answers):
        problems.append(f"the circled word {thumb.word} is part of the answer")
    return [_ok("Thumbnail plan", problems, "text, hue, face and word follow the rules")]


def variety_checks(
    packaging: Packaging, earlier: list[dict[str, str]], rules: TitleSettings
) -> list[Check]:
    """Compare with the rows before this video: openers, variants and the thumbnail look."""
    default = packaging.title(packaging.default_option)
    opener = opener_of(default)
    problems = []
    recent = earlier[-(rules.opener_window - 1) :] if rules.opener_window > 1 else []
    streak = [row["opener"] for row in recent] + [opener]
    if opener == OPENER_CAN_YOU_SOLVE and streak.count(opener) > rules.opener_max:
        problems.append(
            f"'Can You Solve' would open more than {rules.opener_max} of "
            f"{rules.opener_window} videos in a row: make option B or C the default"
        )
    if earlier:
        last = earlier[-1]
        for option, key in (("B", "variant_b"), ("C", "variant_c")):
            variant = packaging.title(option).variant
            if variant and variant == last[key]:
                problems.append(
                    f"option {option} repeats the variant {variant!r} of the last video"
                )
    words = difficulty_words(default.text, rules)
    if earlier and words and earlier[-1]["difficulty_word"] in words:
        problems.append(f"the difficulty word {words[0]!r} is the one of the last video")
    thumb = packaging.thumbnail
    face_and_hue = (thumb.expression, thumb.bg_hue)
    if earlier and (earlier[-1]["expression"], earlier[-1]["bg_hue"]) == face_and_hue:
        problems.append("same expression and hue as the last video")
    if earlier and earlier[-1]["layout"] == thumb.layout:
        problems.append(f"same layout ({thumb.layout}) as the last video")
    for row in earlier[-rules.variety_lookback :]:
        if (row["layout"], row["bg_hue"], row["expression"]) == (
            thumb.layout,
            thumb.bg_hue,
            thumb.expression,
        ):
            problems.append("same layout, hue and expression as an earlier video")
        if thumb.overlay_text and row["overlay_text"].casefold() == thumb.overlay_text.casefold():
            problems.append("same thumbnail text as an earlier video")
    return [_ok("Packaging variety", problems, f"{len(earlier)} earlier video(s) compared")]


def elite_check(packaging: Packaging, earlier: list[dict[str, str]], rules: TitleSettings) -> Check:
    """Elite tags flop most often: at most `elite_max_options` of the three titles, and the
    default title at most once in `elite_window` videos. A broken limit is a warning."""
    problems = []
    tagged = [item.option for item in packaging.titles if is_elite(item.text, rules)]
    if len(tagged) > rules.elite_max_options:
        problems.append(
            f"options {', '.join(tagged)} have an elite tag, at most {rules.elite_max_options}"
        )
    recent = earlier[-(rules.elite_window - 1) :] if rules.elite_window > 1 else []
    default = packaging.title(packaging.default_option)
    if is_elite(default.text, rules) and any(row["elite_tag"] == "yes" for row in recent):
        problems.append(f"an elite tag opened one of the last {rules.elite_window - 1} videos")
    if problems:
        return Check("Elite tags", WARN, "; ".join(problems))
    return Check("Elite tags", PASS, f"{len(tagged)} of 3 options")
