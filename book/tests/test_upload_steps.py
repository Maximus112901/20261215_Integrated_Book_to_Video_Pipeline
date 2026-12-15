from puzzlebook.listing import render_upload_steps, upload_steps
from tests.test_listing import _build

ORDER = [
    "Language", "Book title", "Subtitle", "Series", "Author", "Description",
    "Publishing rights", "Primary audience", "Marketplace", "Categories",
    "Low-content and large-print boxes",
]  # fmt: skip


def test_steps_follow_kdps_details_order_and_copy_the_listing():
    listing = _build()
    steps = upload_steps(listing, "Pen Name", large_print=False, story=False)
    names = [step.name for step in steps]
    assert names[: len(ORDER)] == ORDER
    assert names[len(ORDER) :][-2:] == ["Publication date", "Release date"]
    assert names[len(ORDER) : -2] == [f"Keyword {n}" for n in range(1, len(listing.keywords) + 1)]
    by_name = {step.name: step for step in steps}
    assert by_name["Book title"].value == listing.title
    assert by_name["Author"].value == "Pen Name"
    assert by_name["Publishing rights"].value is None  # the owner's answer, never filled in


def test_large_print_and_story_change_the_instruction():
    listing = _build()
    plain = {s.name: s.note for s in upload_steps(listing, "A", large_print=False, story=False)}
    large = {s.name: s.note for s in upload_steps(listing, "A", large_print=True, story=True)}
    assert "leave it unticked" in plain["Low-content and large-print boxes"]
    assert "tick it" in large["Low-content and large-print boxes"]
    assert "not a novel" in large["Categories"] and "not a novel" not in plain["Categories"]


def test_markdown_lists_steps_in_order_and_skips_the_description():
    text = render_upload_steps(upload_steps(_build(), "A", large_print=False, story=False))
    assert text.index("**Book title**") < text.index("**Author**") < text.index("**Keyword 1**")
    assert "<" not in text.split("**Description**")[1].split("**Publishing")[0]
