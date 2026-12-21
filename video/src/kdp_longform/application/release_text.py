"""The documents of a release folder: `packaging.md`, `upload.md` and the review `README.md`.

The wording is fixed text. It states no book fact. The title, the pinned comment and the
thumbnail words come from the packaging file that the owner approved.
"""

from dataclasses import dataclass

from kdp_longform.application.packaging import Packaging, opener_of
from kdp_longform.application.release_qa import parse_chapters

AFTER_UPLOAD_RULES = (
    "Do not open or skip around the public video in the first 24 hours.",
    "Do not send the link to friends or family for the first 3 days. The first viewers should be "
    "real puzzle fans.",
    "Never buy views and never accept offers to boost views.",
    "Do not change the title or the thumbnail for 48 hours. A Test & Compare of thumbnails is "
    "fine. After 48 hours change only one thing, and write the date in `packaging-log.csv`.",
    "Never delete a weak video or make it private. Take it out of the playlist and keep it public.",
    "Never upload the same file twice. Make a new case, a new script and a new angle instead.",
    "Do not cut a weak long video into Shorts to rescue it.",
    "Do not change the format or the niche until 10 to 20 videos have had a real run.",
)


@dataclass(frozen=True)
class ReleaseFacts:
    slug: str
    episode: str
    book_title: str
    runtime_s: float
    audience: str  # "general" or "made_for_kids"
    narrated: bool
    description: str  # the text of description.md
    tags: str  # the text of tags.txt
    chapters: str  # the text of chapters.txt
    amazon_link: str
    pinned_comment: str  # "" for no pinned comment
    video_name: str
    caption_name: str
    thumbnail_names: tuple[str, ...]  # default, background test, badge test
    cloned_voice: bool = False  # the narrator is a cloned voice (the custom engine)
    realistic_art: bool = False  # the owner flagged the art as realistic
    synthetic_voice: bool = False  # the narrator is a realistic designed voice (engine qwen)
    zip_name: str = ""  # the upload bundle; "" when no bundle was written


def packaging_text(packaging: Packaging, facts: ReleaseFacts) -> str:
    thumb = packaging.thumbnail
    lines = [f"# Packaging: {facts.slug} / {facts.episode}", "", "## Titles", ""]
    lines += ["| Option | Title | Characters | Hook type | Opener |", "|---|---|---|---|---|"]
    for item in packaging.titles:
        lines.append(
            f"| {item.option} | {item.text} | {len(item.text)} | {item.hook_type} | "
            f"{opener_of(item)} |"
        )
    lines += [
        "",
        f"Default title: option {packaging.default_option}.",
        "Option A follows the formula `Can You Solve ...? | tail`. Options B and C use an approved "
        "challenge variant or another hook type.",
        "",
        "## Thumbnails",
        "",
        f"All three show a crop of the grid of puzzle {thumb.puzzle} with the word {thumb.word} "
        f"circled under a magnifying glass, Detective Auburn Curls and one cue at the edge "
        f"({thumb.setting}). Layout: {thumb.layout}. Expression: {thumb.expression}. "
        f"Banner: {thumb.banner or 'none'}.",
        "",
        "| File | What differs |",
        "|---|---|",
        f"| {facts.thumbnail_names[0]} | Default. Hue {thumb.bg_hue}, "
        f"text: {thumb.overlay_text or 'none'}. |",
        f"| {facts.thumbnail_names[1]} | Test variant 1. Only the hue changes: "
        f"{thumb.alt_bg_hue}. |",
        f"| {facts.thumbnail_names[2]} | Test variant 2. No text, only the ? badge. |",
        "",
        "The face is an edit of the detective's one standing pose: the brows, eyes and mouth "
        "move. Another pose needs new art.",
        "Phone check: open the `-and-phone` file. The small picture is 168 x 94 pixels. The "
        "circled word, the face and the text or ? must still read.",
        "",
        "## What to upload",
        "",
        f"Use title {packaging.default_option} with {facts.thumbnail_names[0]}. "
        "Test thumbnails only. Keep this title for the whole test.",
        "Each test variant changes one thing, so run one variant against the default at a time.",
        "Titles B and C are spares and are not part of a test.",
    ]
    return "\n".join(lines) + "\n"


AI_USE_ITEMS = (
    "A real person made to say or do something they did not.",
    "Altered footage of a real event or place.",
    "A realistic scene that did not occur.",
    "AI-generated music as the main focus of the video.",
)
AI_USE_SOURCE = (
    'YouTube Help, "Disclosing use of GenAI content" '
    "(https://support.google.com/youtube/answer/14328491), read 2026-12-15."
)


def ai_use_answer(facts: ReleaseFacts) -> str:
    """A draft only. The owner gives the final answer in YouTube. It turns to "Yes: check" when
    the episode uses a cloned voice, a realistic synthetic voice or art that the owner flagged as
    realistic."""
    flagged = facts.cloned_voice or facts.synthetic_voice or facts.realistic_art
    return "Yes: check" if flagged else "No (draft)"


def _ai_use_lines(facts: ReleaseFacts) -> list[str]:
    why = [
        reason
        for reason, applies in (
            ("a cloned voice", facts.cloned_voice),
            ("a realistic synthetic voice", facts.synthetic_voice),
            ("art flagged realistic", facts.realistic_art),
        )
        if applies
    ]
    made = ("an AI-generated voice and " if facts.narrated else "") + "flat AI-made art"
    lines = [f"- AI use: **{ai_use_answer(facts)}**. This video has {made}."]
    if why:
        lines.append(f"  This episode uses {' and '.join(why)}. Check the four items below.")
    lines.append(
        "  This is a draft. You give the final answer in YouTube. It asks about these four items:"
    )
    lines += [f"  - [ ] {item}" for item in AI_USE_ITEMS]
    lines.append(f"  Source: {AI_USE_SOURCE}")
    return lines


