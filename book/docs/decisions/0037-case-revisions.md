# ADR 0037: A saved case can be revised as a new item

Status: accepted and built (owner approved the smaller plan 2026-12-06). Date: 2026-12-06. Related: ADR 0019 (cases), ADR 0029 (scene revisions), ADR 0013 (one door).

## Context
`save-cases` refuses a part that is already saved. No command edits a case. Provenance is append-only. A name or a wording slip in a saved case therefore stays in the book. The ghost dog book needed its detective renamed in the finale and six mysteries.

Scene descriptions (ADR 0029) and listing copy already work another way. A correction is a new item. The newest item counts. The older item and its event stay in the log.

## Decision
- `save-cases` and `check-cases` take `--revise`. With it, a part that is already saved is accepted. Without it, the refusal stays as before. `--revise` on a part that is not saved is refused.
- A revision is a new `ContentItem` with its own `llm` event from the same door. Its key is `case:<label>:r2`, then `:r3`. The first save keeps the old key, so no migration is needed.
- `saved_cases()` returns the newest item of each part. Every reader (build, export, stage, video pack, prompts) uses it, so none changes.
- Every check still runs on a revision: strict JSON, the content spec, the solver, the spoiler and phrase checks.
- Disclosure does not change. A revision is model text, so the draft-one rule still gives "yes".
- No new command, no dependency, no external call, no change to the stored format.

## Alternatives rejected
- **Restore a backup and write all cases again.** It loses the saved text and the hints, and it may change the puzzles.
- **A command that replaces a name in saved text.** It would write content outside the reply door and skip the model-text record.
- **Update the saved item in place.** The log is append-only, and the saved item would no longer match its recorded reply.

## Trade-off accepted
- The older text stays in `provenance.json` events. A name that was wrong still shows in the log.
- A revision of the finale does not check that the saved mysteries still match its `outline` or its `phrase`. A rename-only revision keeps both. A changed finale needs the author to check them.
- A revision of a part does not rewrite the other parts. Mysteries that name the old text need their own revisions.

## Sources and gaps
- [124] W3C, "PROV-DM: The PROV Data Model," W3C Recommendation, 2013-04-30. Defines a revision as a derivation whose resulting entity is a revised version of an original.
- [125] W3C, "PROV-O: The PROV Ontology," W3C Recommendation, 2013-04-30. `prov:wasRevisionOf` links a derived entity that contains substantial content from the original.

Gaps: both pages were read through a fetch agent, which read the first 40,000 characters verbatim. PROV-DM section 5.2.2 and PROV-O section 4.2 were not read. Neither page says that the earlier entity must stay unchanged, so the append-only rule rests on our own design and on ADR 0029, not on these sources. They support only the idea of a revision as a new entity linked to the old one. The log does not store a link from a revision to its earlier item. Order by item id gives the chain.
