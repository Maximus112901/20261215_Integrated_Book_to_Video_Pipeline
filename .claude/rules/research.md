---
paths:
  - "docs/decisions/**"
  - "docs/REFERENCES.md"
  - "docs/REQUIREMENTS.md"
  - "pyproject.toml"
  - "uv.lock"
  - ".claude/settings.json"
  - ".claude/hooks/**"
  - ".agents/**"
  - ".kiro/hooks/**"
  - ".kiro/skills/**"
  - ".kilo/**"
  - ".opencode/**"
  - ".githooks/**"
---

# Research Guidelines

- This applies to a **Decision** as [AGENTS.md](../../AGENTS.md#workflow-three-sizes-of-change) defines it. A Tweak or a Slice needs no recorded research; read vendor documentation as needed.
- Before making or proposing a Decision, search the web and read primary sources first.
- Primary sources are original papers (peer-reviewed or arXiv), official standards (OWASP, NIST, RFCs), and a vendor's own documentation for the tool in question. Blogs, tutorials, aggregators, and LLM summaries do not count; use them only to find a primary source.
- Aim for three sources per decision, at least one of them a paper or standard where one exists. If fewer exist, say so instead of padding the list.
- Open each source before citing it. Confirm the title, authors, year, venue, and that it supports the claim it is attached to. Never cite from memory or from a search snippet.
- State a venue only where the source's own page states one; otherwise cite it as a preprint or web document.
- Record what the sources do not support: gaps, loose analogues, or findings that argue against the design. Do not bend a source to fit a decision.
- Record the sources where the decision is recorded: add them as numbered IEEE entries to `docs/REFERENCES.md`, and cite them from the ADR or other document that states the decision.
- Check documentation that may have changed (vendor docs, young tools) at the time of the decision, and note the access date.
- Skip this for small, reversible changes such as renames, formatting, or bug fixes that make no design choice.