def _block(text: str) -> list[str]:
    return ["```text", text.rstrip(), "```", ""]


def _book_card_time(chapters_text: str) -> str:
    for chapter in parse_chapters(chapters_text):
        if chapter.title == "The book":
            minutes, secs = divmod(int(chapter.start_s), 60)
            return f"{minutes}:{secs:02d}"
    return ""


def _zip_lines(facts: ReleaseFacts) -> list[str]:
    if not facts.zip_name:
        return []
    return [
        f"- Bundle: `{facts.zip_name}` holds the video, the .srt, the three thumbnails and the "
        "text files above. Unzip it and everything for the upload is in one folder.",
    ]


def upload_text(packaging: Packaging, facts: ReleaseFacts) -> str:
    title = packaging.title(packaging.default_option).text
    kids = facts.audience == "made_for_kids"
    book_at = _book_card_time(facts.chapters)
    lines = [
        f"# Upload: {facts.slug} / {facts.episode}",
        "",
        "The tool never uploads. You upload by hand in YouTube Studio.",
        "",
        "## Before you start",
        "",
        "1. Open `qa-report.md`. It must have no FAIL.",
        "2. Watch the whole video on your computer with headphones.",
        "3. Read the description, the title and the pinned comment below. Change what you want.",
        "",
        "## Paste these",
        "",
        "Title:",
        "",
        *_block(title),
        "Description:",
        "",
        *_block(facts.description),
        "Tags:",
        "",
        *_block(facts.tags),
    ]
    if facts.pinned_comment:
        lines += ["Pinned comment (pin it right after the video goes public):", ""]
        lines += _block(facts.pinned_comment)
    lines += [
        "## Files",
        "",
        f"- Video: `{facts.video_name}`",
        f"- Captions: `{facts.caption_name}` (a timed .srt of the narration; upload it as the "
        "English subtitle file)",
        f"- Thumbnail: `{facts.thumbnail_names[0]}`. Test variants: "
        f"`{facts.thumbnail_names[1]}` and `{facts.thumbnail_names[2]}`.",
        *_zip_lines(facts),
        "",
        "## Settings",
        "",
        f"- Made for kids: **{'Yes' if kids else 'No'}** (the episode says `{facts.audience}`).",
        *_ai_use_lines(facts),
        "- Category: Entertainment.",
        "- Playlist: add it to a playlist of this channel.",
        "- Comments: sort by Newest.",
        "- Visibility: Private until the checks finish.",
        "- Thumbnail test: thumbnails only, with the default title, one change at a time.",
        "",
        "## Steps",
        "",
        "1. Upload from a stable connection. Use a wired connection or strong home Wi-Fi.",
        "2. Upload as Private.",
        "3. While it processes, paste the title, description and tags. Add the captions file. "
        "Set the thumbnail and the playlist. Check the chapters.",
        "4. Wait until YouTube's checks have finished and the HD version is ready.",
        "5. Switch it to Public. Pin the comment right after.",
        "6. Start the thumbnail test with the default title.",
        "",
        "## End screen plan (last 20 seconds)",
        "",
        "- Use the subscribe element. Add a video element when the channel has an earlier video.",
        "- A link card to the book waits until the channel is in the YouTube Partner Program.",
    ]
    if book_at:
        lines.append(f"- The book is shown at {book_at}. Its link goes in the description.")
    if facts.amazon_link:
        lines.append(f"- Book link: {facts.amazon_link}")
    else:
        lines.append(
            "- **No book link is set.** Set it under `[amazon_links]` in `config/upload.toml` "
            "and run `release` again."
        )
    lines += ["", "## After you upload", ""]
    lines += [f"- {rule}" for rule in AFTER_UPLOAD_RULES]
    return "\n".join(lines) + "\n"


def review_readme(
    facts: ReleaseFacts,
    files: list[tuple[str, str]],
    keyframes: int,
    *,
    not_ready: bool = False,
    whats_new: list[str] | None = None,
) -> str:
    """The first file of the review folder: what to look at, in order."""
    lines = [
        f"# Review pack: {facts.book_title}, {facts.episode}",
        "",
        *(
            ["**NOT READY: the QA report has FAIL lines. Do not upload this video yet.**", ""]
            if not_ready
            else []
        ),
        "This folder holds what to check before the upload. It has no video file. "
        f"The video is `{facts.video_name}` in `release/`, or `video.mp4` in the episode folder "
        f"when QA failed. The video runs {facts.runtime_s / 60:.1f} minutes.",
        "",
        "Look at the files in this order:",
        "",
    ]
    lines += [f"{number}. `{name}`: {why}" for number, (name, why) in enumerate(files, start=1)]
    if keyframes:
        lines.append(
            f"{len(files) + 1}. `keyframes/`: {keyframes} frames. Most are near the start of a "
            "chapter. `case-board-all-clues` and `solution-answer` show those screens complete."
        )
    if whats_new:
        lines += ["", "What's new in this case:", "", *(f"- {item}" for item in whats_new)]
    lines += [
        "",
        "Questions to ask of this pack:",
        "",
        "- Does the title promise what the video delivers? It must not name the culprit.",
        "- Does the thumbnail read at phone size? Does it show the answer? (It must not.)",
        "- Does the description match the video and invent nothing about the book?",
        "- Do the frames show text that is too small, cut off or in a corner?",
    ]
    return "\n".join(lines) + "\n"
