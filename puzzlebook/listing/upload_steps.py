"""The fields of KDP's paperback Details page, in the order KDP shows them (B2).

One list feeds both listing.md and the web upload section, so the two cannot disagree. A step
with `value` holds text to copy. A step with only `note` is an instruction. The build decides
none of the owner's answers (rights, audience, marketplace, dates), so those steps say so.
The field order is the roadmap's list from the owner's reading of KDP's page; the app never opens
KDP's pages (ADR 0008).
"""

from dataclasses import dataclass

from puzzlebook.listing.categories import PUZZLE_SHELVES
from puzzlebook.listing.templates import Listing


@dataclass(frozen=True)
class UploadStep:
    name: str
    note: str
    value: str | None = None  # text to copy into the field, None for an instruction


def upload_steps(listing: Listing, author: str, large_print: bool, story: bool) -> list[UploadStep]:
    keywords = [
        UploadStep(f"Keyword {number}", "One box.", phrase)
        for number, phrase in enumerate(listing.keywords, start=1)
    ]
    mystery = (
        " The mysteries are puzzles, not a novel: keep the mystery theme out of the categories."
        if story
        else ""
    )
    return [
        UploadStep("Language", "Pick the language the book is written in."),
        UploadStep("Book title", "Must match the cover.", listing.title),
        UploadStep("Subtitle", "Must match the cover.", listing.subtitle),
        UploadStep("Series", "Leave empty. No series is set for this book."),
        UploadStep("Author", "Must match the name on the cover.", author),
        UploadStep(
            "Description",
            "Paste in HTML mode. The same HTML is in the Description section above.",
            listing.description,
        ),
        UploadStep(
            "Publishing rights",
            "Your answer. The build does not decide it. Answer only what is true for you.",
        ),
        UploadStep(
            "Primary audience",
            "Sexually explicit content: No. Leave the reading age blank for an adult book.",
        ),
        UploadStep("Marketplace", "Choose your primary marketplace, for example Amazon.com."),
        UploadStep(
            "Categories",
            "Choose puzzle categories, not genre fiction. Seen in KDP's picker by the owner, "
            "not checked by the build: " + "; ".join(PUZZLE_SHELVES) + "." + mystery,
        ),
        UploadStep(
            "Low-content and large-print boxes",
            f"Large print box: {'tick it' if large_print else 'leave it unticked'}. "
            "Low-content box: read KDP's definition and decide. The build does not decide it.",
        ),
        *keywords,
        UploadStep("Publication date", "Leave it empty unless the book was published before."),
        UploadStep("Release date", "Your choice: release when approved, or set a date."),
    ]


def render_upload_steps(steps: list[UploadStep]) -> str:
    lines = [
        "## KDP Details page, in order",
        "",
        "Fill the fields top to bottom. Text in a code block goes in as written.",
        "",
    ]
    for number, step in enumerate(steps, start=1):
        lines.append(f"{number}. **{step.name}**: {step.note}")
        if step.value is not None and step.name != "Description":  # shown in full above
            lines.append(f"   `{step.value}`")
    return "\n".join(lines) + "\n"
