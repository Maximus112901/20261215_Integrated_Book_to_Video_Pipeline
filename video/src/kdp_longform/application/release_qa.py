"""The hard checks of the release step and the text of `qa-report.md`.

Pure rules: they read numbers and text, never a file. A FAIL stops the `release` command. The
checks that need a person (a watch-through, the thumbnail on a phone) are a checklist at the end of
the report, because code cannot judge them.
"""

import dataclasses
import difflib
import re
from dataclasses import dataclass

from pack_contract.errors import PackError

from kdp_longform.application.chapters import check_chapters
from kdp_longform.application.release_settings import QaSettings
from kdp_longform.application.upload_text import play_along_lines
from kdp_longform.domain.episode_plan import Chapter
from kdp_longform.domain.settings import ChapterSettings

PASS, FAIL = "PASS", "FAIL"
WARN = "WARN"  # worth a look, and does not stop `release`


@dataclass(frozen=True)
class Silence:
    start_s: float
    length_s: float


@dataclass(frozen=True)
class Measured:
    duration_s: float
    integrated_lufs: float
    true_peak_dbfs: float
    silences: tuple[Silence, ...]


@dataclass(frozen=True)
class Check:
    name: str
    status: str  # PASS, WARN or FAIL
    detail: str


def _check(name: str, ok: bool, detail: str) -> Check:
    return Check(name, PASS if ok else FAIL, detail)


def has_fail(checks: list[Check]) -> bool:
    return any(check.status == FAIL for check in checks)


def with_runtime_band(rules: QaSettings, min_s: float, max_s: float) -> QaSettings:
    """The release checks of a structure whose length band differs from `release.toml`."""
    return dataclasses.replace(rules, min_runtime_s=min_s, max_runtime_s=max_s)


def runtime_check(duration_s: float, rules: QaSettings) -> Check:
    ok = rules.min_runtime_s <= duration_s <= rules.max_runtime_s
    band = f"{rules.min_runtime_s / 60:.0f} to {rules.max_runtime_s / 60:.0f} min"
    detail = f"{duration_s / 60:.1f} min, allowed {band}"
    if ok and duration_s > rules.warn_runtime_s:
        return Check("Runtime", WARN, f"{detail}, over {rules.warn_runtime_s / 60:.0f} min")
    return _check("Runtime", ok, detail)


def loudness_check(integrated_lufs: float, rules: QaSettings) -> Check:
    off = abs(integrated_lufs - rules.target_lufs)
    detail = (
        f"{integrated_lufs:.1f} LUFS, target {rules.target_lufs:.1f} +/- {rules.lufs_tolerance:.1f}"
    )
    return _check("Loudness", off <= rules.lufs_tolerance, detail)


def true_peak_check(true_peak_dbfs: float, rules: QaSettings) -> Check:
    detail = f"{true_peak_dbfs:.1f} dBTP, at most {rules.max_true_peak_dbfs:.1f}"
    return _check("True peak", true_peak_dbfs <= rules.max_true_peak_dbfs, detail)


def countdown_windows(rounds: list[dict]) -> list[tuple[float, float]]:
    """Each countdown as (start, end) in seconds. Silence inside one is a planned timer pause."""
    windows = []
    for entry in rounds:
        for item in _timed_items(entry):
            start, timing = item
            begin = start + timing["prompt"]
            windows.append((begin, begin + timing["countdown"]))
    return windows


def _timed_items(entry: dict) -> list[tuple[float, dict]]:
    if entry.get("type") == "puzzle":
        return [(spot["start_s"], spot["timing_s"]) for spot in entry["spotlights"]]
    if entry.get("type") in ("coordinate", "game"):
        return [(entry["start_s"], entry["timing_s"])]
    return []


