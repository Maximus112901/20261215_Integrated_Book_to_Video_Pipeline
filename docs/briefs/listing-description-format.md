# Brief: a formatted listing description

Noted 2026-12-05 from the owner. **Built 2026-12-06 (B1).** `listing.md` holds the description as HTML (`listing/description.py`); the headline and hook come from a saved reply or, if none is saved, a plain template line.

## Goal

The description stands out on the Amazon product page and is easy to scan.

## Structure

1. A bold headline in capitals.
2. A short hook: two short paragraphs, with the key numbers in bold.
3. A bold section heading, then a bulleted list of the places.
4. A bold "Book details" heading, then a bulleted list of facts.

## Owner's example (ghost dog book)

This is the target look, not final copy. It is written in Markdown.

```markdown
**SIX MYSTERIES. SIX HAUNTED LOCATIONS. ONE FINAL PUZZLE.**

Explore **6 mysterious haunted places** through 60-word-search puzzles, each featuring a **15 × 15 grid**.

Uncover hidden clues, solve each mystery, and put your skills to the test with the **final puzzle**!

**EXPLORE SIX HAUNTED PLACES:**
- The Quillfeather Theatre
- Greyfinch Lighthouse
- The Larchmoor Mountain Inn
- Moonwell Glasshouse
- Tumblebright Funfair
- Hollowstar Observatory

**BOOK DETAILS**
- **60 word-search puzzles**
- **15 × 15 grids**
- **6 mysteries to solve, plus a final puzzle**
- **Hints and solutions** included at the back of the book
- **108 pages**
```

## Check before the build

- **Markup:** open [KDP's description help page](https://kdp.amazon.com/en_US/help/topic/G201189630) for the allowed HTML tags. Expect to emit HTML, not Markdown. Record the access date in REQUIREMENTS §6.
- **Emojis:** do not use them. The owner reports that the description does not support them (2026-12-05).
- **Length:** HTML tags count toward `description_max_chars` in `config.toml` (4,000).

## Rules that apply

- Counts, page numbers and place names come from the built book. No claim is typed into a template.
- A headline or hook that a chatbot writes enters through `content/llm.py` and counts for the text disclosure.
- Fix "60-word-search puzzles" in the example. It must read "60 word-search puzzles".
