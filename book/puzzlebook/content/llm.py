"""The only door for chatbot content (ADR-7): renders prompts, checks pasted replies, saves them.

A saved list and its source="llm" provenance event are written in one transaction. Plugins and
core/ never import this module.
"""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from string import Template
from typing import Any

from pydantic import BaseModel, ConfigDict, StrictStr, ValidationError
from sqlmodel import Session, select

from puzzlebook.config import ContentRules, ResearchRules
from puzzlebook.content.cases import (
    HINT_COUNT,
    MAX_CONFESSION_CHARS,
    MAX_HINT_CHARS,
    MAX_NAME_CHARS,
    MAX_OBJECT_CHARS,
    MAX_SCENE_CHARS,
    CaseScenesReply,
    FinaleReply,
    IllustrationsReply,
    MysteryContext,
    MysteryReply,
    answer_names,
    case_scene_problems,
    finale_problems,
    finale_value,
    illustration_problems,
    mystery_problems,
    mystery_value,
    rendered_clues,
)
from puzzlebook.content.listing_reply import (
    MAX_HEADLINE_CHARS,
    MAX_HOOK_CHARS,
    ListingCopyReply,
    listing_copy_problems,
)
from puzzlebook.content.prologue import expected_kind
from puzzlebook.content.real_names import RealName, real_name_problems
from puzzlebook.content.research import date_problems, query_problems, source_problems
from puzzlebook.content.store import (
    ALREADY_SAVED,
    CASE,
    CASE_SCENE,
    ILLUSTRATION,
    LISTING_COPY,
    case_revisions,
    case_scene_revisions,
    fold_name,
    listing_copy_count,
    name_event_for,
    next_position,
    saved_case_scenes,
    saved_cases,
    saved_illustrations,
    saved_items,
    split_by_conflicts,
    used_names,
    word_uses,
    words_at_limit,
)
from puzzlebook.content.wordlists import Screen, WordEntry, select_words, to_entry
from puzzlebook.core.models import (
    Book,
    BookSpec,
    ContentItem,
    NameEvent,
    ProvenanceEvent,
    ResearchBrief,
)
from puzzlebook.design.character import Character, load_character, scene_reference_name
from puzzlebook.design.companion import (
    Companion,
    companion_folder,
    companion_reference_name,
    load_companion,
)
from puzzlebook.puzzles.base import ContentSpec
from puzzlebook.research.concepts import (
    PROPOSED,
    Concept,
    ConceptFile,
    duplicate_problems,
    write_concept,
)
from puzzlebook.research.snapshot import Snapshot, check_snapshot
from puzzlebook.research.themes import (
    THEMES_SCHEMA,
    ThemeFile,
    ThemesReply,
    write_theme_file,
)
from puzzlebook.story import FACT_SLOTS, RICH_FACT_SLOTS, StoryPack, load_pack

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
# A template is never edited once used: a change becomes words.v2.txt, so old hashes stay true.
TEMPLATE_BY_KIND = {"words": "words.v3"}
SUBTHEMES_TEMPLATE = "subthemes.v3"

_FENCE = re.compile(r"```[a-zA-Z0-9]*\s*\n(.*?)```", re.DOTALL)
# A name prints as a puzzle heading: letters, spaces, hyphens, apostrophes; starts with a letter.
_NAME_CHARS = re.compile(r"[A-Za-z][A-Za-z '\-]*")
_NAME_PARTS = re.compile(r"[ \-]+")
MAX_CHATBOT_NAME = 40
MAX_VOCABULARY_WORDS = 3


class HumanOnlyBook(ValueError):
    """FR-33: a human-only book makes no prompt and takes no pasted reply."""


class BriefMissing(ValueError):
    """ADR 0013, 0016: no prompt is made for a book that has no research brief."""

    def __init__(self, slug: str):
        super().__init__(
            f"Book {slug!r} has no research brief: run research first "
            f"(puzzlebook research-brief --book {slug} --file <brief.json> --chatbot <writer>)"
        )


@dataclass(frozen=True)
class RenderedPrompt:
    template_id: str
    template_hash: str
    text: str
    prompt_hash: str


@dataclass(frozen=True)
class ParsedReply:
    """`puzzles` holds the lists that passed. A reply-level error (no JSON, wrong shape, wrong
    sub-themes) leaves it empty; a bad list only drops itself and is named in `failed_subthemes`."""

    puzzles: list[tuple[str, list[WordEntry]]]
    errors: list[str]
    failed_subthemes: list[str] = field(default_factory=list)
    # The same problems, split for the web page: those about the whole reply, and those that
    # belong beside one list. `errors` stays the flat text the CLI prints.
    reply_errors: list[str] = field(default_factory=list)
    subtheme_errors: dict[str, list[str]] = field(default_factory=dict)
    # Entries left out of a list that still passed, with the reason, so nothing is dropped unseen.
    skipped: dict[str, list[str]] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors


def _chatbot_name(name: str) -> str:
    chatbot = name.strip()
    if not chatbot or len(chatbot) > MAX_CHATBOT_NAME or len(chatbot.splitlines()) != 1:
        raise ValueError(f"The chatbot name must be one line of 1-{MAX_CHATBOT_NAME} characters")
    return chatbot


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _reply_event(item_id: int, writer: str, prompt: RenderedPrompt, raw: str) -> ProvenanceEvent:
    """The source="llm" event of content saved from a reply; added in the item's transaction."""
    return ProvenanceEvent(
        content_item_id=item_id,
        source="llm",
        model=writer,
        template_id=prompt.template_id,
        template_hash=prompt.template_hash,
        prompt_hash=prompt.prompt_hash,
        prompt=prompt.text,
        raw_reply=raw,
    )


def _theme_line(book: Book) -> str:
    theme = book.theme.strip()
    if not theme or "\n" in theme or "\r" in theme:
        raise ValueError("The theme must be one non-empty line")
    return theme


def render_prompt(
    theme: str,
    subthemes: list[str],
    spec: ContentSpec,
    grid_size: int,
    rules: ContentRules,
    prompt_dir: Path = PROMPT_DIR,
    at_limit: list[str] | None = None,
    reference: list[str] | None = None,
) -> RenderedPrompt:
    """Takes the niche, the content spec, the book's own over-used words and the research
    vocabulary only, so no owner detail can reach a prompt (NFR-4)."""
    template_id = TEMPLATE_BY_KIND.get(spec.kind)
    if template_id is None:
        raise ValueError(f"No prompt template for content kind {spec.kind!r}")
    if not reference:
        raise ValueError("A prompt needs the research vocabulary (run research first)")
    values = [theme, *subthemes]
    if any(not value.strip() for value in values):
        raise ValueError("Theme and every sub-theme must be non-empty")
    if any("\n" in value or "\r" in value for value in values):
        raise ValueError("Theme and sub-themes must be one line each")
    if not subthemes:
        raise ValueError("At least one sub-theme is needed")
    if len(subthemes) > rules.max_lists_per_prompt:
        raise ValueError(f"At most {rules.max_lists_per_prompt} sub-themes per prompt")
    if len({fold_name(name) for name in subthemes}) != len(subthemes):
        raise ValueError("Sub-themes must be different from each other")

    template_text = (prompt_dir / f"{template_id}.txt").read_text(encoding="utf-8")
    numbered = "\n".join(f"{number}. {name.strip()}" for number, name in enumerate(subthemes, 1))
    # substitute, not safe_substitute: a missing field must fail loudly.
    text = Template(template_text).substitute(
        theme=theme.strip(),
        subthemes=numbered,
        per_puzzle=spec.per_puzzle,
        min_len=spec.min_len,
        max_len=min(spec.max_len, grid_size),
        max_entries=spec.per_puzzle + rules.spare_words,
        at_limit=", ".join(at_limit) if at_limit else "(none yet)",
        reference=", ".join(reference),
    )
    return RenderedPrompt(template_id, _sha256(template_text), text, _sha256(text))