def silence_check(silences: tuple[Silence, ...], rounds: list[dict], rules: QaSettings) -> Check:
    """A silence over the limit fails unless it lies inside a countdown."""
    windows = countdown_windows(rounds)
    slack = rules.timing_tolerance_s
    bad = [
        silence
        for silence in silences
        if silence.length_s > rules.max_silence_s
        and not any(
            begin - slack <= silence.start_s and silence.start_s + silence.length_s <= end + slack
            for begin, end in windows
        )
    ]
    if bad:
        first = bad[0]
        detail = (
            f"{len(bad)} silence(s) over {rules.max_silence_s:g} s outside a countdown, "
            f"the first at {first.start_s:.1f} s for {first.length_s:.1f} s"
        )
        return Check("Silence", FAIL, detail)
    return Check("Silence", PASS, f"no silence over {rules.max_silence_s:g} s outside a countdown")


def reveal_check(rounds: list[dict], rules: QaSettings) -> Check:
    """Each reveal comes after its countdown: the next word starts only when the prompt, the
    countdown and the reveal of the word before it are over."""
    problems = []
    count = 0
    for entry in rounds:
        items = _timed_items(entry)
        for start, timing in items:
            count += 1
            if min(timing["prompt"], timing["countdown"], timing["reveal"]) <= 0:
                problems.append(f"a timing at {start:.1f} s is zero or negative")
        for (start, timing), (next_start, _) in zip(items, items[1:], strict=False):
            span = timing["prompt"] + timing["countdown"] + timing["reveal"]
            if next_start + rules.timing_tolerance_s < start + span:
                problems.append(f"the word at {next_start:.1f} s starts before the reveal ends")
    if not count:
        return Check("Reveal after countdown", FAIL, "the round list has no timed word")
    if problems:
        return Check("Reveal after countdown", FAIL, "; ".join(problems[:3]))
    return Check("Reveal after countdown", PASS, f"{count} timed words, each reveal follows")


def parse_chapters(text: str) -> tuple[Chapter, ...]:
    chapters = []
    for line in text.splitlines():
        match = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2}) (.+)", line.strip())
        if match is None:
            raise PackError("chapters", f"cannot read the chapter line {line!r}")
        hours, minutes, seconds, title = match.groups()
        start = int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)
        chapters.append(Chapter(float(start), title))
    return tuple(chapters)


def chapters_check(text: str, duration_s: float, rules: ChapterSettings) -> Check:
    try:
        chapters = parse_chapters(text)
        check_chapters(chapters, duration_s, rules)
    except PackError as error:
        return Check("Chapters", FAIL, str(error))
    return Check("Chapters", PASS, f"{len(chapters)} chapters, start 0:00, none under the minimum")


def _name_parts(names: list[str]) -> set[str]:
    return {part for name in names for part in _words(name)}


def _words(text: str) -> list[str]:
    """Words of four letters or more. A possessive counts as the word before it."""
    return [
        word.removesuffix("'s").strip("'")
        for word in re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", text)
        if len(word.removesuffix("'s")) >= 4
    ]


def caption_names_check(captions: str, suspects: list[str], rules: QaSettings) -> Check:
    """A word that is close to a suspect's name, but not the same, is probably a misspelling."""
    wanted = _name_parts(suspects)
    folded = {name.casefold() for name in wanted}
    seen = {word for word in _words(captions) if word[0].isupper()}  # a name starts with a capital
    bad = sorted(
        word
        for word in seen
        if word.casefold() not in folded
        and any(
            difflib.SequenceMatcher(None, word.casefold(), name).ratio()
            >= rules.suspect_name_similarity
            for name in folded
        )
    )
    if bad:
        return Check("Suspect names in captions", FAIL, "check the spelling of: " + ", ".join(bad))
    return Check("Suspect names in captions", PASS, f"{len(wanted)} name parts match the pack")


