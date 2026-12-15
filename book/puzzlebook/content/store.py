"""Reads saved lists and checks new ones against them. Writes nothing.

Each door (llm.py, manual.py) builds its own provenance events, so the source of an item is
decided in exactly one place per door.
"""

from collections import Counter

from sqlmodel import Session, select

from puzzlebook.config import Config, ContentRules
from puzzlebook.content.story_book import story_content
from puzzlebook.content.wordlists import Screen, WordEntry, to_entry, validate_book_lists
from puzzlebook.core.books import book_config
from puzzlebook.core.models import Book, BookSpec, ContentItem, NameEvent, PuzzleContent
from puzzlebook.core.scene import theme_family
from puzzlebook.core.story_shape import printed_page_count
from puzzlebook.puzzles.base import ContentSpec


def fold_name(name: str) -> str:
    return " ".join(name.split()).casefold()


WORDLIST = "wordlist"
CASE = "case"  # ADR 0019: one item per mystery, and position 0 for the finale
ILLUSTRATION = "illustration"  # ADR 0024: the object of one mystery's picture
CASE_SCENE = "scene"  # ADR 0029: the description of one mystery's scene picture
LISTING_COPY = "listing_copy"  # the headline and hook of the listing description (B1)


def _items_of_kind(session: Session, book_id: int, kind: str) -> list[ContentItem]:
    query = (
        select(ContentItem)
        .where(ContentItem.book_id == book_id, ContentItem.kind == kind)
        .order_by(ContentItem.position)
    )
    return list(session.exec(query))


def saved_items(session: Session, book_id: int) -> list[ContentItem]:
    """The book's word lists. Case items (ADR 0019) are read by `saved_cases`, so every reader of
    lists, from the build to the similarity check, stays blind to them."""
    return _items_of_kind(session, book_id, WORDLIST)


def saved_cases(session: Session, book_id: int) -> list[ContentItem]:
    """The finale (position 0) and the mysteries saved so far, in order. A revision is a new item
    (ADR 0037), so the newest item saved for a part is the one that counts."""
    items = sorted(_items_of_kind(session, book_id, CASE), key=lambda item: item.id)
    latest = {item.position: item for item in items}
    return [latest[position] for position in sorted(latest)]


def case_revisions(session: Session, book_id: int) -> Counter[int]:
    """How many times each part has been saved. The key of a new revision comes from it."""
    return Counter(item.position for item in _items_of_kind(session, book_id, CASE))


def saved_illustrations(session: Session, book_id: int) -> list[ContentItem]:
    """The picture phrases, in mystery order (position is the mystery number)."""
    return _items_of_kind(session, book_id, ILLUSTRATION)


def saved_case_scenes(session: Session, book_id: int) -> list[ContentItem]:
    """The scene description of each mystery that has one, in mystery order. A correction is a new
    item (ADR 0029), so the latest one saved for a mystery is the one that counts."""
    items = sorted(_items_of_kind(session, book_id, CASE_SCENE), key=lambda item: item.id)
    latest = {item.position: item for item in items}
    return [latest[number] for number in sorted(latest)]


def saved_listing_copy(session: Session, book_id: int) -> ContentItem | None:
    """The newest headline and hook. A correction is a new item, so history stays in provenance."""
    items = _items_of_kind(session, book_id, LISTING_COPY)
    return max(items, key=lambda item: item.id, default=None)


def listing_copy_count(session: Session, book_id: int) -> int:
    return len(_items_of_kind(session, book_id, LISTING_COPY))


def case_scene_revisions(session: Session, book_id: int) -> Counter[int]:
    """How many descriptions have been saved for each mystery."""
    return Counter(item.position for item in _items_of_kind(session, book_id, CASE_SCENE))


def next_position(items: list[ContentItem]) -> int:
    return max((item.position for item in items), default=0) + 1


def name_events(session: Session, book_id: int) -> list[NameEvent]:
    """The book's chatbot sub-theme events, oldest first (by id, which only grows)."""
    query = (
        select(NameEvent)
        .where(NameEvent.book_id == book_id, NameEvent.kind == "subthemes")
        .order_by(NameEvent.id)
    )
    return list(session.exec(query))


def name_event_for(session: Session, book_id: int, subtheme: str) -> int | None:
    """The earliest chatbot event that gave this sub-theme name, or None. Both doors call it when
    they save a list, so typing the words by hand does not hide where the name came from."""
    key = fold_name(subtheme)
    for event in name_events(session, book_id):
        if key in {fold_name(name) for name in event.names}:
            return event.id
    return None


