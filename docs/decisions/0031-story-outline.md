# ADR 0031: Story outline in the finale reply

Status: accepted (the owner approved the plan, 2026-12-04). Date: 2026-12-04. Amends [ADR 0021](0021-narrative-layer.md). Requirements touched: FR-12, FR-30 to FR-34, FR-60 to FR-62.

## Context
The narrative layer ties a book's mysteries together only through the detective, the prologue, the final phrase and the epilogue. Each mystery is written on its own, so settings and tone can drift, and no thread carries from case to case. The owner asked for a basic outline step.

This is a **Decision** because it changes a model reply contract and the story pack format, and adds a pack and prompt versions. It needs no schema migration, dependency or external call.

## Decision
1. **In the finale reply.** The finale is already the first reply about the whole book. On an outline pack it also gives `thread`, `payoff` and `outline`: one entry per mystery with `case`, `setting`, `premise` and `step`. No new command, status stage or content kind.
2. **Pack.** `StoryPack` gets an optional `[outline]` section with length caps (thread 300, payoff 300, premise 200, step 160 characters). The caps are our own choice. It needs `[narrative]` and a `character`. The new pack `eras.v3` is `eras.v2` plus that section. Earlier packs are unchanged.
3. **Prompts.** `cases-finale.v4` asks for the plan before the rest, and shows each case's sub-theme names so a setting fits the saved puzzles. `cases-mystery.v4` gives each mystery the thread, the payoff (marked as not to be revealed), every case's step with its own marked, and its setting and premise. v1 to v3 are unchanged.
4. **Checks (`content/cases.py`).** One entry per mystery, numbered in order. Settings follow the name rules and all differ. Every new string passes the length, one-line and word screens. A mystery's `port` must equal its planned setting (case and spacing ignored). A pack without `[outline]` refuses the fields. Nothing is repaired.
5. **Not printed.** The outline guides the writing only. The pages and the page count do not change. It is kept in the finale's case item, so it also appears in `book.json` and `video_pack.json`.
6. **Disclosure unchanged.** It enters through `content/llm.py` and is saved as `llm` with its event. The text answer stays YES.

## Alternatives rejected
- **A separate outline reply:** a new command, status stage and stored item for the same text.
- **A thread step only per mystery:** settings could still drift, and code would have nothing to check.
- **A printed thread line:** changes the story pages and layout; kept in BACKLOG.
- **Editing `eras.v2` or the v3 templates:** a used pack and its prompts stay frozen.

## Trade-off accepted
- The finale reply is longer, and a saved case still cannot be replaced. A weak outline stays unless the database is restored from a backup.
- Code checks only the setting and the shape. It cannot judge whether a premise or step is followed, builds suspense or pays off. The owner reads the outline before the finale is saved.
- Each mystery prompt shows the payoff. A reply could leak it early, and no check catches that.

## Sources and gaps
All read 2026-12-04 through a fetch agent. [97] reports that planning a storyline first gave stories people rated more coherent. [98] reports better plot coherence with a detailed outline, and names deviating from the plan as a failure mode. [99] says that generating chapters independently causes plot inconsistencies, which is why each mystery sees the other steps. [100] and [101] are genre rules: the reader gets the same chance as the detective, one detective, the criminal mentioned early. [102] is an author's tip from a blog write-up, which `research.md` does not count as support. The names thread, step and payoff follow its promise, progress and payoff, as our own choice.

Gaps: no source concerns puzzle books or beats this short, and none shows that an outline affects sales or enjoyment. [97] used five-sentence stories. [98] and [99] measure long model-written prose, [99] mainly with a model judge. None tests a fixed outline against a revisable one. [100] to [102] are craft conventions, not evidence. [101] was read on a page that dates its excerpt 1939. The "early culprit" rule is prompt text only. The caps are our own.