class _ReplyPuzzle(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subtheme: StrictStr
    words: list[StrictStr]


class _Reply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    puzzles: list[_ReplyPuzzle]


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    repeated = sorted({key for key in keys if keys.count(key) > 1})
    if repeated:
        raise ValueError(f"duplicate key {repeated[0]!r}")
    return dict(pairs)


def _extract_json(raw: str) -> tuple[str | None, str | None]:
    """Return (json_text, error). Cuts away prose around the JSON; never edits what is inside."""
    fenced = _FENCE.findall(raw)
    if len(fenced) > 1:
        return None, "the reply has more than one code block; paste only the one with the JSON"
    if fenced:
        return fenced[0], None
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end < start:
        return None, "no JSON object found in the reply"
    return raw[start : end + 1], None


def _load_reply(raw: str, model: type[BaseModel], rules: ContentRules):
    """Return (validated reply, None) or (None, problem). Never edits what is inside the JSON."""
    if len(raw) > rules.max_reply_chars:
        return None, f"the reply is {len(raw)} characters; the limit is {rules.max_reply_chars}"
    json_text, problem = _extract_json(raw)
    if problem:
        return None, problem
    try:
        data = json.loads(json_text, object_pairs_hook=_no_duplicate_keys)
        return model.model_validate(data), None
    except (ValueError, ValidationError) as error:
        return None, f"the JSON is not in the requested shape: {error}"


def parse_reply(
    raw: str,
    prompt_subthemes: list[str],
    spec: ContentSpec,
    grid_size: int,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    uses: Counter[str] | None = None,
) -> ParsedReply:
    """Strict: any problem is reported and nothing is repaired. All problems are collected.
    `uses` counts words already in saved lists; it is copied, then grows with each list kept."""

    def fail(message: str) -> ParsedReply:
        return ParsedReply([], [message], list(prompt_subthemes), [message])

    reply, problem = _load_reply(raw, _Reply, rules)
    if problem:
        return fail(problem)

    errors: list[str] = []
    reply_errors: list[str] = []
    subtheme_errors: dict[str, list[str]] = {}
    asked = [fold_name(name) for name in prompt_subthemes]
    got = [fold_name(puzzle.subtheme) for puzzle in reply.puzzles]
    if got != asked:
        mismatch = (
            f"sub-themes do not match the prompt: expected {prompt_subthemes}, "
            f"got {[puzzle.subtheme for puzzle in reply.puzzles]}"
        )
        errors.append(mismatch)
        reply_errors.append(mismatch)

    puzzles, failed = [], []
    skipped: dict[str, list[str]] = {}
    running = Counter(uses or {})
    for index, puzzle in enumerate(reply.puzzles, start=1):
        entries = [to_entry(word) for word in puzzle.words]
        chosen = select_words(
            entries, spec, grid_size, screens, running, rules.max_word_repeats, rules.spare_words
        )
        problems = chosen.problems
        errors += [f"puzzle {index} ({puzzle.subtheme}): {problem}" for problem in problems]
        if problems:
            failed.append(puzzle.subtheme)
            subtheme_errors[puzzle.subtheme] = problems
        else:
            puzzles.append((puzzle.subtheme, chosen.kept))
            running.update({entry.grid for entry in chosen.kept})
            if chosen.skipped:
                skipped[puzzle.subtheme] = chosen.skipped
    if got != asked:
        return ParsedReply([], errors, list(prompt_subthemes), reply_errors, subtheme_errors)
    return ParsedReply(puzzles, errors, failed, reply_errors, subtheme_errors, skipped)


def book_prompt(
    book: Book,
    subthemes: list[str],
    spec: ContentSpec,
    rules: ContentRules,
    at_limit: list[str] | None = None,
    reference: list[str] | None = None,
) -> RenderedPrompt:
    """`reference` is the vocabulary of the book's research brief (see `brief_reference`)."""
    if book.human_only:
        raise HumanOnlyBook(f"Book {book.slug!r} is human-only: no prompt is made for it")
    if not reference:
        raise BriefMissing(book.slug)
    return render_prompt(
        book.theme, subthemes, spec, book.grid_size, rules, at_limit=at_limit, reference=reference
    )


@dataclass(frozen=True)
class ReplyCheck:
    prompt: RenderedPrompt
    accepted: list[tuple[str, list[WordEntry]]]
    errors: list[str]
    failed_subthemes: list[str]
    reply_errors: list[str] = field(default_factory=list)
    subtheme_errors: dict[str, list[str]] = field(default_factory=dict)
    skipped: dict[str, list[str]] = field(default_factory=dict)


def check_reply(
    session: Session,
    book: Book,
    subthemes: list[str],
    raw: str,
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> ReplyCheck:
    """Everything save_reply does except writing. Also what the dry-run command shows."""
    saved = saved_items(session, book.id)
    # also refuses a human-only book
    prompt = book_prompt(
        book, subthemes, spec, rules, words_at_limit(saved, rules), brief_reference(session, book)
    )
    parsed = parse_reply(raw, subthemes, spec, book.grid_size, rules, screens, word_uses(saved))
    accepted, rejected = split_by_conflicts(saved, parsed.puzzles, rules)
    errors = parsed.errors + [f"{name}: {reason}" for name, reason in rejected.items()]
    subtheme_errors = {name: list(problems) for name, problems in parsed.subtheme_errors.items()}
    for name, reason in rejected.items():
        subtheme_errors.setdefault(name, []).append(reason)
    # Asking the chatbot again cannot save a sub-theme that is already in the book (the fix is an
    # edit), so it stays out of the retry list; otherwise the follow-up prompt would loop forever.
    saved_keys = {item.subtheme_key for item in saved}
    retry = [
        name
        for name in parsed.failed_subthemes + list(rejected)
        if rejected.get(name) != ALREADY_SAVED and fold_name(name) not in saved_keys
    ]
    return ReplyCheck(
        prompt,
        accepted,
        errors,
        retry,
        parsed.reply_errors,
        subtheme_errors,
        parsed.skipped,
    )


@dataclass(frozen=True)
class SaveResult:
    saved: list[str]
    errors: list[str]
    follow_up: RenderedPrompt | None  # a prompt for only the sub-themes that did not save
    reply_errors: list[str] = field(default_factory=list)
    subtheme_errors: dict[str, list[str]] = field(default_factory=dict)
    failed_subthemes: list[str] = field(default_factory=list)
    skipped: dict[str, list[str]] = field(default_factory=dict)


def save_reply(
    session: Session,
    book: Book,
    subthemes: list[str],
    raw: str,
    chatbot_name: str,
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> SaveResult:
    chatbot = _chatbot_name(chatbot_name)
    check = check_reply(session, book, subthemes, raw, spec, rules, screens)
    position = next_position(saved_items(session, book.id))
    try:
        for subtheme, entries in check.accepted:
            item = ContentItem(
                book_id=book.id,
                position=position,
                subtheme=subtheme.strip(),
                subtheme_key=fold_name(subtheme),
                value=[entry.display for entry in entries],
                subtheme_event_id=name_event_for(session, book.id, subtheme),
            )
            session.add(item)
            session.flush()  # the event needs the item id; nothing is final until the commit
            session.add(_reply_event(item.id, chatbot, check.prompt, raw))
            position += 1
        session.commit()
    except Exception:
        session.rollback()
        raise
    failed = check.failed_subthemes
    follow_up = None
    if failed:
        at_limit = words_at_limit(saved_items(session, book.id), rules)
        follow_up = book_prompt(book, failed, spec, rules, at_limit, brief_reference(session, book))
    return SaveResult(
        [name for name, _ in check.accepted],
        check.errors,
        follow_up,
        check.reply_errors,
        check.subtheme_errors,
        failed,
        check.skipped,
    )


# --- Sub-theme names (ADR 0012). Same door, same rules: strict JSON, nothing repaired. ---


class _NamesReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subthemes: list[StrictStr]


@dataclass(frozen=True)
class ParsedNames:
    """`accepted` holds the names that passed. A reply-level error leaves it empty; a bad name only
    drops itself and is named in `name_errors`. `suggested` is what the chatbot sent, as sent."""

    suggested: list[str]
    accepted: list[str]
    reply_errors: list[str]
    name_errors: dict[str, list[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class NamesCheck:
    prompt: RenderedPrompt
    parsed: ParsedNames


def render_subthemes_prompt(
    book: Book,
    count: int,
    avoid: list[str],
    rules: ContentRules,
    prompt_dir: Path = PROMPT_DIR,
    reference: list[str] | None = None,
) -> RenderedPrompt:
    """Takes the theme, a count, names to avoid and the research vocabulary only; no owner detail
    can reach it (NFR-4)."""
    if book.human_only:
        raise HumanOnlyBook(f"Book {book.slug!r} is human-only: no prompt is made for it")
    if not reference:
        raise BriefMissing(book.slug)
    theme = _theme_line(book)
    if not 1 <= count <= rules.max_names_per_prompt:
        raise ValueError(f"Ask for 1 to {rules.max_names_per_prompt} sub-themes at a time")
    template_text = (prompt_dir / f"{SUBTHEMES_TEMPLATE}.txt").read_text(encoding="utf-8")
    # The setting comes from the pack file, never from the owner, so no personal data can enter.
    setting = load_pack(book.story_pack).pack.setting if book.story_pack else None
    story_line = (
        f"This is a story book set on {setting}. Every sub-theme must fit that setting as well "
        "as the theme.\n\n"
        if setting
        else ""
    )
    text = Template(template_text).substitute(
        theme=theme,
        story_line=story_line,
        count=count,
        max_chars=rules.max_subtheme_chars,
        avoid="\n".join(f"- {name}" for name in avoid) or "- (none yet)",
        reference=", ".join(reference),
    )
    return RenderedPrompt(SUBTHEMES_TEMPLATE, _sha256(template_text), text, _sha256(text))


def _name_problems(name: str, rules: ContentRules, screens: list[Screen] | None) -> list[str]:
    if not name:
        return ["is empty"]
    if len(name) > rules.max_subtheme_chars:
        return [f"is {len(name)} characters; the limit is {rules.max_subtheme_chars}"]
    if not _NAME_CHARS.fullmatch(name):
        return ["use letters A-Z, spaces, hyphens and apostrophes only, starting with a letter"]
    problems = []
    # The whole name and each word: the trademark screen matches a whole entry, so "Nike shoes"
    # would pass on its joined form alone. A multi-word mark made of harmless words still would.
    for part in dict.fromkeys([name, *_NAME_PARTS.split(name)]):
        entry = to_entry(part.replace("'", ""))
        if not entry.grid:
            continue
        for screen in screens or []:
            reason = screen(entry)
            if reason:
                problems.append(f"{part!r} {reason}")
    return problems


def parse_subthemes_reply(
    raw: str,
    count: int,
    taken: set[str],
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> ParsedNames:
    """`taken` holds folded names already used in the book (saved lists and stored names)."""
    reply, problem = _load_reply(raw, _NamesReply, rules)
    if problem:
        return ParsedNames([], [], [problem])
    suggested = list(reply.subthemes)
    if not 1 <= len(suggested) <= count:
        problem = f"expected 1 to {count} sub-themes, got {len(suggested)}"
        return ParsedNames(suggested, [], [problem])
    accepted: list[str] = []
    name_errors: dict[str, list[str]] = {}
    seen: set[str] = set()
    for sent in suggested:
        name = sent.strip()
        problems = _name_problems(name, rules, screens)
        if not problems and fold_name(name) in taken:
            problems = ["is already used in this book"]
        if not problems and fold_name(name) in seen:
            problems = ["appears twice in the reply"]
        if problems:
            name_errors.setdefault(sent, []).extend(problems)
        else:
            seen.add(fold_name(name))
            accepted.append(name)
    return ParsedNames(suggested, accepted, [], name_errors)


def check_subthemes(
    session: Session,
    book: Book,
    count: int,
    raw: str,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> NamesCheck:
    """Everything save_subthemes does except writing."""
    used = used_names(session, book.id)
    # also refuses a human-only book, and a book with no research brief
    prompt = render_subthemes_prompt(
        book, count, used, rules, reference=brief_reference(session, book)
    )
    taken = {fold_name(name) for name in used}
    return NamesCheck(prompt, parse_subthemes_reply(raw, count, taken, rules, screens))


def save_subthemes(
    session: Session,
    book: Book,
    count: int,
    raw: str,
    names: list[str],
    chatbot_name: str,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> NameEvent:
    """Store the owner's reviewed names with the reply they came from. The page is stateless, so
    the reply is parsed again here; `names` (possibly edited or added to) are judged by the same
    per-name rules. They stay source="llm" however much they were edited (ADR 0012)."""
    chatbot = _chatbot_name(chatbot_name)
    check = check_subthemes(session, book, count, raw, rules, screens)
    if check.parsed.reply_errors:
        raise ValueError("; ".join(check.parsed.reply_errors))
    taken = {fold_name(name) for name in used_names(session, book.id)}
    accepted, problems = [], []
    for sent in names:
        name = sent.strip()
        found = _name_problems(name, rules, screens)
        if not found and fold_name(name) in taken:
            found = ["is already used in this book"]
        if found:
            problems += [f"{name or '(empty)'}: {problem}" for problem in found]
        else:
            taken.add(fold_name(name))  # so the same name twice in `names` is caught
            accepted.append(name)
    if not names or len(names) > count:
        problems.append(f"keep 1 to {count} sub-themes, not {len(names)}")
    if problems:
        raise ValueError("; ".join(problems))
    event = NameEvent(
        kind="subthemes",
        book_id=book.id,
        source="llm",
        model=chatbot,
        template_id=check.prompt.template_id,
        template_hash=check.prompt.template_hash,
        prompt_hash=check.prompt.prompt_hash,
        prompt=check.prompt.text,
        raw_reply=raw,
        names=accepted,
        diff={"suggested": check.parsed.suggested, "accepted": accepted},
    )
    try:
        session.add(event)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return event


# --- Research brief (ADR 0013, 0016). Same door, same rules: strict JSON, nothing repaired. ---


class _BriefReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    queries: list[StrictStr]
    sources: list[StrictStr]
    accessed_on: StrictStr
    vocabulary: list[StrictStr]


def latest_brief(session: Session, book_id: int) -> ResearchBrief | None:
    query = (
        select(ResearchBrief)
        .where(ResearchBrief.book_id == book_id)
        .order_by(ResearchBrief.id.desc())  # a correction is a newer row
    )
    return session.exec(query).first()


def brief_reference(session: Session, book: Book) -> list[str] | None:
    """The vocabulary a prompt carries, or None when the book has no brief."""
    brief = latest_brief(session, book.id)
    return list(brief.vocabulary) if brief else None


def _vocabulary_problems(
    vocabulary: list[str], rules: ContentRules, screens: list[Screen] | None
) -> list[str]:
    count = len(vocabulary)
    problems = []
    if not rules.research_min_vocabulary <= count <= rules.research_max_vocabulary:
        problems.append(
            f"vocabulary has {count} entries; keep {rules.research_min_vocabulary} to "
            f"{rules.research_max_vocabulary}"
        )
    seen: set[str] = set()
    for sent in vocabulary:
        entry = sent.strip()
        found = _name_problems(entry, rules, screens)
        if not found and len(_NAME_PARTS.split(entry)) > MAX_VOCABULARY_WORDS:
            # Short entries are what keep copied prose, and any instruction, out of the brief.
            found = [f"has more than {MAX_VOCABULARY_WORDS} words; vocabulary only, no prose"]
        if not found and fold_name(entry) in seen:
            found = ["appears twice"]
        seen.add(fold_name(entry))
        problems += [f"vocabulary {entry or '(empty)'!r}: {problem}" for problem in found]
    return problems


def check_brief(
    book: Book,
    raw: str,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    today: date | None = None,
) -> tuple[_BriefReply | None, list[str]]:
    """Return (the brief as sent, problems). The brief is usable only when there are no problems."""
    if book.human_only:
        raise HumanOnlyBook(f"Book {book.slug!r} is human-only: no research brief is taken for it")
    reply, problem = _load_reply(raw, _BriefReply, rules)
    if problem:
        return None, [problem]
    problems = []
    if not 1 <= len(reply.queries) <= rules.research_max_queries:
        problems.append(f"give 1 to {rules.research_max_queries} queries, not {len(reply.queries)}")
    for query in reply.queries:
        problems += [
            f"query {query.strip()!r}: {found}"
            for found in query_problems(query, book.theme, book.author, rules)
        ]
    problems += source_problems(reply.sources, rules)
    problems += date_problems(reply.accessed_on, today or date.today())
    problems += _vocabulary_problems(reply.vocabulary, rules, screens)
    return reply, problems


def save_brief(
    session: Session,
    book: Book,
    raw: str,
    writer_name: str,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    today: date | None = None,
) -> ResearchBrief:
    writer = _chatbot_name(writer_name)
    reply, problems = check_brief(book, raw, rules, screens, today)
    if problems:
        raise ValueError("; ".join(problems))
    brief = ResearchBrief(
        book_id=book.id,
        queries=[query.strip() for query in reply.queries],
        sources=[source.strip() for source in reply.sources],
        accessed_on=reply.accessed_on,
        vocabulary=[entry.strip() for entry in reply.vocabulary],
        model=writer,
    )
    try:
        session.add(brief)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return brief


# --- Research in claude.ai (ADR 0039). The owner carries each prompt and reply by hand. A prompt
# holds no owner detail, listing data or date, so its hash is the same at import. ---

RESEARCH_BRIEF_TEMPLATE = "research-brief.v1"
RESEARCH_SNAPSHOT_TEMPLATE = "research-snapshot.v1"
RESEARCH_THEMES_TEMPLATE = "research-themes.v1"


def _research_prompt(template_id: str, **values: object) -> RenderedPrompt:
    template_text = (PROMPT_DIR / f"{template_id}.txt").read_text(encoding="utf-8")
    text = Template(template_text).substitute(values)
    return RenderedPrompt(template_id, _sha256(template_text), text, _sha256(text))


def research_brief_prompt(book: Book, rules: ContentRules) -> RenderedPrompt:
    if book.human_only:
        raise HumanOnlyBook(f"Book {book.slug!r} is human-only: no prompt is made for it")
    return _research_prompt(
        RESEARCH_BRIEF_TEMPLATE,
        theme=_theme_line(book),
        max_queries=rules.research_max_queries,
        max_query_chars=rules.research_max_query_chars,
        min_sources=rules.research_min_sources,
        min_vocabulary=rules.research_min_vocabulary,
        max_vocabulary=rules.research_max_vocabulary,
        max_entry_chars=rules.max_subtheme_chars,
    )


def research_snapshot_prompt(keyword: str, research: ResearchRules) -> RenderedPrompt:
    keyword = " ".join(keyword.split())
    if not keyword or len(keyword) > 100 or not keyword.isprintable():
        raise ValueError("The keyword must be one line of 1-100 characters")
    return _research_prompt(
        RESEARCH_SNAPSHOT_TEMPLATE,
        keyword=keyword,
        keyword_json=json.dumps(keyword),
        max_books=research.max_books,
        max_autocomplete=research.max_autocomplete,
    )


def research_themes_prompt(rules: ContentRules, research: ResearchRules) -> RenderedPrompt:
    return _research_prompt(
        RESEARCH_THEMES_TEMPLATE,
        max_entry_chars=rules.max_subtheme_chars,
        max_entries=research.max_theme_entries,
    )


def check_snapshot_reply(
    raw: str, rules: ContentRules, research: ResearchRules, today: date
) -> tuple[Snapshot | None, list[str]]:
    """A chat reply often wraps the JSON in a code block; only what is around it is cut away."""
    if len(raw) > rules.max_reply_chars:
        return None, [f"the reply is {len(raw)} characters; the limit is {rules.max_reply_chars}"]
    json_text, problem = _extract_json(raw)
    if problem:
        return None, [problem]
    try:
        json.loads(json_text, object_pairs_hook=_no_duplicate_keys)
    except json.JSONDecodeError:
        pass  # check_snapshot reports it without repeating the text
    except ValueError:
        return None, ["the JSON has the same key twice"]
    return check_snapshot(json_text, research, today)


def check_themes_reply(
    raw: str,
    rules: ContentRules,
    research: ResearchRules,
    screens: list[Screen] | None = None,
    today: date | None = None,
) -> tuple[ThemesReply | None, list[str]]:
    """Return (the reply, problems). The reply is usable only when there are no problems."""
    reply, problem = _load_reply(raw, ThemesReply, rules)
    if problem:
        return None, [problem]
    problems = date_problems(reply.captured, today or date.today(), "captured")
    if not 1 <= len(reply.themes) <= research.max_theme_entries:
        problems.append(
            f"give 1 to {research.max_theme_entries} theme entries, not {len(reply.themes)}"
        )
    seen = set()
    for entry in reply.themes:
        theme = entry.theme.strip()
        found = _name_problems(theme, rules, screens)
        if not found and len(_NAME_PARTS.split(theme)) > MAX_VOCABULARY_WORDS:
            found = [f"has more than {MAX_VOCABULARY_WORDS} words; a theme is a topic, not a title"]
        category = entry.category.strip()
        # Finding a brand here keeps it out of the git-tracked ledger.
        for word in re.findall(r"[A-Za-z]+", category):
            for screen in screens or []:
                reason = screen(to_entry(word))
                if reason:
                    found = [*found, f"category word {word!r} {reason}"]
        place = (fold_name(theme), entry.chart, category.casefold(), entry.position)
        if place in seen:
            found = [*found, "appears twice at the same position"]
        seen.add(place)
        problems += [f"theme {theme or '(empty)'!r}: {reason}" for reason in found]
    return reply, problems


def save_themes_reply(
    folder: Path,
    raw: str,
    writer_name: str,
    rules: ContentRules,
    research: ResearchRules,
    screens: list[Screen] | None = None,
    today: date | None = None,
) -> tuple[Path, int]:
    """Themes are idea notes and never printed, so the stored file is their record and no database
    event is written. Returns the file and how many entries it holds."""
    writer = _chatbot_name(writer_name)
    reply, problems = check_themes_reply(raw, rules, research, screens, today)
    if problems:
        raise ValueError("; ".join(problems))
    prompt = research_themes_prompt(rules, research)
    record = ThemeFile(
        schema_version=THEMES_SCHEMA,
        captured=reply.captured,
        writer=writer,
        template_id=prompt.template_id,
        template_hash=prompt.template_hash,
        prompt_hash=prompt.prompt_hash,
        reply_hash=_sha256(raw.strip()),
        themes=reply.themes,
    )
    return write_theme_file(folder, record), len(reply.themes)


# --- Book concepts from claude.ai. Same door: strict JSON, nothing repaired. ---

RESEARCH_CONCEPT_TEMPLATE = "research-concept.v1"
MAX_NICHE_CHARS = 100


def research_concept_prompt(niche: str, rules: ContentRules) -> RenderedPrompt:
    niche = " ".join(niche.split())
    if not niche or len(niche) > MAX_NICHE_CHARS or not niche.isprintable():
        raise ValueError(f"The niche must be one line of 1-{MAX_NICHE_CHARS} characters")
    folded = niche.casefold()
    terms = [term.strip().casefold() for term in rules.research_forbidden_terms]
    if "@" in niche or any(term and term in folded for term in terms):
        raise ValueError("The niche holds an owner detail; a prompt holds none")
    return _research_prompt(RESEARCH_CONCEPT_TEMPLATE, niche=niche)


def check_concept_reply(
    raw: str,
    folder: Path,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    today: date | None = None,
) -> tuple[Concept | None, list[str]]:
    """Return (the concept, problems). It is usable only when there are no problems."""
    concept, problem = _load_reply(raw, Concept, rules)
    if problem:
        return None, [problem]
    today = today or date.today()
    problems = []
    for number, finding in enumerate(concept.findings, start=1):
        if (finding.url is None) != (finding.accessed is None):
            problems.append(f"finding {number}: give both url and accessed, or neither")
        elif finding.label == "observed" and finding.url is None:
            problems.append(f"finding {number}: an observed finding needs a url and a date")
        if finding.accessed:
            problems += [
                f"finding {number}: {found}"
                for found in date_problems(finding.accessed, today, "accessed")
            ]
    # The title may be printed, so its words pass the same screens as list words.
    for word in re.findall(r"[A-Za-z]+", concept.title):
        for screen in screens or []:
            if reason := screen(to_entry(word)):
                problems.append(f"title word {word!r} {reason}")
    problems += duplicate_problems(folder, concept)
    return concept, problems


def save_concept_reply(
    folder: Path,
    raw: str,
    writer_name: str,
    niche: str,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    today: date | None = None,
) -> Path:
    """A concept is planning text and is never printed, so its file is its record and no database
    event is written. It is saved as proposed: only the owner approves it."""
    writer = _chatbot_name(writer_name)
    concept, problems = check_concept_reply(raw, folder, rules, screens, today)
    if problems:
        raise ValueError("; ".join(problems))
    prompt = research_concept_prompt(niche or concept.niche, rules)
    record = ConceptFile(
        status=PROPOSED,
        book_slug=None,
        writer=writer,
        template_id=prompt.template_id,
        template_hash=prompt.template_hash,
        prompt_hash=prompt.prompt_hash,
        reply_hash=_sha256(raw.strip()),
        concept=concept,
    )
    return write_concept(folder, record)


# --- Case content (ADR 0019). Same door, same rules: strict JSON, nothing repaired. ---

CASE_STYLE = "voice-style.v1"  # added to every case prompt
FINALE = 0  # the position of the finale item; the mysteries are 1, 2, ...


def case_template_id(pack: StoryPack, part: int) -> str:
    """v2 prompts only for a pack with [narrative], v3 when it also names a series character,
    v4 when it also has [outline] (ADR 0021, ADR 0029, ADR 0031). A mystery of a pack with [rich]
    takes v5, or v6 with [prologue] (ADR 0009); with a character too, v7 and v8 (ADR 0029,
    amendment 2). Any other pack keeps v1."""
    if pack.rich and part != FINALE:
        if pack.character:
            version = "v8" if pack.prologue else "v7"
        else:
            version = "v6" if pack.prologue else "v5"
    elif pack.outline:
        version = "v4"
    elif pack.character:
        version = "v3"
    else:
        version = "v2" if pack.narrative else "v1"
    return f"cases-{'finale' if part == FINALE else 'mystery'}.{version}"


def _prologue_form(rules) -> str:
    """The printed form the prompt asks for: one block of prose, or a short list of panels."""
    if rules.mode == "prose":
        return (
            f'"text": the scene in present tense, short paragraphs, at most {rules.prose_chars} '
            "characters, on one line (use spaces between sentences)"
        )
    return (
        f'"panels": {rules.min_panels} to {rules.max_panels} one-line captions of at most '
        f"{rules.panel_chars} characters each"
    )


def case_label(part: int) -> str:
    return "Finale" if part == FINALE else f"Mystery {part}"


@dataclass(frozen=True)
class CaseCheck:
    prompt: RenderedPrompt
    value: dict | None  # what would be saved; None when anything is wrong
    errors: list[str]


@dataclass(frozen=True)
class CaseSaveResult:
    saved: str | None  # the label of the part that was saved, or None
    errors: list[str]


@dataclass(frozen=True)
class _CaseWork:
    pack: StoryPack
    lists: list[ContentItem]
    cases: list[ContentItem]
    mysteries: int
    reference: list[str]


def _story_work(session: Session, book: Book, total_puzzles: int) -> _CaseWork:
    """The gates every story command shares, in the order an author would hit them."""
    if book.human_only:
        raise HumanOnlyBook(f"Book {book.slug!r} is human-only: no prompt is made for it")
    reference = brief_reference(session, book)
    if not reference:
        raise BriefMissing(book.slug)
    if not book.story_pack:
        raise ValueError(
            f"Book {book.slug!r} has no story pack: run set-story --book {book.slug} --pack <id>"
        )
    pack = load_pack(book.story_pack).pack
    per_mystery = pack.puzzles_per_mystery
    if total_puzzles % per_mystery:
        raise ValueError(
            f"{total_puzzles} puzzles do not divide into mysteries of {per_mystery}; "
            "resize the book first"
        )
    lists = saved_items(session, book.id)
    if len(lists) != total_puzzles:
        raise ValueError(
            f"Save all {total_puzzles} word lists before the cases; {len(lists)} are saved"
        )
    mysteries = total_puzzles // per_mystery
    return _CaseWork(pack, lists, saved_cases(session, book.id), mysteries, reference)


def _case_work(session: Session, book: Book, part: int, total_puzzles: int) -> _CaseWork:
    """The story gates, then those of one part."""
    work = _story_work(session, book, total_puzzles)
    if not 0 <= part <= work.mysteries:
        raise ValueError(f"The part is 0 (the finale) or a mystery from 1 to {work.mysteries}")
    if part != FINALE:
        finale = next((item for item in work.cases if item.position == FINALE), None)
        if finale is None:
            raise ValueError(
                f"Save the finale first (part 0): the {case_label(part)} prompt needs it"
            )
        _check_saved_finale(work.pack, finale.value)
    return work


def _check_saved_finale(pack: StoryPack, finale: dict) -> None:
    """A mystery builds on what the pack's sections put in the finale."""
    for section, key, name in (
        (pack.narrative, "detective", "detective"),
        (pack.outline, "outline", "story outline"),
    ):
        if section and key not in finale:
            raise ValueError(f"The saved finale has no {name}; it was saved for another pack")


def _grammar_lines(pack: StoryPack) -> str:
    lines = []
    for kind, slots in (RICH_FACT_SLOTS if pack.rich else FACT_SLOTS).items():
        names = ", ".join(f'"<{slot}>"' for slot in slots)
        sentence = pack.clues[kind].format(*(f"<{slot}>" for slot in slots))
        lines.append(f'- {{"fact": "{kind}", "names": [{names}]}}  prints: {sentence}')
    return "\n".join(lines)


def _case_subthemes(lists: list[ContentItem], per_mystery: int) -> str:
    """Each case's puzzle names, so the outline plans a setting that fits lists already saved."""
    return "\n".join(
        f"{start // per_mystery + 1}. "
        + ", ".join(item.subtheme for item in lists[start : start + per_mystery])
        for start in range(0, len(lists), per_mystery)
    )


def _outline_values(finale: dict, part: int) -> dict:
    """One mystery's part of the outline, and every case's step so it fits its neighbours."""
    entry = finale["outline"][part - 1]
    steps = "\n".join(
        f"{other['case']}. {other['step']}" + (" (this mystery)" if other["case"] == part else "")
        for other in finale["outline"]
    )
    return {
        "thread": finale["thread"],
        "payoff": finale["payoff"],
        "story_steps": steps,
        "setting": entry["setting"],
        "premise": entry["premise"],
        "step": entry["step"],
    }


def _with_style(template_text: str, prompt_dir: Path) -> str:
    """Put the writing style rules (docs/voice-style.md) before the reply instruction, which
    stays last. The template files stay as they were, so the style has its own version."""
    style = (prompt_dir / f"{CASE_STYLE}.txt").read_text(encoding="utf-8")
    rules, ask, shape = template_text.rpartition("\nReply with JSON")
    if not ask:
        raise ValueError("a case prompt must end with its reply instruction")
    return f"{rules}\n{style}{ask}{shape}"


def render_case_prompt(
    book: Book, work: _CaseWork, part: int, prompt_dir: Path = PROMPT_DIR
) -> RenderedPrompt:
    """Takes the theme, the pack's labels, saved word lists and saved cases only; no owner detail
    can reach it (NFR-4)."""
    theme = _theme_line(book)
    pack, per_mystery = work.pack, work.pack.puzzles_per_mystery
    template_id = case_template_id(pack, part)
    template_text = _with_style(
        (prompt_dir / f"{template_id}.txt").read_text(encoding="utf-8"), prompt_dir
    )
    values = {
        "theme": theme,
        "reference": ", ".join(work.reference),
        "mysteries": work.mysteries,
        "per_mystery": per_mystery,
        "total": len(work.lists),
        "max_confession": MAX_CONFESSION_CHARS,
        "port_label": pack.labels.port,
    }
    narrative = pack.narrative
    if pack.character:
        values["character"] = load_character(pack.character).spec.description
    if narrative:
        values |= {
            "max_name": MAX_NAME_CHARS,
            "max_prologue": narrative.prologue_chars,
            "max_epilogue": narrative.epilogue_chars,
        }
    outline = pack.outline
    if outline:
        values |= {
            "max_thread": outline.thread_chars,
            "max_payoff": outline.payoff_chars,
            "max_premise": outline.premise_chars,
            "max_step": outline.step_chars,
            "story_setting": pack.setting or "the theme above",
            "case_subthemes": _case_subthemes(work.lists, per_mystery),
        }
    if part != FINALE:
        chunk = work.lists[(part - 1) * per_mystery : part * per_mystery]
        others = [item.value for item in work.cases if item.position not in (FINALE, part)]
        finale = next(item for item in work.cases if item.position == FINALE)
        values |= {
            "number": part,
            "clue_count": per_mystery,
            "board_size": pack.board_size,
            "board_names": pack.board_size * 3,
            "suspect_label": pack.labels.suspect,
            "place_label": pack.labels.place,
            "item_label": pack.labels.item,
            "used_ports": ", ".join(other["port"] for other in others) or "(none yet)",
            "puzzles": "\n".join(
                f"{number}. {item.subtheme}: {', '.join(item.value)}"
                for number, item in enumerate(chunk, start=1)
            ),
            "phrase": finale.value["phrase"],
            "grammar": _grammar_lines(pack),
            "hint_count": HINT_COUNT,
            "max_hint": MAX_HINT_CHARS,
            "max_name": MAX_NAME_CHARS,
        }
        if pack.rich:
            values |= {
                "board_names": pack.board_size * 6,
                "motive_label": pack.rich.motive,
                "window_label": pack.rich.window,
                "method_label": pack.rich.method,
                "max_clue_letters": pack.rich.max_clue_letters,
                "min_steps": pack.rich.min_steps,
            }
        if pack.prologue:
            values |= {
                "prologue_traits": ", ".join(pack.prologue.traits),
                "max_trait_tags": pack.prologue.max_traits_per_suspect,
                "prologue_kind": expected_kind(part),
                "prologue_form": _prologue_form(pack.prologue),
            }
        if narrative:
            values |= {
                "detective": finale.value["detective"],
                "prologue": finale.value["prologue"],
                "max_opening": narrative.opening_chars,
                "max_beat": narrative.beat_chars,
                "max_reveal": narrative.reveal_chars,
                "place_tags": ", ".join(narrative.place_tags),
                "item_tags": ", ".join(narrative.item_tags),
            }
        if outline:
            values |= _outline_values(finale.value, part)
    # substitute, not safe_substitute: a missing field must fail loudly.
    text = Template(template_text).substitute(values)
    return RenderedPrompt(
        f"{template_id}+{CASE_STYLE}", _sha256(template_text), text, _sha256(text)
    )


def case_prompt(session: Session, book: Book, part: int, total_puzzles: int) -> RenderedPrompt:
    return render_case_prompt(book, _case_work(session, book, part, total_puzzles), part)


def check_case_reply(
    session: Session,
    book: Book,
    part: int,
    raw: str,
    total_puzzles: int,
    min_font_pt: float,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    revise: bool = False,
    real_names: list[RealName] | None = None,
    beat_problem: Callable[[str], str | None] | None = None,
) -> CaseCheck:
    """Everything save_case_reply does except writing. Also what the dry-run command shows.
    `revise` must be set on purpose: it is the only way to save a part a second time (ADR 0037)."""
    work = _case_work(session, book, part, total_puzzles)
    prompt = render_case_prompt(book, work, part)
    saved = any(item.position == part for item in work.cases)
    if saved and not revise:
        return CaseCheck(prompt, None, [f"{case_label(part)} is already saved for this book"])
    if revise and not saved:
        problem = f"{case_label(part)} is not saved yet, so there is nothing to revise"
        return CaseCheck(prompt, None, [problem])
    reply, problem = _load_reply(raw, FinaleReply if part == FINALE else MysteryReply, rules)
    if problem:
        return CaseCheck(prompt, None, [problem])
    if part == FINALE:
        problems = finale_problems(reply, total_puzzles, screens or [], work.pack)
        value = finale_value(reply)
    else:
        per_mystery = work.pack.puzzles_per_mystery
        others = [item.value for item in work.cases if item.position not in (FINALE, part)]
        finale = next(item for item in work.cases if item.position == FINALE)
        context = MysteryContext(
            pack=work.pack,
            number=part,
            puzzle_words=[
                item.value for item in work.lists[(part - 1) * per_mystery : part * per_mystery]
            ],
            first_index=(part - 1) * per_mystery,
            book_seed=book.seed,
            grid_size=book.grid_size,
            min_font_pt=min_font_pt,
            used_ports={fold_name(other["port"]) for other in others},
            phrase=finale.value["phrase"],
            other_clues=[clue for other in others for clue in rendered_clues(work.pack, other)],
            screens=screens or [],
            planned_port=finale.value["outline"][part - 1]["setting"]
            if work.pack.outline
            else None,
        )
        problems = mystery_problems(reply, context)
        value = mystery_value(reply)
        if beat_problem:
            # Room on the page, checked now so that the build does not fail later.
            problems += [
                found for beat in value.get("beats") or [] if (found := beat_problem(beat))
            ]
    # The owner's list is the last word, so a reply is checked against it whatever else passed.
    problems += real_name_problems(value, real_names or [])
    return CaseCheck(prompt, None if problems else value, problems)


def _save_reply_items(
    session: Session, items: list[ContentItem], writer: str, prompt: RenderedPrompt, raw: str
) -> None:
    """Each item and its source="llm" event, in one transaction: all or none."""
    try:
        for item in items:
            session.add(item)
            session.flush()  # the event needs the item id; nothing is final until the commit
            session.add(_reply_event(item.id, writer, prompt, raw))
        session.commit()
    except Exception:
        session.rollback()
        raise


def save_case_reply(
    session: Session,
    book: Book,
    part: int,
    raw: str,
    writer_name: str,
    total_puzzles: int,
    min_font_pt: float,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    revise: bool = False,
    real_names: list[RealName] | None = None,
    beat_problem: Callable[[str], str | None] | None = None,
) -> CaseSaveResult:
    """The case and its source="llm" event are written in one transaction, like a word list.
    A revision is a new item with a new event; the earlier item and its event stay in the log."""
    writer = _chatbot_name(writer_name)
    check = check_case_reply(
        session,
        book,
        part,
        raw,
        total_puzzles,
        min_font_pt,
        rules,
        screens,
        revise,
        real_names,
        beat_problem,
    )
    if check.value is None:
        return CaseSaveResult(None, check.errors)
    label = case_label(part)
    key = f"case:{label.casefold()}"
    if revise:
        key += f":r{case_revisions(session, book.id)[part] + 1}"
    item = ContentItem(
        book_id=book.id,
        kind=CASE,
        position=part,
        subtheme=label,
        subtheme_key=key,
        value=check.value,
    )
    _save_reply_items(session, [item], writer, check.prompt, raw)
    return CaseSaveResult(label, [])


# --- Case picture phrases (ADR 0024). Same door, same rules: strict JSON, nothing repaired. ---

ILLUSTRATIONS_TEMPLATE = "illustrations.v1"


@dataclass(frozen=True)
class IllustrationCheck:
    prompt: RenderedPrompt
    phrases: dict[int, str] | None  # mystery number -> object; None when anything is wrong
    errors: list[str]


@dataclass(frozen=True)
class _IllustrationWork:
    solutions: dict[int, list[str]]  # mystery number -> its culprit, place and item
    prompt: RenderedPrompt


def _opening_mysteries(work: _CaseWork, wanted: str) -> list[ContentItem]:
    """Every mystery of a book whose pack prints opening pages; `wanted` names what needs them."""
    if work.pack.narrative is None:
        raise ValueError(
            f"Story pack {work.pack.id} has no [narrative] section, so its mysteries have no "
            "opening page to put a picture on"
        )
    mysteries = [item for item in work.cases if item.position != FINALE]
    missing = sorted(set(range(1, work.mysteries + 1)) - {item.position for item in mysteries})
    if missing:
        raise ValueError(f"Save every mystery before the {wanted}s; missing: {missing}")
    if any("opening" not in item.value for item in mysteries):
        raise ValueError("A saved mystery has no opening; it was saved for another pack")
    return mysteries


def _openings(mysteries: list[ContentItem]) -> str:
    return "\n".join(
        f"Case {item.position} ({item.value['port']}): {item.value['opening']}"
        for item in mysteries
    )


def _illustration_work(session: Session, book: Book, total_puzzles: int) -> _IllustrationWork:
    """The case gates first, then: a pack with opening pages, and every mystery saved."""
    mysteries = _opening_mysteries(_story_work(session, book, total_puzzles), "picture phrase")
    if saved_illustrations(session, book.id):
        raise ValueError("The picture phrases are already saved; they cannot be replaced")
    solutions = {item.position: answer_names(item.value) for item in mysteries}
    return _IllustrationWork(solutions, _render_illustration_prompt(book, mysteries))


def _render_illustration_prompt(book: Book, mysteries: list[ContentItem]) -> RenderedPrompt:
    """Takes the theme and the saved port and opening of each mystery only: no owner detail
    (NFR-4), and no solution, so the prompt cannot lead the picture to it."""
    theme = _theme_line(book)
    path = PROMPT_DIR / f"{ILLUSTRATIONS_TEMPLATE}.txt"
    template_text = path.read_text(encoding="utf-8")
    openings = _openings(mysteries)
    # substitute, not safe_substitute: a missing field must fail loudly.
    text = Template(template_text).substitute(
        theme=theme, openings=openings, max_object=MAX_OBJECT_CHARS
    )
    return RenderedPrompt(ILLUSTRATIONS_TEMPLATE, _sha256(template_text), text, _sha256(text))


def illustration_prompt(session: Session, book: Book, total_puzzles: int) -> RenderedPrompt:
    return _illustration_work(session, book, total_puzzles).prompt


def check_illustration_reply(
    session: Session,
    book: Book,
    raw: str,
    total_puzzles: int,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> IllustrationCheck:
    """Everything save_illustration_reply does except writing."""
    work = _illustration_work(session, book, total_puzzles)
    reply, problem = _load_reply(raw, IllustrationsReply, rules)
    if problem:
        return IllustrationCheck(work.prompt, None, [problem])
    problems = illustration_problems(reply, work.solutions, screens or [])
    if problems:
        return IllustrationCheck(work.prompt, None, problems)
    phrases = {entry.case: entry.object.strip() for entry in reply.illustrations}
    return IllustrationCheck(work.prompt, dict(sorted(phrases.items())), [])


def save_illustration_reply(
    session: Session,
    book: Book,
    raw: str,
    writer_name: str,
    total_puzzles: int,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> IllustrationCheck:
    """Every phrase of the reply and its source="llm" event, in one transaction: all or none."""
    writer = _chatbot_name(writer_name)
    check = check_illustration_reply(session, book, raw, total_puzzles, rules, screens)
    if check.phrases is None:
        return check
    items = [
        ContentItem(
            book_id=book.id,
            kind=ILLUSTRATION,
            position=number,
            subtheme=f"Case picture {number}",
            subtheme_key=f"{ILLUSTRATION}:case-{number}",
            value={"object": phrase},
        )
        for number, phrase in check.phrases.items()
    ]
    _save_reply_items(session, items, writer, check.prompt, raw)
    return check


# --- Case scene descriptions (ADR 0029). Same door, same rules: strict JSON, nothing repaired. ---

CASE_SCENES_TEMPLATE = "scenes.v1"
# The text sent to the local image model with one saved description; no reply comes back to the app.
CASE_SCENE_IMAGE_TEMPLATE = "scene-image.v1"
# The same two for a pack with a companion, which joins the character in each scene (ADR 0032).
COMPANION_SCENES_TEMPLATE = "scenes.v2"
COMPANION_SCENE_IMAGE_TEMPLATE = "scene-image.v2"
SCENE_WIDTH_PX, SCENE_HEIGHT_PX = 768, 576  # the 4:3 a scene prints at


@dataclass(frozen=True)
class CaseSceneCheck:
    prompt: RenderedPrompt
    descriptions: dict[int, str] | None  # mystery number -> scene; None when anything is wrong
    errors: list[str]


@dataclass(frozen=True)
class _CaseSceneWork:
    character: Character
    companion: Companion | None
    solutions: dict[int, list[str]]  # mystery number -> its culprit, place and item
    saved: dict[int, str]  # mystery number -> the description that counts now
    prompt: RenderedPrompt


def _case_scene_work(
    session: Session, book: Book, total_puzzles: int, root: Path | None
) -> _CaseSceneWork:
    """The opening-page gates, then a pack with a series character that passes its licence gate,
    and for a companion pack the book's companion under `root` through its gate too (ADR 0032)."""
    work = _story_work(session, book, total_puzzles)
    if work.pack.character is None:
        raise ValueError(
            f"Story pack {work.pack.id} names no series character, so its books take no scenes"
        )
    character = load_character(work.pack.character)  # one that fails its gate gets no scene
    rules = work.pack.companion
    companion, values, template_id = None, {}, CASE_SCENES_TEMPLATE
    if rules:
        if root is None:
            raise ValueError(
                f"Story pack {work.pack.id} has a companion; its scenes need the project folder"
            )
        companion = load_companion(companion_folder(root, book.slug), rules.id)
        values = {"companion": companion.spec.description, "companion_role": rules.role}
        template_id = COMPANION_SCENES_TEMPLATE
    mysteries = _opening_mysteries(work, "scene")
    solutions = {item.position: answer_names(item.value) for item in mysteries}
    saved = {
        item.position: item.value["description"] for item in saved_case_scenes(session, book.id)
    }
    prompt = _render_case_scene_prompt(book, mysteries, template_id, values)
    return _CaseSceneWork(character, companion, solutions, saved, prompt)


def _render_case_scene_prompt(
    book: Book, mysteries: list[ContentItem], template_id: str, companion: dict[str, str]
) -> RenderedPrompt:
    """The theme, each mystery's port and opening and, with a companion, its description and its
    role in the pack: no owner detail (NFR-4) and no solution."""
    path = PROMPT_DIR / f"{template_id}.txt"
    template_text = path.read_text(encoding="utf-8")
    # substitute, not safe_substitute: a missing field must fail loudly.
    text = Template(template_text).substitute(
        theme=_theme_line(book),
        openings=_openings(mysteries),
        max_description=MAX_SCENE_CHARS,
        **companion,
    )
    return RenderedPrompt(template_id, _sha256(template_text), text, _sha256(text))


def case_scene_prompt(
    session: Session, book: Book, total_puzzles: int, root: Path | None = None
) -> RenderedPrompt:
    """`root` is the project folder; only a pack with a companion reads from it."""
    return _case_scene_work(session, book, total_puzzles, root).prompt


def check_case_scene_reply(
    session: Session,
    book: Book,
    raw: str,
    total_puzzles: int,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    root: Path | None = None,
) -> CaseSceneCheck:
    """Everything save_case_scene_reply does except writing."""
    work = _case_scene_work(session, book, total_puzzles, root)
    reply, problem = _load_reply(raw, CaseScenesReply, rules)
    if problem:
        return CaseSceneCheck(work.prompt, None, [problem])
    required = [number for number in work.solutions if number not in work.saved]
    problems = case_scene_problems(reply, work.solutions, screens or [], required)
    if problems:
        return CaseSceneCheck(work.prompt, None, problems)
    descriptions = {entry.case: entry.description.strip() for entry in reply.scenes}
    return CaseSceneCheck(work.prompt, dict(sorted(descriptions.items())), [])


def save_case_scene_reply(
    session: Session,
    book: Book,
    raw: str,
    writer_name: str,
    total_puzzles: int,
    rules: ContentRules,
    screens: list[Screen] | None = None,
    root: Path | None = None,
) -> CaseSceneCheck:
    """Every description of the reply and its source="llm" event, in one transaction. A mystery
    that already has one gets a new revision; the earlier item stays in the log."""
    writer = _chatbot_name(writer_name)
    check = check_case_scene_reply(session, book, raw, total_puzzles, rules, screens, root)
    if check.descriptions is None:
        return check
    revisions = case_scene_revisions(session, book.id)
    items = [
        ContentItem(
            book_id=book.id,
            kind=CASE_SCENE,
            position=number,
            subtheme=f"Case scene {number}",
            subtheme_key=f"{CASE_SCENE}:case-{number}:r{revisions[number] + 1}",
            value={"description": description},
        )
        for number, description in check.descriptions.items()
    ]
    _save_reply_items(session, items, writer, check.prompt, raw)
    return check


def case_scene_jobs(
    session: Session,
    book: Book,
    total_puzzles: int,
    first_seed: int,
    seeds: int,
    root: Path | None = None,
) -> list[dict]:
    """Image jobs for tools/image_art/generate.py, one for each saved description and seed. The
    app calls no image model. A prompt holds the fixed style, the character's sentence, a
    companion's sentence and the saved description only (NFR-4)."""
    if seeds < 1 or first_seed < 0:
        raise ValueError("Give at least one seed, and a first seed of 0 or more")
    work = _case_scene_work(session, book, total_puzzles, root)
    if not work.saved:
        raise ValueError("No scene description is saved: run scene-prompt, then save-scenes")
    revisions = case_scene_revisions(session, book.id)
    character = work.character.spec
    # Files in ComfyUI's input folder: our own pictures of the character and the companion.
    references = [scene_reference_name(character.id)]
    values = {"character": character.description}
    template_id = CASE_SCENE_IMAGE_TEMPLATE
    if work.companion:
        companion = work.companion.spec
        references.append(companion_reference_name(book.slug, companion.id))
        values["companion"] = companion.description
        template_id = COMPANION_SCENE_IMAGE_TEMPLATE
    template = (PROMPT_DIR / f"{template_id}.txt").read_text(encoding="utf-8")
    jobs = []
    for number, description in sorted(work.saved.items()):
        prompt = Template(template.strip()).substitute(values, scene=description)
        for offset in range(seeds):
            seed = first_seed + (number - 1) * seeds + offset
            jobs.append(
                {
                    "name": f"scene_{book.slug}_c{number}_r{revisions[number]}_s{seed}",
                    "prompt": prompt,
                    "seed": seed,
                    "width": SCENE_WIDTH_PX,
                    "height": SCENE_HEIGHT_PX,
                    "references": list(references),
                }
            )
    return jobs


COVER_DESIGN = "cover"  # an images item (ADR 0015); never a word list or a case
INTERIOR_ART = "interior_art"  # an images item too (ADR 0024)


def _record_images_item(
    session: Session, item: ContentItem, writer: str, template_id: str, template_hash: str
) -> bool:
    """Save an images item and its source="llm" event in one transaction, once per book and key."""
    existing = session.exec(
        select(ContentItem).where(
            ContentItem.book_id == item.book_id, ContentItem.subtheme_key == item.subtheme_key
        )
    ).first()
    if existing is not None:
        return False
    try:
        session.add(item)
        session.flush()  # the event needs the item id; nothing is final until the commit
        session.add(
            ProvenanceEvent(
                content_item_id=item.id,
                source="llm",
                model=writer,
                template_id=template_id,
                template_hash=template_hash,
            )
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return True


def record_cover_design(
    session: Session,
    book: Book,
    template_id: str,
    version: int,
    template_hash: str,
    origin: str,
    writer_name: str,
) -> bool:
    """Count a Claude-written cover template as AI images under the draft-one rule (ADR 0015).

    Returns True when a new item and its source="llm" event were written in one transaction. The
    same template version is recorded once per book, so a rebuild adds nothing. A template the
    owner wrote records nothing here. Call this before the cover is built: a build that then
    fails over-claims "yes", which is the safe direction.
    """
    if origin != "claude":
        return False
    writer = _chatbot_name(writer_name)
    label = f"{template_id}.v{version}"
    # The hash is in the key: a redrawn illustration or a new font is a new design, recorded again.
    key = f"{COVER_DESIGN}:{label}:{template_hash[:12]}"
    return _record_images_item(
        session,
        ContentItem(
            book_id=book.id,
            kind=COVER_DESIGN,
            category="images",
            position=0,
            subtheme=f"cover template {label}",
            subtheme_key=key,
            value={"template": template_id, "version": version, "origin": origin},
        ),
        writer,
        f"cover.{label}",
        template_hash,
    )


def record_interior_art(
    session: Session,
    book: Book,
    pack: str,
    art_hash: str,
    tags: list[str],
    models: str,
    cases: list[int],
    scenes: list[int] | None = None,
) -> bool:
    """Count model-traced interior art as AI images under the draft-one rule (ADR 0024).

    `models` names the image models from the licence records. Returns True when a new item and its
    source="llm" event were written in one transaction; the same art is recorded once per book.
    Call this before the interior is built: a build that then fails over-claims "yes".
    """
    # Not held to MAX_CHATBOT_NAME: the licence file is not exported, so provenance.json is
    # where every name must appear in full. The art gate refuses blank and multi-line names.
    key = f"{INTERIOR_ART}:{pack}:{art_hash[:12]}"
    return _record_images_item(
        session,
        ContentItem(
            book_id=book.id,
            kind=INTERIOR_ART,
            category="images",
            position=0,
            subtheme=f"interior art {pack} {art_hash[:12]}",
            subtheme_key=key,
            # "scenes" only when there are some, so an item reads as it did before ADR 0029.
            value={"pack": pack, "tags": tags, "cases": cases}
            | ({"scenes": scenes} if scenes else {}),
        ),
        models,
        f"interior-art.{pack}",
        art_hash,
    )


# --- Listing copy (B1): the headline and hook of the listing description. Same door, same rules:
# strict JSON, nothing repaired. A program adds every count and list around them. ---

LISTING_COPY_TEMPLATE = "listing-copy.v1"
_FACT_SETTINGS = 10  # settings or sub-themes named in the prompt's facts


@dataclass(frozen=True)
class ListingCopyCheck:
    prompt: RenderedPrompt
    copy: dict[str, str] | None  # headline and hook; None when anything is wrong
    errors: list[str]


def _listing_facts(data: BookSpec, grid_size: int | None) -> tuple[str, set[int]]:
    """The prompt's facts and the counts a number word may stand for. Both come from the built
    book, so the copy cannot state a number the listing's own details do not."""
    lines = [f"Word search puzzles: {len(data.puzzles)}", f"Pages: {data.page_count}"]
    counts = {len(data.puzzles), data.page_count}
    if grid_size:
        lines.append(f"Grid size: {grid_size} x {grid_size}")
        counts.add(grid_size)
    if data.story:
        mysteries = len(data.story.mysteries)
        counts.add(mysteries)
        lines.append(f"Mysteries to solve: {mysteries}, then one final puzzle")
        lines.append("Settings: " + ", ".join(mystery.port for mystery in data.story.mysteries))
    else:
        names = ", ".join(puzzle.subtheme for puzzle in data.puzzles[:_FACT_SETTINGS])
        lines.append(f"Themes: {names}")
    return "\n".join(lines), counts


def listing_copy_prompt(book: Book, data: BookSpec, grid_size: int | None) -> RenderedPrompt:
    """Takes the theme and the book's own counts and names only: no owner detail (NFR-4)."""
    if book.human_only:
        raise HumanOnlyBook(f"Book {book.slug!r} is human-only: no prompt is made for it")
    path = PROMPT_DIR / f"{LISTING_COPY_TEMPLATE}.txt"
    template_text = path.read_text(encoding="utf-8")
    text = Template(template_text).substitute(
        theme=_theme_line(book),
        facts=_listing_facts(data, grid_size)[0],
        max_headline=MAX_HEADLINE_CHARS,
        max_hook=MAX_HOOK_CHARS,
    )
    return RenderedPrompt(LISTING_COPY_TEMPLATE, _sha256(template_text), text, _sha256(text))


def check_listing_copy_reply(
    book: Book,
    data: BookSpec,
    grid_size: int | None,
    raw: str,
    rules: ContentRules,
    banned_words: list[str],
    screens: list[Screen] | None = None,
) -> ListingCopyCheck:
    """Everything save_listing_copy_reply does except writing."""
    prompt = listing_copy_prompt(book, data, grid_size)
    reply, problem = _load_reply(raw, ListingCopyReply, rules)
    if problem:
        return ListingCopyCheck(prompt, None, [problem])
    counts = _listing_facts(data, grid_size)[1]
    problems = listing_copy_problems(reply, counts, banned_words, screens or [])
    if problems:
        return ListingCopyCheck(prompt, None, problems)
    return ListingCopyCheck(
        prompt, {"headline": reply.headline.strip(), "hook": reply.hook.strip()}, []
    )


def save_listing_copy_reply(
    session: Session,
    book: Book,
    data: BookSpec,
    grid_size: int | None,
    raw: str,
    writer_name: str,
    rules: ContentRules,
    banned_words: list[str],
    screens: list[Screen] | None = None,
) -> ListingCopyCheck:
    """The copy and its source="llm" event in one transaction. A later reply adds a newer item;
    the first stays in provenance, so the text disclosure stays YES."""
    writer = _chatbot_name(writer_name)
    check = check_listing_copy_reply(book, data, grid_size, raw, rules, banned_words, screens)
    if check.copy is None:
        return check
    position = listing_copy_count(session, book.id) + 1
    item = ContentItem(
        book_id=book.id,
        kind=LISTING_COPY,
        position=position,
        subtheme=f"Listing copy {position}",
        subtheme_key=f"{LISTING_COPY}:{position}",
        value=check.copy,
    )
    _save_reply_items(session, [item], writer, check.prompt, raw)
    return check
