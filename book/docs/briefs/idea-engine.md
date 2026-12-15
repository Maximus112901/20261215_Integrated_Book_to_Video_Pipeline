# Run 2 plan: idea engine (R1, R2)

Size: Decision ([ADR 0039](../decisions/0039-research-in-claude-ai.md)). Date: 2026-12-07. Status: approved and built.

## Plan

```text
Decision: idea engine
Does: print research prompts for claude.ai, check the pasted replies, draw new niche pairs
Requirements: FR-4, FR-34, new FR lines for the prompts and the pairs
Touches: content/ (llm, prompts), research/, cli.py, config.toml [research], guard hook, two skills
Not doing: a web page, a verdict from a model, search captures for pairs, a large print book
Tests: thorough on prompts, reply parsing, pair draw and ledger, hook rule; light on the CLI
Accept: a pasted claude.ai reply is stored, and two draws never share a pair
```

## Order
1. Drive the B2 upload checklist in a browser on scratch data. It is the one Slice built and not checked this way.
2. R1: prompts, `research prompt`, hook rule and its tests.
3. R2: theme schema and store, `research themes`, `research pairs`, ledger, move the BACKLOG table.
4. Documents, `/simplify`, `/code-review`, `/security-review`, gate, hook tests.

New `config.toml` values (our own limits, not KDP rules): `pair_draw_count = 8`, `max_theme_entries = 200`.

## Acceptance criteria

| # | Criterion | Check |
|---|---|---|
| 1 | The B2 upload checklist shows on the book page in KDP's Details order | Browser, scratch data |
| 2 | `research prompt brief` prints the theme, limits and reply shape. It holds no author or forbidden term. It refuses a human-only book | Tests, one command |
| 3 | `research prompt snapshot` names every snapshot field, and a reply in that shape passes `research import --check` | Test |
| 4 | `research themes` stores a valid reply. It refuses extra keys, long themes, trademarks, bad positions and future dates | Tests |
| 5 | A stored theme file holds no raw reply | Test |
| 6 | `research pairs` gives the same pairs for the same input and seed, never repeats a pair, and uses a theme once per draw | Tests, two scratch draws |
| 7 | Hand-written ledger cells survive a draw. A broken ledger is refused and unchanged | Tests |
| 8 | `research/pairs.md` holds the 8 BACKLOG pairs, and BACKLOG links to it | Read, test draw skips them |
| 9 | `prompt` and `save-reply` run with no session search. A brief save with no search is refused unless the writer names claude.ai | Hook tests |
| 10 | A scratch book goes from brief prompt to word-list prompt with a fixture reply | Commands |
| 11 | Skills, ADR, ARCHITECTURE, REQUIREMENTS, REFERENCES and ROADMAP describe what is built | Read |
| 12 | The gate and the hook tests pass | Commands |
| 13 | Real claude.ai replies pass the checks, and the themes are useful | **Owner judges** |

## Owner gates after the build
- Run `research prompt themes` in claude.ai with real chart screenshots, cropped of account details, and bring the reply back.
- Judge the pairs and pick a large print theme.
- Check the claude.ai training setting before the first screenshot upload.
