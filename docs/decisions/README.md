# Decision records

ADR-1 to ADR-6 are rows in the table in [ARCHITECTURE.md §9](../ARCHITECTURE.md#9-decision-records). They are not back-filled into files.

A new **Decision** (see `CLAUDE.md`) gets a file here and a row in that table.

- **Name:** `NNNN-slug.md`, numbered from `0007` to continue the table's ADR-7, ADR-8, and so on.
- **Length:** one or two pages.
- **Sources:** follow `.claude/rules/research.md`. Cite numbered entries from [../REFERENCES.md](../REFERENCES.md).

## Template

```markdown
# ADR NNNN: <decision in a few words>

Status: proposed | accepted | superseded by NNNN. Date: YYYY-MM-DD.

## Context
What forces the choice. Link the requirement IDs.

## Decision
What we do.

## Alternatives rejected
Each with the reason.

## Trade-off accepted
What we give up.

## Sources and gaps
[n] citations. What the sources do not support.
```
