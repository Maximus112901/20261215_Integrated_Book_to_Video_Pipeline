"""Inline delivery markers of a spoken line (ADR 0025, amendment 1).

`*words*` is emphasis. `{pause 300}` is silence in milliseconds between two words. `{slow}` and
`{fast}` set the speed from there to the end of the line. A line comes from a spec or a text file,
so it is untrusted: any other brace or asterisk is refused, never read as text.
"""

import re

from kdp_longform.domain.narration import FAST, NORMAL, SLOW, Chunk, Line

MIN_PAUSE_MS, MAX_MARKED_PAUSE_MS = 50, 2000
# A token is a whole marker, or one character that only a marker may use.
_TOKEN = re.compile(r"\{pause (\d{1,5})\}|\{(slow|fast)\}|\*|[{}]")
_SPOKEN = re.compile(r"[^\W_]")


class MarkerError(ValueError):
    pass


def has_markers(text: str) -> bool:
    return any(character in text for character in "*{}")


def parse_markers(raw: str) -> tuple[str, tuple[Chunk, ...]]:
    """The words of a line without its markers, and the pieces to speak. A line with no marker
    comes back unchanged with no piece, so its line ID and cache key stay what they were."""
    if not has_markers(raw):
        return raw, ()
    pieces: list[list] = []  # [text, rate, emphasis, pause_before_ms]
    rate, emphasis, pause, at = NORMAL, False, 0, 0

    def take(text: str) -> None:
        nonlocal pause
        if text:
            pieces.append([text, rate, emphasis, pause])
            pause = 0

    for token in _TOKEN.finditer(raw):
        take(raw[at : token.start()])
        at = token.end()
        if token.group(0) == "*":
            emphasis = not emphasis
        elif token.group(1) is not None:
            milliseconds = int(token.group(1))
            if not MIN_PAUSE_MS <= milliseconds <= MAX_MARKED_PAUSE_MS:
                raise MarkerError(f"a pause is {MIN_PAUSE_MS} to {MAX_MARKED_PAUSE_MS} ms: {raw!r}")
            if pause or not _SPOKEN.search("".join(piece[0] for piece in pieces)):
                raise MarkerError(f"a pause needs words before and after it: {raw!r}")
            pause = milliseconds
        elif token.group(2) is not None:
            rate = SLOW if token.group(2) == "slow" else FAST
        else:
            raise MarkerError(f"unknown marker or a single brace: {raw!r}")
    take(raw[at:])
    if emphasis:
        raise MarkerError(f"an * has no partner: {raw!r}")
    if pause:
        raise MarkerError(f"a pause needs words before and after it: {raw!r}")
    plain = " ".join("".join(piece[0] for piece in pieces).split())
    if not _SPOKEN.search(plain):
        raise MarkerError(f"the line has markers but no words: {raw!r}")
    return plain, _joined(pieces)


def _joined(pieces: list[list]) -> tuple[Chunk, ...]:
    """A piece with no letter or digit ("." after `*word*`) is not spoken alone: it joins its
    neighbour. Neighbours that sound the same are one piece, so the voice is cut only where it
    must change."""
    merged: list[list] = []
    held = ""  # punctuation before the first spoken piece
    waiting = 0  # a pause that stands before punctuation or a space moves to the next words
    for text, rate, emphasis, pause in pieces:
        if not _SPOKEN.search(text):
            waiting += pause
            if merged:
                merged[-1][0] += text
            else:
                held += text
            continue
        text, held = held + text, ""
        pause, waiting = pause + waiting, 0
        if merged and not pause and merged[-1][1:3] == [rate, emphasis]:
            merged[-1][0] += text
        else:
            merged.append([text, rate, emphasis, pause])
    return tuple(
        Chunk(" ".join(text.split()), rate, emphasis, pause)
        for text, rate, emphasis, pause in merged
    )


def marked_line(raw: str, speed: float | None = None, pause_after_ms: int = 0) -> Line:
    plain, chunks = parse_markers(raw)
    return Line(plain, speed, pause_after_ms, chunks)


def plain_words(line: str) -> str:
    """The line without its delivery markers. A bad marker is the parser's to report."""
    try:
        return parse_markers(line)[0]
    except MarkerError:
        return line
