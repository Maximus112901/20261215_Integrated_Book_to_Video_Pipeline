# ADR 0029: A series character and whole case scenes from the local model

Status: accepted. Date: 2026-12-04. The owner pre-approved acceptance if the record stays within their answers of that day and adds no dependency, app model call or disclosure change. The owner has not yet read this text or seen the trial pictures. Amends ADR 0023 (whole scenes), ADR 0024 (case art) and ADR 0028 (part scopes). FR-43.

Amended 2026-12-04 (owner's brief and plan approval): the character `silver-bun` is retired and `auburn-curls` replaces it. The character folder and its licence gate are built. See "Amendment: the redesigned character".

Amended 2026-12-04 by [ADR 0030](0030-claude-signs-case-scene-likeness.md): Claude may sign a case scene's likeness record. The master's record stays the owner's.

Build state (2026-12-04): **the character folder, its gate, `check-character` and case scenes (A4) are built.** A5 is not started. No real book has a scene. See "Build notes: A4".

## Context
The owner wants case pictures to be real scenes, and one main character with a strong design on the cover and in those scenes. ADR 0024 gives each case one object. ADR 0023 rejected whole model scenes after one trial. The owner's answers: this item is a trial and a decision only; Claude picks the character and the method; the character is an adult woman detective and a series mascot; a scene takes part of the opening page and adds no pages; whole model scenes are allowed if they pass.

## Trial (2026-12-04)
The pass bar and six poses were written before the first image. A pose passes with 4 of 5 identity features and no broken body. A method passes with 5 of 6 poses. Claude judged by eye. Records: `tools/comfy/spike_a2/` (not in git).

| Test | Result |
|---|---|
| Character from reference images (FLUX.2 klein 4B fp8, 6 GB card) | 6 of 6 poses, 21 of 24 images. About 68 s each at 512 × 768 |
| Character as a hand-built SVG with swappable poses | 6 of 6 poses by construction, but stiff and assembled from simple shapes |
| Scenes composed from drawn backgrounds and traced objects | 3 of 3 readable, 1–2% black, plain |
| Whole scenes, first prompt | Character recognisable in 12 of 12. Too dark: 28–66% black in three traces |
| Whole scenes, high-key prompt | Character recognisable in 9 of 9. After tracing, 8 of 9 at or under 10% black |

Faults seen: three hands or a broken sleeve in a few poses; colour leaking into a grey prompt; a white sheet of paper, and often the face, merging into a white wall; faint glasses in profile; lines imitating writing in drafts; a castle gate drawn as wrought iron. Of the three scenes picked as best, two still need hand tone fixes.

## Decision
- **Character.** An adult woman: curly auburn hair to below the shoulders, thin oval burgundy glasses, a long purple wrap coat with a stand-up collar, burgundy gloves and a dark brown cross-body bag. Working id `auburn-curls`. Master reference: seed 3314, FLUX.2 klein 4B fp8, PNG SHA-256 `70d4c9eedec3073fbcdad9c15f2dbf7d82181c3ff9e7334cf199667a4b3fc228`; its prompt is in the character's licence file.
- **Method.** New poses and scenes come from the model with our own character picture as reference [58]. Composing from a traced pose, traced objects and a drawn background is the fallback.
- **Home.** `puzzlebook/assets/characters/<id>/`: `character.toml` (one description sentence, five features, grey and colour anchors), the reference PNG, traced poses, `LICENCES.toml` and `reference/`. A story pack names its character, so only books on a new pack version get it.
- **Name.** The character has no name of her own. Each book keeps the detective name its finale reply saved. For a pack with a character, the finale and mystery prompts say the detective is an adult woman and give the description sentence. A saved book is never moved to such a pack.
- **Scene description.** A new reply kind `scene` through `content/llm.py`. The prompt holds the theme, each mystery's port and opening, and the rules, with no solution. The reply is strict JSON, one description of at most 240 characters for each mystery. It refuses the whole name of the culprit, place or item, hidden and control characters, and the screens the phrase reply uses. It is saved as `ContentItem` kind `scene`, category `text`, with an `llm` event. No migration: a corrected description is a new item with a revision in its key, and the latest counts. Saved object phrases are not touched. Human-only mode makes no prompt and takes no reply.
- **Image prompt.** A fixed high-key style text, the character sentence and the saved description. No personal data, brand, trademark, living artist or real person. The only reference image is our own character picture.
- **Picture and page.** `designs/<slug>/interior/scene-<n>.svg`, 4:3, at most 5.0 × 3.75 in, under the opening text, replacing the object for that mystery. A mystery with both files stops the build. A scene under 3.5 in wide stops the build. Page count and page plan do not change. No finale scene.
- **Greys.** The ADR 0024 six greys. Whole scenes trace with black only below L* 7. The character traces by colour anchors, the same grey for each colour in every picture. Aim for at most 10% black. A face or paper that merges into its ground is fixed by hand and noted in `source`.
- **Licence records.** Licence stays `model-traced`. `[[asset.part]]` gains `scope = "scene"`, allowed in interior art only, and an optional `character` id. A scene part keeps model, model licence, seed, prompt, draft PNG and tracer. The build hashes the character folder into the interior art record. Interior art still refuses a `composition` part.
- **Likeness.** The character folder needs an `[asset.likeness]` record, and so does each scene. The owner signs; Claude never fills it in. The owner searches for known characters with this look before signing the character.
- **Spoiler check.** The name check on the description, then the owner reads each scene against its solution before install.
- **Disclosure.** Unchanged. A build using a scene or the character records an `images` item with an `llm` event, and the answer is YES [1].
- **Opt-in.** Only a book that starts after this record, on a pack with a character. A published or submitted book is never opted in.
- **Rules to update when built.** The art rule in CLAUDE.md and ARCHITECTURE §7 gains the scene scope and the character folder. The character folder is in both. The scene scope waits for A4.

## Amendment: the redesigned character (2026-12-04)

**Context.** The owner asked for an original detective based on a passed-over candidate (curly auburn hair, plum coat) and added glasses. Their answers: clean outlines means crisp shape edges with no drawn lines; Claude picks and the owner reviews; her age stays that of an adult woman; `silver-bun` is retired; the character folder is installed now. The sections "Trial" above and the likeness trade-off below on "an older woman with a bun" describe the retired pick.

**Trial.** Criteria were written before the first image. Method, model and pose bar are unchanged. Records: `tools/comfy/spike_a2/redesign/` (not in git).

| Test | Result |
|---|---|
| Candidates, 3 prompts with 4 seeds | All 12 had a face and glasses. One prompt kept all five features in 4 of 4 |
| Six poses from the new reference | 6 of 6 poses, 23 of 24 images |
| Greys and colour by anchors | Master and six poses pass the SVG and flat checks, black 0% |
| Look-alikes | None recognised by eye. Three generic web searches (2026-12-04) showed no matching character |

Faults: the side part asked for is faint; the coat buttons are side by side, not at one hip; in no crouching seed does she look through the magnifying glass at the floor; white paper vanished on the page until near-white was traced to the lightest grey.

**Built.** `puzzlebook/assets/characters/auburn-curls/` holds `character.toml`, `master.svg`, six `pose-p<n>.svg`, `LICENCES.toml` and `reference/`. `design/character.py` is its one gate, and `check-character --id` runs it. `[[asset.part]]` gains the optional `character` key; old records load unchanged. The owner added the master's likeness record (dated 2026-12-04), and the folder passes the gate. The ADR's "deterministic tracers with tests" (A4) are not built: the tracing helper stayed in the trial folder.

**Likeness gap.** An orange-haired cartoon girl detective in purple (Daphne in Scooby-Doo, from memory) shares the two colours. Her hair shape, dress and scarf differ and she has no glasses. The owner's search should include that comparison. A web search cannot show originality.

## Build notes: A4 (2026-12-04)

- The new pack version is `eras.v2`: `eras.v1` plus `character`. Pack art is per pack id, so `eras.v2` has no tag art and draws its props in code.
- The character gate runs for the case prompts and scene prompts of a pack with a character, and for a build with scenes. A build of such a book without scenes does not read the character.
- A correcting `scene` reply may name some mysteries only. The first reply names every mystery.
- The image prompt names the character by the saved description sentence, which holds colour words. The reference picture is our own grey pose on white.
- The tracers are in `tools/image_art/`. A scene pixel takes the character's grey only when it is clearly coloured and close to one of her anchors. The 60 RGB distance and the 40 channel spread are our own judgement.
- A scene traces at 4 times the draft size with a speck threshold of 8. Lower settings lost her eyes and mouth.
- Measured on the scratch book: 8 drafts of 768 × 576, 61 to 77 s each, 330 to 550 KB for each traced scene. This replaces the 110 to 200 KB estimate under "Trade-off accepted".
- Staging refuses a job that `scene-jobs` did not write for that mystery. The character install refuses a pose whose reference is not the picked master.
- Scratch result: 2 scenes passed the pass bar in round 1, one after a hand fix to the hair. Three of four castle drafts failed the spoiler read, because their torches looked like the mystery's item.

## Acceptance criteria: A4, case scenes
1. The `scene` prompt and reply work through the reply door; fixtures cover valid, spoiling, over-long and malformed replies, and human-only refusal.
2. The character folder loads through one licence gate. A missing entry, likeness record or reference stops the build.
3. An opted-in book places each scene on its opening page at the sizes above. A book without scenes builds byte-identical to before.
4. The tracers move into `tools/image_art/` with tests for their pure parts. The app imports no image model.
5. One scratch book with all its scenes passes the build. Its pages are rendered and read, with no raster and an unchanged page count.
6. A new pack version names the character and gets the new finale and mystery prompts. Other packs render the same prompts as before.
7. The `interior-art` skill gives the steps. The owner approves the pages before any install.

## Acceptance criteria: A5, the character
1. A cover shows the character from her traced colour art, in `pop` (scope `object`) or `full` (scope `composition`), with the likeness records those scopes need.
2. A scratch cover is read at 500 px and 160 px.
3. Books without a character build as before. `disclosure` says images YES.

## Alternatives rejected
- **A hand-built SVG figure:** consistent, but stiff, and every new pose is hand work.
- **Composed scenes as the main method:** cleaner and lighter, but plain, and the backgrounds are the same simple shapes. Kept as the fallback.
- **A character name of her own:** saved books have their own detective names, and finale replies are not rewritten.
- **One character per book:** repeats the drawing and likeness work.
- **A full scene page:** adds pages and print cost.
- **The scene text in the old object phrase:** saved phrases cannot be replaced and are limited to 60 characters.
- **LoRA training or an IP adapter:** not tried. Both add weights and licences to clear, and reference images passed without them.

## Trade-off accepted
- All of ADR 0023's and 0024's: the gate proves a record exists, not that it is true.
- Whole scenes carry more risk of copied or look-alike content than single objects [86]–[88], [61]. A person must look at every scene.
- The name check cannot see a picture that hints at an answer.
- The first book with six scenes needs seven likeness records from the owner: six scenes and one character.
- One character across books makes the books look related. A flaw or likeness problem found later affects all of them.
- The look depends on one model and its pinned weights. A published description of the character does not reproduce her without them.
- An older woman with a bun and round glasses is a common device. No known character was recognised by eye, and no search was made.
- Protection of the art may be weak. Where a human inputs their own work and it is perceptible in the output, the Copyright Office would protect that portion [64]. Our reference picture is model output, so this does not help here. US view.
- Repository growth: about 110–200 KB for each traced scene.

## Sources and gaps
[1] KDP Content Guidelines, reread 2026-12-04. [58] FLUX.2 klein 4B card, reread 2026-12-04. [91] FLUX.1 Kontext. [92] Avrahami et al., consistent characters. [93] ComfyUI FLUX.2 klein tutorial. [64] Copyright Office report, Part 2, section II.E reread 2026-12-04. [61], [86]–[88] as recorded earlier, not reopened.

Gaps:
- [58] says multi-reference editing is supported. Neither it nor [93] says anything on character consistency. Our evidence for that is this trial only.
- [58] says the model fits in about 13 GB. Our fp8 run stayed under 6 GB; no vendor page read promises that.
- [91] is a different model and [92] a different method. Both were read as abstracts. They show that consistency is a known difficulty, not that klein solves it.
- The 240-character, 3.5 in, 10% black and L* 7 figures are our own judgement.
- One character, three settings, one judge. Other casts, crowds, other characters in a scene and action poses were not tried.
- Thin lines were not measured against KDP's 0.75 point minimum. Nothing was printed or checked in the Print Previewer.

## Amendment 2: a period variant, rich packs and a saved book (2026-12-19)

**Context.** Wintermere is set in 1893 and uses a rich pack. It was saved, not submitted, before any scene. The owner asked for the series detective in its case scenes, in 1893 dress, beside the suspects.

**Decision.**
- A period variant is a new character id (`auburn-curls-1893`) with its own rig. `auburn-curls` does not change, so earlier books and videos build as before.
- A pack with `[rich]` may name a character. Its mystery prompts are `cases-mystery.v7`, or `v8` with `[prologue]`: v5 and v6 plus the sentence that v3 added to v2. A rich pack still takes no `[outline]`.
- `set-story` moves a book with saved cases only when the new pack differs from the old one in its id and an added `character`, and the book has no publish event. This replaces "A saved book is never moved to such a pack" for that one case. A submitted book is never moved.

**Trade-off.** The saved cases of such a book were written from prompts that did not describe the character. The owner reads the scenes against the text.
