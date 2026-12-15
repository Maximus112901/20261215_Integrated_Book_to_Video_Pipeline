# Layered character parts: prompt for the Puzzle Book Factory

Paste everything below the line into a new Claude Code session opened in the Puzzle Book Factory project. This is the owner's request for phase ART-D ([ADR 0010](../decisions/0010-book-art-in-videos.md), [ADR 0007](../decisions/0007-video-engine.md)). The agent in the video project does not edit that repo.

---

Add layered character parts to the `video_pack.json` export, so the video project can animate a character.

This is a Decision under this project's rules. It adds art that a second project reads, and it extends a stored format. Write the plan first. Wait for my approval before you change code or make art.

## Why

The video project will play short animated scenes of the main character between the puzzle rounds. It animates the character from separate parts. It rotates the head, moves the arms, swaps the eyes to blink, and swaps the mouth shapes while a narrator speaks. It cannot do this from the flat scene SVGs. Each scene SVG is one flat layer, and the video project does not cut it apart.

## What I need

For each story book that has a main character, one **character rig set**: a group of SVG files that draw the character in separate parts.

Required parts:

| Part | What it is |
|---|---|
| `head` | The head, without eyes and mouth |
| `torso` | The body, without head and arms |
| `arm_left`, `arm_right` | One arm each. Add `forearm_left` and `forearm_right` if the design allows a bent arm |
| `eyes_open`, `eyes_closed` | Two eye states, for a blink |
| `mouth_closed`, `mouth_open`, `mouth_wide` | Three mouth shapes. The video project swaps them. It does no lip-sync |

Optional parts, only if the character design has them: `legs`, `tail`, `ears`, and held items such as a magnifying glass. List them in the plan. Do not invent a part the character does not have.

## Art rules

1. SVG only. Path-only, no embedded rasters, as the current scene art is.
2. A transparent background. No scene, no shadow baked into a part.
3. All parts share one `viewBox`. Each part sits at its rest position in that box, so drawing all parts at once gives the assembled character in a neutral pose.
4. Parts overlap at joints. A rotated arm or head must show no gap.
5. The character matches the look of the book's scene art. Same line weight, same palette, same character as in the scenes.
6. Each part has its own licence record in the same `LICENCES.toml` format as the scene art: file, source, model, seed, prompt, tracer, `commercial_use`, and the likeness check result. The record must say whether it covers video use. If it does not, say so. Do not guess.
7. Also export `character_full.svg`: the assembled character in the rest pose, in one file. The video project uses it to check the parts.

## Export format

Add an optional key to the `assets` object of `video_pack.json`. It is additive. Unknown keys are only a warning in the video project today, so `format_version` stays 2 for now.

```json
"characters": [
  {
    "id": "<stable id, lower case>",
    "name": "<name as written in the story pack>",
    "viewbox": [0, 0, 1024, 1024],
    "full": { "path": "...", "sha256": "...", "licence": "..." },
    "parts": [
      {
        "part": "head",
        "path": "...",
        "sha256": "...",
        "licence": "...",
        "pivot": [512, 380],
        "parent": "torso",
        "z": 20
      }
    ]
  }
]
```

- `pivot` is the joint point in `viewbox` units. The video project rotates the part around it.
- `parent` names the part it follows, or is `null` for the root.
- `z` is the draw order. A higher number draws on top.
- `name` comes from the story pack, as written. Do not rename or rewrite it.
- Every path and licence path is relative to the factory root, as for the other assets. Every file needs a sha256.

You may propose a better shape for this block. Explain the reason in the plan. Keep the three rules: one stable id per character, a hash and licence per file, and a pivot and parent per part.

## How to make the parts: decide with me

I do not know how you can produce layered parts. Do not choose in silence. In the plan, give the options with their risks and your recommendation. Cover at least:

- Generate each part separately with the current model. Risk: parts may not match each other.
- Generate the full character, then split it into parts by hand or by tool. Risk: hidden areas behind the head and arms have no art.
- Draw the parts as SVG by hand or by script. Risk: effort, and the look may not match the scenes.

For each option, state: the effort, whether the look matches the scenes, and what the licence and likeness records can say. Then wait for my choice.

## Checks before writing

Stop and write nothing when a check fails. Repair nothing.

1. Every required part exists for every character.
2. Every part has the same `viewbox` as the character.
3. Every sha256 matches its file. Every licence path exists and holds an entry for the file.
4. Every `commercial_use` is true.
5. Every `parent` names a part of the same character, and the parent links form a tree with one root.
6. Every `pivot` lies inside the `viewbox`.
7. Drawing all parts at rest, in `z` order, matches `character_full.svg` within a small pixel difference. State the difference you allow.

## Shared fixture

The video project copies one fixture byte for byte and tests its loader against it.

1. Add a character to the synthetic story fixture in `tests/fixtures/video_pack/`.
2. Use invented, simple shapes, such as circles and rectangles. Take no art from a real book.
3. Give it all required parts, with pivots, parents and `z` values, and made-up hashes.
4. Add a test that fails when the built bytes differ from the fixture.
5. Add one negative fixture or test for each check above.

## Real books

1. Run `video-pack` for `ghost_dog_murder_mystery_word_search` after the parts exist, if `status` shows its export as current.
2. Do not export into `out/historical_murder_mystery_word_search/`. That book is published. For its character, make the parts only if I ask, and handle its export problem as in the earlier request. Explain the options and let me choose.

## What I do not need

- No animation data, poses or timing. The video project makes them.
- No lip-sync data.
- No change to existing keys or to the scene art.

## Report back

Short. Use these headings: **Plan** (options and your recommendation), **Format** (the final JSON block), **Checks**, **Files**, **Risks**. Say what you did not verify. I will paste the report into the video project's session.
