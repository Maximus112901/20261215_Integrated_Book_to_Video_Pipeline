"""The KDP print settings the owner must match when uploading, written into listing.md.

Every number comes from config.toml and the built book, so the section cannot disagree with the
PDFs. Settings the build does not decide are listed separately, so they are not mistaken for
settings it checked.
"""

from puzzlebook.config import Config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.layout import POINTS_PER_INCH

CM_PER_INCH = 2.54


def render_print_setup(config: Config, page_count: int, author: str) -> str:
    layout, bleed = config.layout, config.kdp.bleed_in
    cover = cover_geometry(config, page_count)
    # The interior carries bleed on the three outer edges only (none at the gutter).
    page_width, page_height = layout.trim_width_in + bleed, layout.trim_height_in + 2 * bleed
    trim_cm = (layout.trim_width_in * CM_PER_INCH, layout.trim_height_in * CM_PER_INCH)
    floor = layout.type_floor  # set only for a large print book (ADR 0035)
    lines = [
        "## KDP print settings",
        "",
        "On KDP's paperback Content page. Values come from `config.toml` and the built book.",
        "",
        "| Setting | Value |",
        "|---|---|",
        f"| Trim size | {layout.trim_width_in:g} x {layout.trim_height_in:g} in "
        f"({trim_cm[0]:.2f} x {trim_cm[1]:.2f} cm) |",
        f"| Bleed | Yes: interior pages are {page_width:g} x {page_height:g} in "
        f"(trim plus {bleed:g} in bleed) |",
        "| Interior colour | Black and white (the interior uses greys only) |",
        f"| Large print | {'Yes' if floor else 'No'} |",
        f"| Paper | {layout.paper.capitalize()} |",
        f"| Page count | {page_count} |",
        f"| Full cover | {cover.width / POINTS_PER_INCH:.3f} x "
        f"{cover.height / POINTS_PER_INCH:.3f} in, spine "
        f"{cover.spine_width / POINTS_PER_INCH:.3f} in |",
        "",
        "### Yours to set (the build does not decide or check these)",
        "",
        "- Cover finish, matte or glossy.",
        "- ISBN, price, territories, categories, age range and content questions.",
        f'- Author name: the cover prints "{author}"; use the same name on KDP.',
        *_large_print_lines(floor),
        "- AI disclosure answers: see `disclosure.md`.",
        "- Press Launch Previewer and fix what it flags before you submit.",
    ]
    return "\n".join(lines) + "\n"


def _large_print_lines(floor) -> list[str]:
    if floor is None:
        return [
            '- Large print: the cover subtitle may say "Large-Print", but the build does not '
            "check the text size against any large-print definition. Confirm before you use it."
        ]
    # The floor is our own choice: KDP's pages define no large print (ADR 0035).
    return [
        f"- Large print: set the large print box on KDP's Details page. The build checked that "
        f"reading text is at least {floor.reading_pt:g} pt. That floor is our own choice, not a "
        "KDP rule, because KDP's pages define no large print size."
    ]
