# ADR 0006: The owner may polish cover and thumbnail pictures in Gemini

- **Status:** Accepted (owner, 2026-12-15, in the Run D stop).
- **Size:** Decision (see `AGENTS.md`). It changes a domain rule about art provenance.

## Context

The local image model gives rough edges and uneven fills. The owner wants Gemini (Nano Banana) to polish the output of local generation. The app must make no network call (book ADR 0008). The owner decided that the step applies to covers and thumbnails only. It does not apply to rig parts, case scenes, the series character or a companion.

## Decision

1. The owner runs the polish in Gemini by hand and returns the picture. The app and Claude make no call.
2. A cover picture is traced to vectors after the polish, so the cover stays vector art.
3. The record is an optional `[asset.part.polish]` table on a `model-traced` part: `tool`, `run_by = "owner"`, `image` (a file in `reference/`), `prompt`, `terms_url` (https) and `terms_accessed`. The polished image is part of the design hash.
4. The build refuses a missing image, a non-https address, and a polish on a `scene` part or a part with `character` or `companion`.
5. Disclosure stays "yes" for images. The owner signs the likeness record. An agent never does.
6. The prompts and the thumbnail brand rules are in [video/docs/thumbnail-gemini-prompts.md](../../video/docs/thumbnail-gemini-prompts.md).

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: owner runs it, record on the part | No call by the app. The record is checked by the build | The owner does one manual step for each picture |
| Direct API client | No manual step | An outbound call and a key. Rejected by book ADR 0008 |
| A new licence name `gemini-polished` | A clear label | Eleven modules test `model-traced`. A second name would need changes in each |

## What the sources do not establish

- No source was read for this decision. The tool's terms page on commercial use of its output has **not been opened yet**. No polished picture ships before the owner or Claude opens it and records the access date in `terms_accessed`.
- The record shows that the owner ran the tool. It does not prove who made the picture or who owns it.

## Consequences

- A thumbnail picture has no licence gate in code yet. Its source is written beside the file by hand.
- A polish can change a likeness. The owner's likeness record is the control.
