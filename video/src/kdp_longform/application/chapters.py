"""Chapter list and `chapters.txt`, checked against YouTube's chapter rules.

Rules, from YouTube Help "Video Chapters" (read 2026-12-02): the first timestamp is 00:00, at
least three timestamps in ascending order, each chapter at least 10 seconds. The page does not
state a timestamp format. We write MM:SS, and H:MM:SS from one hour on.
"""

from kdp_longform.domain.episode_plan import Chapter
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.settings import ChapterSettings


def format_timestamp(seconds: float) -> str:
    whole = int(seconds)
    hours, rest = divmod(whole, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def check_chapters(chapters: tuple[Chapter, ...], total_s: float, rules: ChapterSettings) -> None:
    if len(chapters) < rules.min_count:
        raise PackError("chapters", f"YouTube needs at least {rules.min_count} chapters")
    if chapters[0].start_s != 0:
        raise PackError("chapters", "the first chapter must start at 00:00")
    ends = [chapter.start_s for chapter in chapters[1:]] + [total_s]
    for chapter, end in zip(chapters, ends, strict=True):
        if end <= chapter.start_s:
            raise PackError("chapters", "chapters must be in ascending order")
        # YouTube reads whole seconds, so measure the length the way the viewer sees it.
        if int(end) - int(chapter.start_s) < rules.min_length_s:
            raise PackError("chapters", f"chapter {chapter.title!r} is shorter than the minimum")


def chapters_text(chapters: tuple[Chapter, ...]) -> str:
    return "\n".join(f"{format_timestamp(item.start_s)} {item.title}" for item in chapters) + "\n"
