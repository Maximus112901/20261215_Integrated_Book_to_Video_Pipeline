"""The default YouTube description and tags that sit beside `video.mp4`.

The owner edits and pastes them. The tool never uploads. Book facts come only from the pack
(the title) and the approved episode spec (the hook). Everything else is fixed wording from
`config/upload.toml`.
"""

from dataclasses import dataclass

TAG_LIMIT = 500  # YouTube's cap on all tags together, in characters
DESCRIPTION_LIMIT = 5000
PLAY_ALONG = "PLAY ALONG"


@dataclass(frozen=True)
class UploadSettings:
    intro: str  # one line after the hook
    comment_prompt: str  # left out of a made_for_kids description
    amazon_links: dict[str, str]  # book slug -> the book's Amazon page, "" until filled in
    pinned_comment: str  # "{link}" becomes the book's link
    ai_voice_line: str  # added when the video has narration
    tags: tuple[str, ...]
    adult_tags: tuple[str, ...]  # left out of a made_for_kids tag list
    # A cold open video asks about the figure (ADR 0023). "" keeps the plain prompts.
    cold_open_comment_prompt: str = ""
    cold_open_pinned_comment: str = ""
    # The owner flags art that looks realistic. The upload sheet then says "Yes: check".
    realistic_art: bool = False

    def link_for(self, book_slug: str, pack_link: str = "") -> str:
        """The owner's link wins. A format 3 pack supplies one when there is none (ADR 0017)."""
        return self.amazon_links.get(book_slug, "") or pack_link


@dataclass(frozen=True)
class Listing:
    """What the description says about one video."""

    hook: str  # from the approved spec
    book_title: str  # from video_pack.json
    audience: str  # "general" or "made_for_kids"
    narrated: bool
    amazon_link: str = ""
    teaser: str = ""  # how many cases are only in the book (ADR 0016), from the approved spec
    cold_open: bool = False  # the spec has a `pov_cold_open` block (ADR 0023)


def description_text(listing: Listing, settings: UploadSettings, chapters: str, music: str) -> str:
    """The first two lines show above YouTube's "more" fold, so the hook and intro come first."""
    parts = [listing.hook, settings.intro]
    prompt = settings.comment_prompt
    if listing.cold_open and settings.cold_open_comment_prompt:
        prompt = settings.cold_open_comment_prompt
    if listing.audience != "made_for_kids" and prompt:
        parts.append(prompt)
    parts.append("CHAPTERS\n" + chapters.strip())
    book = [f"From: {listing.book_title} on Amazon"]
    if listing.amazon_link:
        book.append(listing.amazon_link)
    parts.append(PLAY_ALONG + "\n" + "\n".join(book))
    parts.append(listing.teaser)
    if music.strip():
        parts.append(music.strip())
    if listing.narrated and settings.ai_voice_line:
        parts.append(settings.ai_voice_line)
    text = "\n\n".join(part for part in parts if part) + "\n"
    if len(text) > DESCRIPTION_LIMIT:
        raise ValueError(
            f"description is {len(text)} characters, over YouTube's {DESCRIPTION_LIMIT}"
        )
    return text


def play_along_lines(description: str) -> list[str]:
    """The lines under PLAY ALONG, up to the next blank line."""
    lines = description.splitlines()
    if PLAY_ALONG not in lines:
        return []
    block = lines[lines.index(PLAY_ALONG) + 1 :]
    return block[: block.index("")] if "" in block else block


def with_book_link(description: str, link: str) -> str:
    """The description with `link` as the only web address under PLAY ALONG. A link added to the
    config after the render then needs no new render. A text with no PLAY ALONG stays as it is."""
    old = play_along_lines(description)
    if not link or not old:
        return description
    new = [line for line in old if not line.startswith("http")] + [link]
    head = PLAY_ALONG + "\n"
    return description.replace(head + "\n".join(old), head + "\n".join(new), 1)


def pinned_comment_text(
    settings: UploadSettings, link: str, audience: str, cold_open: bool = False
) -> str:
    """ "" for a made_for_kids video (it has no comment prompt) and for a book with no link.
    A cold open video asks about the figure (ADR 0023)."""
    if audience == "made_for_kids" or not link:
        return ""
    template = settings.pinned_comment
    if cold_open and settings.cold_open_pinned_comment:
        template = settings.cold_open_pinned_comment
    return template.replace("{link}", link)


def _tag_cost(tag: str) -> int:
    # YouTube counts the quotes it puts around a tag with a space.
    return len(tag) + (2 if " " in tag else 0)


def tags_text(listing: Listing, settings: UploadSettings) -> str:
    """Comma-separated tags. The book title goes first. Tags that do not fit are dropped from
    the end, so the order in the config is the priority."""
    wanted = [listing.book_title, *settings.tags]
    if listing.audience != "made_for_kids":
        wanted += settings.adult_tags
    chosen: list[str] = []
    used = 0
    for tag in dict.fromkeys(wanted):
        cost = _tag_cost(tag) + (1 if chosen else 0)  # the comma
        if used + cost > TAG_LIMIT:
            continue
        chosen.append(tag)
        used += cost
    return ", ".join(chosen) + "\n"
