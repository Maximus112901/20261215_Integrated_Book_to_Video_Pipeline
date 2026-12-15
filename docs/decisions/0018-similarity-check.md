# ADR 0018: Similarity check on theme and word overlap

Status: accepted (owner chose scope, effect and comparison set, then approved this record, on 2026-11-21). Date: 2026-11-21. Second part of E2E-3 in the roadmap; ADR 0017 was the first. Requirement: FR-62. CLAUDE.md: the similarity check is never bypassed.

## Context
KDP can remove a book "if we determine it creates a poor customer experience" ([39]), and RISKS lists near-duplicate books as an account risk. FR-62 asks the app to warn when a new book is too close to an existing one. ARCHITECTURE §7 sketched a method (same theme, Jaccard overlap of words, same cover template and palette) but never settled it, and `export` prints "Not checked: similarity (not built)".

Cover template and palette are not stored in the database (they are CLI flags written to `book.json`), so comparing covers would need a new column, schema v5 and a migration. The owner left that out of this step.

## Decision
- **What is compared.** A book A against every other book B that has a `PublishEvent` (ADR 0017), meaning a book the owner reports as submitted. Drafts are not compared. A is never compared with itself.
- **Same theme:** the folded theme strings are equal (`fold_name` in `content/store.py`).
- **Word overlap:** each book's word set is every word in its saved lists, folded. Two numbers per pair, following Broder [40]: resemblance (Jaccard) `|A∩B| / |A∪B|` and containment of A in B `|A∩B| / |A|`. A pair is flagged when either number is at or above `similarity.word_overlap`, default 0.5. Containment is added to the sketch in ARCHITECTURE §7 because Jaccard alone misses a short book whose words come mostly from a longer one. The tokens are whole words (Broder's option B, a set, with shingle size 1), not shingles of several words, because a word list has no order that means anything.
- **A book with no saved words** gets only the theme comparison.
- **Effect: a warning, never a refusal** (FR-62). `status`, `export` and `mark-published` print one line per match, or one line saying no submitted book is close, and the book page shows one sentence. The check always runs; there is no flag or setting to switch it off, and `mark-published` is not blocked by it.
- **Config:** a new `[similarity]` section with `word_overlap`, validated as above 0 and at most 1. It is not under `[kdp]` because it is our own heuristic and not a KDP rule.
- **Not in this step:** the cover comparison, any stored result, any schema change, any new dependency. No external call (ADR 0008).

## Alternatives rejected
- **Compare covers now.** Needs the cover choice stored (schema v5). Left for when cover choices are stored; FR-62 keeps that part open.
- **Block `mark-published` on a match.** Stricter than FR-62 and would stop the owner recording a submission that already happened.
- **Require an acknowledgement.** Would need a stored acknowledgement, which is another table or column.
- **Compare every book, drafts included.** The owner chose submitted books only.
- **Fuzzy, shingled or embedding similarity.** A word list has no sentence structure to shingle, and embeddings need a dependency or a model.

## Trade-off accepted
- Two near-identical drafts are not flagged against each other before one is submitted; the warning appears only against a book already submitted.
- The score ignores the puzzle grids, the cover and the title. It says how much of the vocabulary is shared, not whether a reader would find the books alike.
- 0.5 is a starting guess, kept in config. Broder used 50% resemblance to cluster web documents [40], which is a different material and gives no evidence about KDP. No source gives a KDP threshold.
- The check is only as complete as the records: a submission the owner never recorded is not compared.

## Sources and gaps
[39] KDP Content Guidelines, read 2026-11-21 through a fetch agent. It says the content guidelines "apply to book content, including title, cover art, and product description", that "we reserve the right to remove content from sale if we determine it creates a poor customer experience", and that it will not allow "undifferentiated versions of public domain titles". It does **not** contain the words duplicate, repetitive, near-identical or similar, has no rule on several titles from one publisher, and gives **no numeric or measurable threshold**. The "Guide to Kindle Content Quality" it cites for examples of disappointing content was **not read**.
[40] A. Z. Broder, "On the resemblance and containment of documents," read 2026-11-21 from a Princeton course copy (text extracted with pypdf). Defines resemblance and containment as set intersection ratios, and says that when close to 1 "it is likely that the documents are 'roughly the same'" and "roughly contained". Its experiment clustered over 30,000,000 web documents "based on a 50% resemblance". The copy shows no venue or year; the title page names the Digital Systems Research Center, Palo Alto. The IEEE Xplore page returned no content, so the venue and year were not confirmed from a page.
[41] U. Manber, "Finding Similar Files in a Large File System," USENIX, read 2026-11-21 through a fetch agent. Defines two files as similar when "they contain a significant number of common substrings that are not too small" and reports a percentage of how much of the query file is contained in the one found. It uses fingerprints, not Broder's formula, so it supports the idea of a contained share but not our formula. The page text does not state the year or venue; the 1994 USENIX Winter date comes only from the URL.

Gaps: no source ties any threshold to KDP's behaviour, so the default is a guess; both papers are about files and web pages, not puzzle word lists.
