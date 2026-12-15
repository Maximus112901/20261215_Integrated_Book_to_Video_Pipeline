# ADR 0008: No external calls in v1

Status: accepted. Date: 2026-11-18.

## Context
FR-2 planned search-suggestion lookups against Amazon's search bar: cached, rate-limited, with a generic User-Agent. That endpoint has no public documentation, and Amazon's terms for automated use of it were never researched. The project already forbids scraping Amazon results, so the lookup sat close to a line the project draws elsewhere. It also needed cache, rate-limit and error-stop code (NFR-7) for one Should-priority feature. The owner decided to drop it.

## Decision
The app makes no network request in v1. FR-2 and NFR-7 are removed. Research comes from CSV imports (FR-1) and manual entry (FR-5). The owner carries prompts to a chatbot by hand (ADR-7), which is not an app call.

## Alternatives rejected
- **Keep FR-2 as planned:** the terms risk is unresearched, and it adds code for a Should feature.
- **Defer it as a later Decision:** possible, but the owner preferred to drop it. It can return as its own Decision with the research in `.claude/rules/research.md`.

## Trade-off accepted
Weaker niche signals than live suggestions would give. The owner can still type phrases found in a browser by hand.

## Sources and gaps
No source supports the removal. The reason is a gap: Amazon's terms for this endpoint were not researched, and this record does not claim they forbid it.