def suggested_names(session: Session, book_id: int) -> list[str]:
    """Stored chatbot names that no saved list uses yet, in the order they were accepted."""
    used = {item.subtheme_key for item in saved_items(session, book_id)}
    names, seen = [], set()
    for event in name_events(session, book_id):
        for name in event.names:
            key = fold_name(name)
            if key not in used and key not in seen:
                seen.add(key)
                names.append(name)
    return names


def used_names(session: Session, book_id: int) -> list[str]:
    """Every sub-theme a new suggestion must not repeat: saved lists, then stored names."""
    names = [item.subtheme for item in saved_items(session, book_id)]
    for event in name_events(session, book_id):
        names += event.names
    unique, seen = [], set()
    for name in names:
        if fold_name(name) not in seen:
            seen.add(fold_name(name))
            unique.append(name)
    return unique


def word_uses(items: list[ContentItem]) -> Counter[str]:
    """In how many saved puzzles each grid form appears (a word counts once per puzzle)."""
    return Counter(grid for item in items for grid in {to_entry(word).grid for word in item.value})


def words_at_limit(items: list[ContentItem], rules: ContentRules) -> list[str]:
    """Saved words a new list may not use, as first written, for the prompt (sorted, readable)."""
    uses = word_uses(items)
    shown: dict[str, str] = {}
    for item in items:
        for word in item.value:
            entry = to_entry(word)
            if uses[entry.grid] >= rules.max_word_repeats:
                shown.setdefault(entry.grid, entry.display)
    return sorted(shown.values())


def book_spec(
    session: Session,
    book: Book,
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen],
    config: Config | None = None,
) -> BookSpec:
    """Turn the saved lists into what the build needs.

    `config` is needed only for a large print book: its hint and reveal pages hold fewer cases,
    so the printed page total depends on its type scale (ADR 0035).

    Lists are validated again here: the owner's trademark and profanity files may have changed
    since a list was saved, and a stale pass must not reach print.
    """
    items = saved_items(session, book.id)
    if not items:
        raise ValueError(f"Book {book.slug!r} has no saved word lists; add some first")
    lists = [[to_entry(word) for word in item.value] for item in items]
    problems = validate_book_lists(lists, spec, book.grid_size, rules.max_word_repeats, screens)
    if problems:
        raise ValueError("Saved lists no longer pass:\n" + "\n".join(problems))
    params = {"size": book.grid_size, "difficulty": "medium"}
    if book.story_pack:  # ADR 0019: case file puzzles, and the pages between them
        puzzles, story = story_content(book, items, saved_cases(session, book.id))
        if book.large_print:
            if config is None:
                raise ValueError("A large print book needs the config to plan its story pages")
            scale = book_config(config, book).layout.type_scale
            story = story.model_copy(
                update={
                    "hints_per_page": scale.hints_per_page,
                    "reveals_per_page": scale.reveals_per_page,
                }
            )
        return BookSpec(
            title=book.title,
            author=book.author,
            seed=book.seed,
            # The printed total, so the cover spine and the listing follow the built book.
            page_count=printed_page_count(book.page_count, story),
            type_id="casefile",
            params=params,
            puzzles=puzzles,
            story=story,
            scene_theme=theme_family(book.story_pack),
        )
    return BookSpec(
        title=book.title,
        author=book.author,
        seed=book.seed,
        page_count=book.page_count,
        params=params,
        puzzles=[PuzzleContent(subtheme=item.subtheme, words=item.value) for item in items],
    )


ALREADY_SAVED = "already saved for this book; edit it instead"


def split_by_conflicts(
    saved: list[ContentItem],
    candidates: list[tuple[str, list[WordEntry]]],
    rules: ContentRules,
) -> tuple[list[tuple[str, list[WordEntry]]], dict[str, str]]:
    """Return (candidates that fit the book, reason per rejected sub-theme).

    The repeat cap is book-wide (FR-31), so a list that passed on its own can still be rejected
    when earlier pastes already used its words.
    """
    uses = word_uses(saved)
    taken = {item.subtheme_key for item in saved}
    accepted, rejected = [], {}
    for subtheme, entries in candidates:
        key = fold_name(subtheme)
        over = sorted({e.grid for e in entries if uses[e.grid] >= rules.max_word_repeats})
        if key in taken:
            rejected[subtheme] = ALREADY_SAVED
        elif over:
            rejected[subtheme] = f"{over} would pass the limit of {rules.max_word_repeats} puzzles"
        else:
            accepted.append((subtheme, entries))
            taken.add(key)
            uses.update({e.grid for e in entries})
    return accepted, rejected
