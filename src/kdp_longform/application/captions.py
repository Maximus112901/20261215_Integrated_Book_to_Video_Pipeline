"""Captions in SRT form, from the spoken lines of the plan with their planned timings.

The timings are those of the render, not a guess from the text. YouTube accepts an uploaded SRT
as the video's own captions.

A long line is cut where a reader would pause: after a sentence, then after a phrase, and only
then between other words. No piece of a cut line has fewer than three words. A line that is short
as spoken ("Find hinges.") stays on its own, because the words around it are seconds away.
"""

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

from kdp_longform.domain.narration import Cue

MAX_LINE_CHARS = 42  # a caption line that fits a phone screen
MAX_LINES = 2
MIN_BLOCK_S = 1.0
MIN_PIECE_WORDS = 3

# Words that open a phrase, so a break before them reads well.
_PHRASE_OPENERS = frozenset(
    {"and", "but", "or", "so", "because", "if", "when", "while", "as", "that", "which", "who"}
    | {"where", "with", "without", "for", "from", "to", "in", "on", "at", "of", "near"}
    | {"before", "after", "under", "over"}
)
_ARTICLES = frozenset({"a", "an", "the", "my", "your", "his", "her", "its", "our", "their"})
# One more block costs less than a break inside a phrase, so a sentence end wins.
_BLOCK_COST = 30.0


@dataclass
class _Block:
    start_s: float
    end_s: float
    words: list[str]


def srt_timestamp(seconds: float) -> str:
    millis = round(max(0.0, seconds) * 1000)
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _break_cost(words: Sequence[str], at: int) -> float:
    """How bad it is to break before `words[at]`. 0 is the end of a sentence."""
    before, after = words[at - 1].rstrip("\"')"), words[at].lower().strip("\"'(")
    if re.search(r"[.!?…]$", before):
        return 0.0
    if re.search(r"[,;:]$", before):
        return 10.0
    if before.lower() in _ARTICLES:
        return 90.0
    # A capital after a word with no stop is most often the second part of a name.
    if before[:1].isupper() and words[at][:1].isupper():
        return 80.0
    return 30.0 if after in _PHRASE_OPENERS else 50.0


def _wrap(words: Sequence[str]) -> tuple[float, list[str]] | None:
    """The words on one or two lines, broken at the best place, and how bad that break is.
    None when they do not fit."""
    whole = " ".join(words)
    if len(whole) <= MAX_LINE_CHARS:
        return 0.0, [whole]
    best: tuple[float, float, list[str]] | None = None
    for at in range(1, len(words)):
        lines = [" ".join(words[:at]), " ".join(words[at:])]
        if max(map(len, lines)) > MAX_LINE_CHARS:
            continue
        broken = _break_cost(words, at) + (100.0 if min(at, len(words) - at) < 2 else 0.0)
        cost = broken + abs(len(lines[0]) - len(lines[1])) * 0.5
        if best is None or cost < best[0]:
            best = (cost, broken, lines)
    return (best[1], best[2]) if best else None


def _lines(words: Sequence[str]) -> list[str]:
    wrapped = _wrap(words)
    return wrapped[1] if wrapped else [" ".join(words)]


def _pieces(words: list[str]) -> list[list[str]]:
    """The words of one spoken line as caption blocks, with the lowest total break cost."""
    # best[end] = (cost, start of the last piece) for the first `end` words
    best: list[tuple[float, int]] = [(0.0, 0)] + [(math.inf, 0)] * len(words)
    for end in range(1, len(words) + 1):
        for start in range(end - 1, -1, -1):
            if best[start][0] == math.inf or end - start < MIN_PIECE_WORDS:
                continue
            wrapped = _wrap(words[start:end])
            if wrapped is None:
                continue
            spare = MAX_LINE_CHARS * MAX_LINES - len(" ".join(words[start:end]))
            cost = best[start][0] + _BLOCK_COST + (_break_cost(words, start) if start else 0.0)
            cost += wrapped[0] + (spare / 40) ** 2  # even pieces, when the breaks are equal
            if cost < best[end][0]:
                best[end] = (cost, start)
    # Under three words, or a word longer than a line: show the line as it is.
    if best[-1][0] == math.inf:
        return [words]
    pieces, end = [], len(words)
    while end:
        start = best[end][1]
        pieces.append(words[start:end])
        end = start
    return pieces[::-1]


def _shares(pieces: list[list[str]], length_s: float) -> list[float]:
    """The time of each piece by its length, and at least `MIN_BLOCK_S` where there is room."""
    sizes = [len(" ".join(piece)) for piece in pieces]
    floor = min(MIN_BLOCK_S, length_s / len(pieces))
    shares = [size / sum(sizes) * length_s for size in sizes]
    short = {i for i, share in enumerate(shares) if share < floor}
    if not short:
        return shares
    rest = sum(size for i, size in enumerate(sizes) if i not in short)
    left = length_s - floor * len(short)
    return [floor if i in short else sizes[i] / rest * left for i in range(len(pieces))]


def _blocks(cues: Sequence[Cue]) -> list[_Block]:
    ordered = sorted(cues, key=lambda cue: cue.start_s)
    blocks: list[_Block] = []
    for position, cue in enumerate(ordered):
        words = str(cue.text).split()
        limit = math.inf  # blocks must not overlap
        if position + 1 < len(ordered):
            limit = ordered[position + 1].start_s - 0.001
        # A very short line stays up for a second when the silence after it allows.
        end = min(max(cue.end_s, cue.start_s + MIN_BLOCK_S), limit)
        if end <= cue.start_s or not words:
            continue
        pieces = _pieces(words)
        at = cue.start_s
        for piece, share in zip(pieces, _shares(pieces, end - cue.start_s), strict=True):
            blocks.append(_Block(at, at + share, piece))
            at += share
    return blocks


def _merge_brief(blocks: list[_Block]) -> list[_Block]:
    """A block with no room to last a second joins the one before it, when both fit."""
    merged: list[_Block] = []
    for block in blocks:
        brief = block.end_s - block.start_s < MIN_BLOCK_S - 1e-9
        if brief and merged and _wrap(merged[-1].words + block.words):
            merged[-1].words += block.words
            merged[-1].end_s = block.end_s
        else:
            merged.append(block)
    return merged


def srt_text(cues: Sequence[Cue]) -> str:
    """One block for each line of speech. A long line is split over several blocks of at most
    two lines each, with the time shared by length."""
    blocks = [
        f"{number}\n{srt_timestamp(block.start_s)} --> {srt_timestamp(block.end_s)}\n"
        + "\n".join(_lines(block.words))
        for number, block in enumerate(_merge_brief(_blocks(cues)), start=1)
    ]
    return "\n\n".join(blocks) + "\n"
