"""Inline delivery markers of a spoken line (ADR 0025, amendments 1 and 2).

`{pause 300}` is the silence in milliseconds at a punctuation mark. `{slow}` and `{fast}` set the
speed from there to the end of the line, at its start or after punctuation. The voice speaks the
whole line at once, so a marker can only change a silence that the voice makes there anyway.
`*words*` is accepted and changes nothing: the voice takes no emphasis instruction. A line comes
from a spec or a text file, so it is untrusted: any other brace or asterisk is refused.
"""

import re

from kdp_longform.domain.narration import FAST, NORMAL, SLOW, Chunk, Line

MIN_PAUSE_MS, MAX_MARKED_PAUSE_MS = 50, 2000
# A token is a whole marker, or one character that only a marker may use.
_TOKEN = re.compile(r"\{pause (\d{1,5})\}|\{(slow|fast)\}|\*|[{}]")
_SPOKEN = re.compile(r"[^\W_]")
# The voice makes a silence after these, so only here can a marker act.
_PUNCTUATION = tuple(".,;:!?…—–")
_CLOSERS = " \"'”’)"


class MarkerError(ValueError):
    pass


def has_markers(text: str) -> bool:
    return any(character in text for character in "*{}")


def parse_markers(raw: str) -> tuple[str, tuple[Chunk, ...]]:
    """The words of a line without its markers, and its parts when a marker changes the sound.
    A line with no such marker has no part, so its cache key is that of the plain words."""
    if not has_markers(raw):
        return raw, ()
    pieces: list[list] = []  # [text, rate, pause_before_ms]
    rate, emphasis, pause, at = NORMAL, False, 0, 0

    def take(text: str) -> None:
        nonlocal pause
        if _SPOKEN.search(text):
            pieces.append([text, rate, pause])
            pause = 0
        elif pieces:
            pieces[-1][0] += text  # punctuation and spaces stay with the words before
        elif text.strip():
            pieces.append([text, rate, 0])

    def said() -> str:
        return "".join(piece[0] for piece in pieces).rstrip(_CLOSERS)

    for token in _TOKEN.finditer(raw):
        take(raw[at : token.start()])
        at = token.end()
        if token.group(0) == "*":
            emphasis = not emphasis
        elif token.group(1) is not None:
            milliseconds = int(token.group(1))
            if not MIN_PAUSE_MS <= milliseconds <= MAX_MARKED_PAUSE_MS:
                raise MarkerError(f"a pause is {MIN_PAUSE_MS} to {MAX_MARKED_PAUSE_MS} ms: {raw!r}")
            if pause or not _SPOKEN.search(said()):
                raise MarkerError(f"a pause needs words before and after it: {raw!r}")
            if not said().endswith(_PUNCTUATION):
                raise MarkerError(f"a pause goes after punctuation, not inside a phrase: {raw!r}")
            pause = milliseconds
        elif token.group(2) is not None:
            if _SPOKEN.search(said()) and not said().endswith(_PUNCTUATION):
                raise MarkerError(f"a speed marker goes at the start or after punctuation: {raw!r}")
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
    """Neighbours with the same speed and no pause between them are one part. One part at the
    normal speed changes nothing, so it is no part at all."""
    merged: list[list] = []
    for text, rate, pause in pieces:
        if merged and not pause and merged[-1][1] == rate:
            merged[-1][0] += text
        else:
            merged.append([text, rate, pause])
    if len(merged) == 1 and merged[0][1] == NORMAL:
        return ()
    return tuple(Chunk(" ".join(text.split()), rate, pause) for text, rate, pause in merged)


def marked_line(raw: str, speed: float | None = None, pause_after_ms: int = 0) -> Line:
    plain, chunks = parse_markers(raw)
    return Line(plain, speed, pause_after_ms, chunks)


def plain_words(line: str) -> str:
    """The line without its delivery markers. A bad marker is the parser's to report."""
    try:
        return parse_markers(line)[0]
    except MarkerError:
        return line
