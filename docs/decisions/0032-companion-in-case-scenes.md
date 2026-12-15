# ADR 0032: A book companion (a ghost dog) in case scenes

Status: accepted (the owner approved the plan, 2026-12-04). Date: 2026-12-04. Amends [ADR 0029](0029-series-character-and-case-scenes.md) (one reference picture, only the character in a scene) and [ADR 0030](0030-claude-signs-case-scene-likeness.md) (what the scene check covers). Requirements touched: FR-43.

Build state (2026-12-05): the code, prompts, tools and the `haunted.v1` pack are built. One real book, `ghost_dog_murder_mystery_word_search`, has six companion scenes with records signed by Claude (ADR 0030), and is exported. It is not uploaded. Two of the six traces have a hand fix, noted in their licence entries. Nothing was seen in print or the KDP Print Previewer.

## Context
The owner chose a cozy murder mystery word search with a ghost dog. They want the dog on the cover and in the interior scenes. The series detective still solves each case; the dog is a witness. ADR 0029 allows one reference picture in a scene (our own picture of the series character) and no animal.

This is a **Decision** because it changes the scene licence record, the scene prompts, the story pack format and what is sent to the local image model. It needs no schema migration, dependency, app model call or disclosure change.

## Trial (2026-12-04)
The pass bar was written before the first image. Claude judged by eye. Records: `tools/comfy/spike_dog/` (not in git).

| Test | Result |
|---|---|
| Dog candidates, 3 prompts x 4 seeds, text only | Two prompts passed. The third drew a white wire terrier, which the bar rules out as too like a known comic dog |
| One refinement round, 4 seeds, the pick as reference | All four kept the dog and added wispy paws |
| Scenes with two references (detective, dog), 4 scenes x 2 seeds | 4 of 4 scenes passed. Detective 5 of 5 features in 8 of 8, dog at least 4 of 5. One woman and one dog in all 8 |
| Grey trace | Black 0 to 2%. With the character's anchors alone the pale dog traced as the wall grey in two scenes; dog anchors fixed it |

Faults seen: colour leaks from the description words although both references are grey; one dog had solid paws; one pose had both arms pointing; a pale wall traced with ragged patches. Each scene took about 125 s, twice the one-reference time [58].

## Decision
1. **Pack.** `StoryPack` gets an optional `[companion]` section: `id` and `role` (one line). It needs `character`. The new pack is `haunted.v1`. Other packs are unchanged.
2. **Home.** One book's companion lives in `designs/<slug>/companion/`: `companion.toml` (description sentence, five features, grey and colour anchors), the reference PNG in `reference/`, `master.svg` (colour), `grey.svg` and `LICENCES.toml`. `design/companion.py` is its one gate.
3. **Likeness.** The `master.svg` entry needs an `[asset.likeness]` record that **the owner signs**. Claude never writes it.
4. **Scene prompts.** A companion pack uses `scenes.v2` and `scene-image.v2`. They name the companion's role and description and allow only the character and the companion in a picture. The dog must not point at, hold or look at the culprit, place or item. v1 templates stay unchanged.
5. **References.** A scene job of a companion book names two reference pictures: the character's grey pose, then the companion's grey picture. Both are our own art. The app still calls no model.
6. **Licence record.** `[[asset.part]]` gains an optional `companion` id. A scene of a companion book must name its character and its companion. The build hashes the companion folder into the interior art record.
7. **Tracing.** The tracer takes the companion's anchors with a lower colour floor than the character's, so a pale animal keeps its own grey.
8. **Scene likeness.** Claude may still sign a scene (ADR 0030). The fixed check now also compares the companion with its master and reads the spoiler rule.
9. **Disclosure.** Unchanged. Images YES, text YES [1].

## Alternatives rejected
- **Text only, or the dog on the cover only:** the owner wants it in the scenes.
- **A composed scene** (the dog traced from its own picture and placed on the detective's scene): kept as the fallback. The trial did not need it.
- **The dog in `puzzlebook/assets/characters/`:** it belongs to one book's story. A later series use would need its own record.
- **A second series-character slot in the character folder:** the character is a person with a series licence; the companion has a different life and owner record.

## Trade-off accepted
- All of ADR 0029's: the gate proves a record exists, not that it is true.
- The v2 templates and the tracer's companion thresholds are written for a pale dog. A companion of another kind needs new template versions and its own thresholds.
- Two references take about twice the time of one.
- Published work reports that several references can blend or swap subjects [103], [104]. Eight pictures showed none. That is a small sample, and every scene of the book needs a look.
- The same name check as before cannot see a dog that hints at an answer.

## Sources and gaps
[58] FLUX.2 klein 4B card, reread 2026-12-04: "Text-to-image and image-to-image multi-reference editing in a single unified model." [103] and [104] read 2026-12-04. [1] as recorded earlier.

Gaps:
- [58] says nothing about two different subjects, animals or identity keeping.
- [103] studies real people, not a drawn person and a drawn animal. [104] does not test this model. Both are loose analogues, and both argue against reliance on multiple references.
- No standard covers this. No source says readers like a ghost animal in a mystery; the idea is the owner's.
- Thin lines were not measured against KDP's 0.75 point minimum. Nothing was printed or checked in the Print Previewer.
