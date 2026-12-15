---
paths:
  - "config.toml"
  - "pyproject.toml"
  - "docs/decisions/**"
  - "docs/REQUIREMENTS.md"
  - "docs/REFERENCES.md"
---

# Research Guidelines

- This applies to a **Decision** as `CLAUDE.md` defines it (a new dependency, service or data store, a new external call, a change to the provenance or disclosure rule, or a changed domain rule). A Tweak or a Slice needs no recorded research; read vendor documentation as needed.
- Before making or proposing a Decision, search the web and read primary sources first.
- Primary sources are original papers (peer-reviewed or arXiv), official standards, and a vendor's own documentation for the tool in question. Blogs, tutorials, aggregators, and LLM summaries do not count; use them only to find a primary source.
- Aim for three sources per decision, at least one of them a paper or standard where one exists. If fewer exist, say so instead of padding the list.
- Open each source before citing it. Confirm the title, authors, year, venue, and that it supports the claim it is attached to. Never cite from memory or from a search snippet.
- State a venue only where the source's own page states one; otherwise cite it as a preprint or web document.
- Record what the sources do not support: gaps, loose analogues, or findings that argue against the design. Do not bend a source to fit a decision.
- Record the sources where the decision is recorded: add them as numbered IEEE entries to `docs/REFERENCES.md`, and cite them from the ADR in `docs/decisions/` (and its row in ARCHITECTURE §9).
- Check documentation that may have changed (vendor docs, young tools) at the time of the decision, and note the access date.
- Skip this for small, reversible changes such as renames, formatting, or bug fixes that make no design choice.

## KDP rules (any change to a rule value, even outside a Decision)

KDP's limits and policies have changed twice since 2023, so a stale value can put the account at risk.

- Before changing a value in `config.toml` or a row in REQUIREMENTS §6, open KDP's own help page for it and record the page and the access date in the §6 table.
- A news site, blog or video transcript (for example ALLi or the files in `docs/sources/`) may tell you a rule changed, but it is not enough to change a value. Mark such a source as secondary in the table, and flag a value that rests only on one (as the quota reset time does today).
- If KDP's page cannot be opened or does not say it, leave the value, say so, and ask the owner.
