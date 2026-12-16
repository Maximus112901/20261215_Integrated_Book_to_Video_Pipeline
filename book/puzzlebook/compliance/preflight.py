"""The pre-flight panel (book B5): checks on an export before the owner uploads it.

It reads the files in the export folder, not the database, so it judges what would be uploaded.
A warning never blocks anything. KDP's Print Previewer stays the real test, and only the owner
can record that they passed it.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from puzzlebook.compliance.pdf_facts import PageFacts, read_pdf
from puzzlebook.config import Config

PASS, WARN, FAIL = "pass", "warn", "FAIL"
# A tolerance for PDF rounding: 6.999 pt text is 7 pt text.
_SLACK = 0.01
_PDFS = ("interior.pdf", "cover.pdf")
_PREVIEW_FILE = "previewer-approvals"


@dataclass(frozen=True)
class Check:
    status: str
    name: str
    detail: str


def _plain(text: str) -> str:
    """Letters and digits only, so line breaks, capitals and letter spacing do not matter."""
    return "".join(mark for mark in text.casefold() if mark.isalnum())


def _pages(numbers: list[int]) -> str:
    shown = ", ".join(map(str, numbers[:8]))
    return f"page(s) {shown}" + (" and more" if len(numbers) > 8 else "")


def _blank_runs(pages: list[PageFacts]) -> list[tuple[int, int]]:
    """(first page, length) of each run of blank pages."""
    runs: list[tuple[int, int]] = []
    for number, page in enumerate(pages, start=1):
        if not page.blank:
            continue
        if runs and runs[-1][0] + runs[-1][1] == number:
            runs[-1] = (runs[-1][0], runs[-1][1] + 1)
        else:
            runs.append((number, 1))
    return runs


def _page_checks(interior: list[PageFacts], config: Config) -> list[Check]:
    rules = config.kdp.preflight
    count = len(interior)
    checks = [
        Check(PASS if count % 2 == 0 else WARN, "Even page count", f"{count} pages")
        if count % 2 == 0
        else Check(WARN, "Even page count", f"{count} pages; KDP rounds up to an even number")
    ]
    too_long = [
        f"{length} from page {first}"
        for first, length in _blank_runs(interior)
        if length
        > (rules.max_blank_run_end if first + length - 1 == count else rules.max_blank_run)
    ]
    checks.append(
        Check(FAIL, "Blank pages", "too many in a row: " + "; ".join(too_long))
        if too_long
        else Check(
            PASS,
            "Blank pages",
            f"no run over {rules.max_blank_run} ({rules.max_blank_run_end} at the end)",
        )
    )
    return checks


def _print_checks(name: str, pages: list[PageFacts], config: Config) -> list[Check]:
    checks = []
    loose = sorted({font for page in pages for font in page.fonts_not_embedded})
    checks.append(
        Check(FAIL, f"Fonts embedded ({name})", f"not embedded: {', '.join(loose)}")
        if loose
        else Check(PASS, f"Fonts embedded ({name})", "every font used is in the file")
    )
    least = config.kdp.fonts.min_pt
    small = [
        number
        for number, page in enumerate(pages, start=1)
        if page.min_text_pt is not None and page.min_text_pt < least - _SLACK
    ]
    checks.append(
        Check(FAIL, f"Text size ({name})", f"under {least:g} pt on {_pages(small)}")
        if small
        else Check(PASS, f"Text size ({name})", f"no text under {least:g} pt")
    )
    return checks


def _ink_checks(interior: list[PageFacts], config: Config) -> list[Check]:
    rules = config.kdp.preflight
    thin = [
        number
        for number, page in enumerate(interior, start=1)
        if page.min_line_pt is not None and page.min_line_pt < rules.min_line_pt - _SLACK
    ]
    faint = [
        number
        for number, page in enumerate(interior, start=1)
        if page.lightest_gray is not None and page.lightest_gray < rules.min_gray_fill - _SLACK
    ]
    return [
        Check(WARN, "Line width", f"under {rules.min_line_pt:g} pt on {_pages(thin)}")
        if thin
        else Check(PASS, "Line width", f"no line under {rules.min_line_pt:g} pt"),
        Check(WARN, "Grey fill", f"under {rules.min_gray_fill:.0%} on {_pages(faint)}")
        if faint
        else Check(PASS, "Grey fill", f"no grey fill under {rules.min_gray_fill:.0%}"),
    ]


def _spine_check(page_count: int, config: Config) -> Check:
    least = config.kdp.cover.spine_text_min_pages
    state = "may carry text" if page_count >= least else "must carry no text"
    return Check(
        PASS,
        "Spine text",
        f"{page_count} pages: the spine {state} (from {least}); the cover build enforces it",
    )


def _listing(folder: Path) -> tuple[str, str, str]:
    """(title, subtitle, all listing text) from listing.md, as `render_listing_md` writes it."""
    text = (folder / "listing.md").read_text(encoding="utf-8")

    def first(pattern: str) -> str:
        match = re.search(pattern, text)
        return match.group(1).strip() if match else ""

    title = first(r"(?m)^# (.+)$")
    subtitle = first(r"(?m)^\*\*Subtitle:\*\* (.+)$")
    keywords = first(r"(?ms)^## Keywords\s*\n(.*?)(?=^## |\Z)")
    # Only the text that goes to KDP, not the footer note under it.
    description = first(r"(?ms)^## Description\s*\n(.*?)(?=^_|^## |\Z)")
    return title, subtitle, "\n".join((title, subtitle, keywords, description))


def _same_name_checks(
    folder: Path, interior: list[PageFacts], cover: list[PageFacts], book: dict
) -> list[Check]:
    title, author = str(book.get("title", "")), str(book.get("author", ""))
    listed_title, subtitle, _ = _listing(folder)
    title_page = _plain(interior[0].text) if interior else ""
    cover_text = _plain("".join(page.text for page in cover))
    checks = []
    for label, value in (("Title", title), ("Author", author)):
        missing = [] if _plain(value) in title_page else ["title page"]
        # Word by word: a cover may stack the lines and draw each twice for a shadow.
        if not all(_plain(word) in cover_text for word in value.split()):
            missing.append("cover")
        if label == "Title" and _plain(listed_title) != _plain(value):
            missing.append("listing")
        checks.append(
            Check(
                WARN,
                f"{label} matches",
                f"{value!r} was not read on: {', '.join(missing)}. Look at it.",
            )
            if missing
            else Check(PASS, f"{label} matches", "the same on title page, cover and listing")
        )
    if subtitle:
        whole = _plain(subtitle) in cover_text
        checks.append(
            Check(PASS, "Subtitle not cut", "the cover holds the whole subtitle")
            if whole
            else Check(
                WARN,
                "Subtitle not cut",
                "the whole listing subtitle was not read on the cover. Look at it.",
            )
        )
    return checks


def _wording_check(folder: Path, config: Config) -> Check:
    text = _listing(folder)[2].casefold()
    words = [*config.content.bundle_words, *config.content.claim_words]
    found = [
        word for word in words if re.search(rf"(?<!\w){re.escape(word.casefold())}(?!\w)", text)
    ]
    if found:
        return Check(WARN, "Bundle and claim wording", f"the listing says: {', '.join(found)}")
    return Check(PASS, "Bundle and claim wording", "none of the listed words")


def _fingerprint(folder: Path) -> dict[str, str]:
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest() for name in _PDFS}


def previewer_record(root: Path, slug: str) -> Path:
    return root / _PREVIEW_FILE / f"{slug}.json"


def record_previewer_approval(root: Path, slug: str, folder: Path, today: date) -> Path:
    """The owner's word that KDP's Previewer passed these two files. A rebuilt file voids it."""
    missing = [name for name in _PDFS if not (folder / name).is_file()]
    if missing:
        raise ValueError(f"{folder} has no {' or '.join(missing)}; export first")
    path = previewer_record(root, slug)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {"approved_on": today.isoformat(), "sha256": _fingerprint(folder)}
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


def _previewer_check(root: Path, slug: str, folder: Path) -> Check:
    name = "Previewer approved (owner)"
    try:
        record = json.loads(previewer_record(root, slug).read_text(encoding="utf-8"))
        same = record["sha256"] == _fingerprint(folder)
        approved_on = str(record["approved_on"])
    except (OSError, ValueError, KeyError, TypeError):
        return Check(WARN, name, "not recorded")
    if not same:
        return Check(WARN, name, f"the files changed since the approval of {approved_on}")
    return Check(PASS, name, f"recorded {approved_on}")


def preflight(root: Path, slug: str, folder: Path, config: Config) -> list[Check]:
    """Every check on the export in `folder`. `config` is the book's own (its trim)."""
    missing = [
        name for name in (*_PDFS, "listing.md", "book.json") if not (folder / name).is_file()
    ]
    if missing:
        raise ValueError(f"{folder} has no {', '.join(missing)}; export first")
    try:
        interior, cover = (read_pdf(folder / name) for name in _PDFS)
        book = json.loads((folder / "book.json").read_text(encoding="utf-8"))["book"]
    except Exception as error:  # a damaged file must say so, not crash the page
        raise ValueError(f"the export in {folder} could not be read: {error}") from error
    return [
        *_page_checks(interior, config),
        *_print_checks("interior", interior, config),
        *_print_checks("cover", cover, config),
        *_ink_checks(interior, config),
        _spine_check(len(interior), config),
        *_same_name_checks(folder, interior, cover, book),
        _wording_check(folder, config),
        _previewer_check(root, slug, folder),
    ]