def board_check(rounds: list[dict]) -> Check:
    """The final board shows one clue for each puzzle the video solved, all before it ends."""
    name = "Case board clues"
    board = next((entry for entry in rounds if entry.get("type") == "case_board"), None)
    if board is None:
        return Check(name, FAIL, "the round list has no case board: run `generate` again")
    revealed = sum(1 for entry in rounds if entry.get("type") == "puzzle")
    detail = f"the board shows {board['clues']} clues, the video reveals {revealed}"
    ok = board["clues"] == revealed and board["built_s"] < board["duration_s"]
    return _check(name, ok, detail)


def book_link_check(description: str, link: str) -> Check:
    name = "Book link"
    if not link:
        detail = "set the book's link under [amazon_links] in config/upload.toml"
        return Check(name, FAIL, detail)
    if link not in play_along_lines(description):
        return Check(name, FAIL, "the description has no link under PLAY ALONG")
    return Check(name, PASS, link)


_CUE_TIMES = re.compile(r"(\d+):(\d\d):(\d\d),(\d{3}) --> (\d+):(\d\d):(\d\d),(\d{3})")


def captions_check(captions: str) -> Check:
    """No cue under a second, and no piece of one or two words cut from the line before it."""
    problems = []
    previous_end = -1.0
    for block in captions.strip().split("\n\n"):
        lines = block.splitlines()
        match = _CUE_TIMES.fullmatch(lines[1]) if len(lines) > 2 else None
        if match is None:
            return Check("Caption cues", FAIL, f"cannot read the cue {block[:40]!r}")
        values = [int(group) for group in match.groups()]
        start, end = (
            values[i] * 3600 + values[i + 1] * 60 + values[i + 2] + values[i + 3] / 1000
            for i in (0, 4)
        )
        words = len(" ".join(lines[2:]).split())
        if end - start < 0.999:
            problems.append(f"cue {lines[0]} lasts under 1 s")
        elif words < 3 and start - previous_end < 0.01:
            problems.append(f"cue {lines[0]} is a loose piece of {words} word(s)")
        previous_end = end
    if problems:
        return Check("Caption cues", FAIL, "; ".join(problems[:3]))
    return Check("Caption cues", PASS, "no cue under 1 s and no loose word")


WATCH_CHECKLIST = (
    "Watch the whole file on your computer with headphones before you upload.",
    "Listen for: voice level against the music, any word read wrongly, any clipped sound.",
    "Look at: each timer, each reveal, the captions, and the case board.",
    "Watch the last minute with care. This is where a late edit goes wrong.",
    "Check the thumbnail at phone size (the small file): the circled word and face must read.",
    "Do all checks on this file, never on the live YouTube video.",
)


def report_text(
    slug: str,
    episode: str,
    measured: Measured,
    checks: list[Check],
    *,
    kids: bool,
    extra_checklist: tuple[str, ...] = (),
) -> str:
    if has_fail(checks):
        verdict = "FAIL: fix the lines marked FAIL, then run `release` again."
    else:
        verdict = "No FAIL. The checks below are the ones code can make."
    lines = [
        f"# QA report: {slug} / {episode}",
        "",
        verdict,
        "",
        "| Check | Result | Detail |",
        "|---|---|---|",
    ]
    lines += [f"| {check.name} | {check.status} | {check.detail} |" for check in checks]
    lines += [
        "",
        f"Measured: {measured.duration_s:.1f} s, {measured.integrated_lufs:.1f} LUFS, "
        f"true peak {measured.true_peak_dbfs:.1f} dBFS, {len(measured.silences)} quiet stretch(es) "
        "found by the silence scan.",
        "",
        "## Not checked by code",
        "",
        "These need your eyes and ears.",
        "",
    ]
    lines += [f"- [ ] {item}" for item in (*WATCH_CHECKLIST, *extra_checklist)]
    lines += [
        "- [ ] Text is readable from a couch on a TV (nothing checks text size here).",
        "- [ ] Nothing important sits in the bottom-right corner or the last 20 s end-screen zone.",
    ]
    if kids:
        lines.append("- [ ] This is a made_for_kids video: it has no comment prompt.")
    return "\n".join(lines) + "\n"
