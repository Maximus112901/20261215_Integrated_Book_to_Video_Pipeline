"""Borrowing from outlier videos and remixing our own winners (ADR 0020).

The swipe file holds rows that the owner adds by hand. Nothing here writes a row: an outlier that
nobody saw would be an invented fact.
"""

import csv
import io
import re
from collections.abc import Sequence
from dataclasses import dataclass

from kdp_longform.application.release_qa import PASS, WARN, Check
from kdp_longform.application.release_settings import OutlierSettings
from kdp_longform.domain.errors import PackError

SWIPE_COLUMNS = (
    "date_added",
    "video_title",
    "channel",
    "channel_subs",
    "views",
    "outlier_score",
    "niche",
    "what_to_borrow",
    "notes",
)


@dataclass(frozen=True)
class Outlier:
    row: int  # 1 is the first row under the header. Rows are only added at the end
    title: str
    score: float
    what_to_borrow: str


def parse_swipe(text: str) -> tuple[Outlier, ...]:
    """The swipe file. It is typed by hand from other people's pages, so it is untrusted."""
    reader = csv.reader(io.StringIO(text.lstrip("﻿")), strict=True)
    try:
        lines = [line for line in reader if line]
    except csv.Error as error:
        raise PackError("outlier-swipe", f"not a CSV file: {error}") from error
    if not lines or tuple(lines[0]) != SWIPE_COLUMNS:
        raise PackError("outlier-swipe", f"the header must be {','.join(SWIPE_COLUMNS)}")
    outliers = []
    for number, line in enumerate(lines[1:], start=1):
        where = f"outlier-swipe row {number}"
        if len(line) != len(SWIPE_COLUMNS):
            raise PackError(where, f"has {len(line)} cells, not {len(SWIPE_COLUMNS)}")
        record = dict(zip(SWIPE_COLUMNS, line, strict=True))
        for name in ("channel_subs", "views"):
            if not record[name].isdigit():
                raise PackError(where, f"{name} must be a whole number")
        if re.fullmatch(r"\d+(\.\d+)?", record["outlier_score"]) is None:
            raise PackError(where, "outlier_score must be a number")
        if not record["video_title"].strip():
            raise PackError(where, "video_title is empty")
        outliers.append(
            Outlier(
                number,
                record["video_title"],
                float(record["outlier_score"]),
                record["what_to_borrow"],
            )
        )
    return tuple(outliers)


def read_swipe(data: bytes) -> tuple[Outlier, ...]:
    """A spreadsheet program may save another encoding. That is a fault, not a guess."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise PackError("outlier-swipe", "is not UTF-8 text") from error
    return parse_swipe(text)


def borrow_check(rows: Sequence[int], swipe: Sequence[Outlier], rules: OutlierSettings) -> Check:
    """The rows a packaging file borrows from must be outliers of the swipe file."""
    name = "Borrowed from outliers"
    if not rows:
        return Check(name, WARN, "the packaging file names no swipe row")
    by_row = {item.row: item for item in swipe}
    if missing := [row for row in rows if row not in by_row]:
        raise PackError("borrowed_from", f"the swipe file has no row {missing}")
    weak = [row for row in rows if by_row[row].score < rules.min_score]
    if weak:
        return Check(name, WARN, f"rows {weak} score under {rules.min_score}")
    return Check(name, PASS, f"rows {', '.join(str(row) for row in rows)}")


def video_id(slug: str, episode: str) -> str:
    return f"{slug}/{episode}"


def _views(row: dict[str, str]) -> float | None:
    """views_7d as the owner typed it, or None while the cell is empty or not a number."""
    text = (row.get("views_7d") or "").strip().replace(",", "")
    return float(text) if re.fullmatch(r"\d+(\.\d+)?", text) else None


def winners(release_log: Sequence[dict[str, str]], rules: OutlierSettings) -> dict[str, bool]:
    """Video id -> winner, for each video with a views_7d number, in the log's order."""
    marked: dict[str, bool] = {}
    before: list[float] = []
    for row in release_log:
        views = _views(row)
        if views is None:
            continue
        recent = before[-rules.winner_window :]
        average = sum(recent) / len(recent) if recent else 0.0
        marked[video_id(row["slug"], row["episode"])] = bool(average) and (
            views >= rules.winner_ratio * average
        )
        before.append(views)
    return marked


def mark_winners(rows: Sequence[dict[str, str]], marked: dict[str, bool]) -> list[dict[str, str]]:
    """The packaging log with its `winner` column filled from `winners`."""
    result = []
    for row in rows:
        video = video_id(row["slug"], row["episode"])
        winner = ("yes" if marked[video] else "no") if video in marked else ""
        result.append({**row, "winner": winner})
    return result


def remix_check(
    remix: str,
    marked: dict[str, bool],
    earlier: Sequence[dict[str, str]],
    rules: OutlierSettings,
) -> Check:
    """`remix` is the video id the packaging file remixes, "" for none. `earlier` are the rows of
    the packaging log before this video."""
    name = "Remix of a winner"
    won = [video for video, winner in marked.items() if winner]
    if remix:
        if remix not in won:
            raise PackError("remix", f"{remix!r} is not a winner in the release log")
        return Check(name, PASS, f"remixes {remix}")
    # Whole entries of the cell, so "case-1" is not found inside "case-10".
    recent = {
        entry.strip()
        for row in earlier[-rules.remix_window :]
        for entry in (row.get("borrowed_from") or "").split(";")
    }
    waiting = [video for video in won if f"winner {video}" not in recent]
    if waiting:
        return Check(name, WARN, f"no option remixes the winner {waiting[-1]}")
    return Check(name, PASS, "no winner waits for a remix")
