"""The KDP categories guidance written into listing.md.

KDP's "KDP Categories" help page (accessed 2026-11-22) sets the count and the rule that a
category must describe the book. The app may not look categories up on Amazon (ADR 0008), so the
shelves below were read by the owner in KDP's own picker (2026-11-22) and are not checked by the
build. KDP may still change a category later.
"""

from puzzlebook.config import ListingRules

# Picker path: Humor & Entertainment > Puzzles & Games, then these placements.
PUZZLE_SHELVES = (
    "Books > Humor & Entertainment > Puzzles & Games > Word Search",
    "Books > Humor & Entertainment > Puzzles & Games > Logic & Brain Teasers",
    "Books > Humor & Entertainment > Puzzles & Games > Word Games",
)


def render_categories(rules: ListingRules, story: bool) -> str:
    lines = [
        "## KDP categories",
        "",
        f"On KDP's paperback Details page, under Categories. KDP asks for {rules.category_count}.",
        "",
        "- Pick these puzzle shelves (seen in KDP's picker by the owner, not checked by the "
        "build):",
        *(f"  - {shelf}" for shelf in PUZZLE_SHELVES),
        "- Do not pick genre fiction (Literature & Fiction, Mystery, Thriller & Suspense, "
        'Romance and so on). KDP: "We do not tolerate categorization that misleads '
        'readers", and it may remove or change a category that does not match the book.',
    ]
    if story:
        lines.append(
            "- This book has mysteries, but they are puzzles, not a novel. The mystery theme "
            "belongs in the title, keywords and description, not in a fiction category."
        )
    lines += [
        "- Choose for your primary marketplace (Amazon.com); categories differ by marketplace "
        "and by format.",
        "- Skip Children's and Teen categories for an adult book: they need a reading age.",
        "- Already published? Bookshelf > ... > Edit details > Categories > Edit categories. "
        "Remove one first if three are set, then save and submit; KDP reviews the change and "
        "it can take up to 72 hours to show.",
    ]
    return "\n".join(lines) + "\n"
