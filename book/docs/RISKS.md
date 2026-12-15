# Risks: Puzzle Book Factory

Moved out of [ROADMAP.md](../../docs/ROADMAP.md) because it changes rarely. Re-check it before each phase.

| Risk | Impact | Mitigation |
|---|---|---|
| KDP changes limits or rules again (it has twice since 2023) | Queue or compliance logic goes stale | Rule values in config (ADR-6); a dated constraints table in REQUIREMENTS §6, re-checked before each phase |
| Account flagged for volume patterns or near-duplicates | Book removal or termination | Weekly quota, similarity check, varied templates, quality over count |
| Wrong AI disclosure | Book blocked; repeat offences end the account | Provenance-derived answers (ADR-4); conservative "when unsure → yes" |
| LLM word lists are off-theme, too long or contain trademarks | Bad puzzles, listing risk | Validator, editable lists, trademark screen, hand-typed mode |
| Model replies arrive malformed or vary between models | The round trip fails or needs retries; Claude Code removes the manual copying, not this parse risk | Strict JSON schema in every prompt, tolerant extraction of the JSON block only, clear error shown with the prompt ready to resend |
| Model text put through the hand-typed door (this includes Claude Code saving its own lists with `type-list`) | Wrong "no" disclosure | Two separate, labelled inputs; no relabelling; noted as a limit in ARCHITECTURE §7; answer YES by hand when unsure. The `type-list` hook from ADR 0013 denies an agent's call without `--db` (text matching; `--db` pointing at the real file gets past it) |
| Pasted reference text carries prompt-injection or copied prose | A chatbot follows hidden instructions, or the book reuses someone's text | Decision at Phase 4 step 12: size cap, untrusted input, vocabulary only, provenance record |
| Wrong category chosen at upload (seen on the first book) | Book shelved among fiction, found by no puzzle buyer; possible "misleading" flag | Upload checklist in KDP's order with a category note (Phase 4 step 10) |
| Listing text differs from the files (subtitle casing or cut subtitle) | KDP manual review rejects it | Step 6 fix (done); pre-flight panel (Phase 4 step 11) |
| Free research signals are weaker than Book Bolt | Worse niche picks | Owner-taken screenshots and saved pages (ADRs 0014, 0022). CSV and sales-report import are not built |
| Google Trends API access denied | No automated trend data | No importer is built; check trends by hand |
| Print rejects (margins, bleed, fonts) | Upload delays | pypdf checks in tests; Previewer pass required at M1 |
| Draft or submission uses up a weekly slot (confirmed for a submission, 2026-11-19) | Wasted slots | Save as draft until the book is final; the slot counter (ADR 0017) |
| Traced model art resembles existing art or a mark, carries a model flaw, or is weakly protectable (ADR 0023) | Takedown, a poor cover, art others may copy | Single objects only; a person looks at each; no brand, artist or real person in prompts; reference, seed and prompt recorded; images answered YES |
| A whole-cover composition reads as another book's cover, or reading saved cover images breaks Amazon's terms (ADR 0028) | Takedown or account action | A likeness record the owner signs, after their own search; traits in words only; no cover traced or given to the model. The check covers only pages seen. The owner accepted the terms risk [29] on 2026-12-04 |
| A case scene copies or resembles another work, and only Claude checked it (ADR 0030) | Takedown or account action, maybe for every book of the series | A fixed four-step check; drop a doubtful scene; the build report names who signed; the owner approves the pages. No person searches for look-alikes. The owner accepted this on 2026-12-04 |
| A model weight file is taken from a source with another licence (ComfyUI's tutorial links a non-commercial-tagged VAE) | Art made without a cleared licence | Repository and SHA-256 pinned in `tools/image_art/README.md`; the gate cannot check the file used |
