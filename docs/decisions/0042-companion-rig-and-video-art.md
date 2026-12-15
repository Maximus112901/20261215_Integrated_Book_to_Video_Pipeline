# ADR 0042: A companion rig, video approvals and case backgrounds

Status: accepted (owner, 2026-12-08). Date: 2026-12-08. Amends [ADR 0032](0032-companion-in-case-scenes.md), [ADR 0036](0036-character-rigs-in-video-pack.md), [ADR 0038](0038-video-pack-format-3.md) and [ADR 0040](0040-sprite-sheets-suspect-kit-posed-scenes.md). Requirement: FR-81. Plan: [dog-video-art](../briefs/dog-video-art.md).

## Context
The video project needs the book's companion as SVG parts with poses and a licence record. A sprite sheet alone has labels and a white background. It needs a recorded video right for the case pictures. It needs a background for each case without the detective and the dog, so that colour figures can stand in it. This is a **Decision**: a stored format that a second project reads changes, a new owner-approved record appears, and a domain rule changes.

The interior art hash includes the bytes of `interior/LICENCES.toml`, and the companion hash includes its folder. A change in either folder makes the export of the submitted ghost dog book out of date, and `video-pack` then refuses.

## Decision
- **Dog rig** in `assets/rigs/<companion id>/`, cut from the companion master. It has its own dog part names and its own `poses.toml`: stand, sniff, look up, head tilt, tail wag and sit. Sit uses a swapped hindquarter that Claude draws.
- The rig records the sha256 of the master that it was cut from. `video-pack` refuses when the book's master differs, because two books may each have a companion with one id.
- The rig's full figure needs the owner's likeness record, and every file needs `commercial_use` and `video_use` true. The rig serves the video pack only.
- **Video records** go in `designs/<slug>/video/LICENCES.toml`, outside the folders that the export hashes. An approval names one case picture, its sha256, the date and the basis. An agent writes an approval only to record one that the owner stated.
- `video-pack` refuses a `video` case whose picture has no approval, or has changed since the approval. It writes nothing, and it removes the earlier pack files of that case.
- **Backgrounds** are colour, vector and 16:9, in the same `video/` folder. The local model edits the case scene draft to remove both figures and colour the room. The trace is `model-traced`, with a model record and the owner's likeness record.
- A background is optional. `video-pack` names each `video` case that has none.
- **Video pack format 5:** `assets.characters[]` takes the role `companion`, `assets.backgrounds[]` is new, and each case picture entry says `video_use`.

## Alternatives rejected
- `video_use` in `interior/LICENCES.toml`. The loader needs a new key, and the submitted book then needs a new export for no printed change.
- A new picture of each setting. It does not match the room that the reader saw.
- A trained model that rigs a non-human character [138]. It adds a model and needs annotated frames.
- The sprite sheet as the dog art. It has labels and a white background.

## Trade-off accepted
- One view only. Turned parts give a head tilt or a tail wag, not a walk or a turn.
- An edited background can differ from the printed scene.
- The printed scene stays grey, and the background is colour.
- A format 4 reader cannot read format 5. The video project has not yet read format 3 or 4.
- The era book needs approvals before its next pack.

## Sources and gaps
[135] Smith et al.: animates a drawn figure by body part groups, joints and a draw order. It is about human figures, and it warns that not every limb motion works on a flat plane. [137] SVG 1.1: rotation about a point. [138] Gu et al.: rigs non-human characters, but with a trained diffusion model and a few annotated frames. [139] FLUX.2 klein 4B card: states Apache 2.0 and image editing. It says nothing on who owns outputs or on video use.

**Gaps.** No source that we opened covers a cut-part rig for a dog, the pose list, or the removal of figures from a flat illustration. Nothing read shows that the edit keeps the room's layout. No paper or standard covers a video approval record.
