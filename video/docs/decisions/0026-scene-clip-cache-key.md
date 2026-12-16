# ADR 0026: A clip cache keyed by all that a render worker is given and reads

- **Status:** Accepted (2026-12-16). The owner asked for it (Run G).
- **Size:** Slice. No new dependency, outside call or stored format that needs a migration.

## Context

`generate` rendered every segment on each run, because it empties its work folder first. A change to one line of a 24 minute video cost a full render. A stale clip is worse than a slow render: it puts old words or old art in a video that looks finished.

## Decision

We keep each rendered clip in `video/cache/segments/`, named by the SHA-256 of this data:

| Part of the key | Contents |
|---|---|
| Segment plan | Every field of the `SegmentSpec` except `index`: kind, frames, start frame, title, text, the round or scene plan, art index, backdrop |
| Renderer input | Settings, theme, badge text, art set, case look, cold open art and its beat-7 still |
| Named files | The bytes of every file that a string or path in those values names. A rig's part paths are read from its folder |
| Fonts | Every file in `assets/fonts/` |
| Renderer code | Every file of `kdp_longform` and `pack_contract` |
| Tools | Python, Pillow, NumPy and PyMuPDF versions, `ffmpeg -version`, `node --version`, the npm lock, GSAP, and the name, size and time of each HyperFrames and Chrome file |

Rules that keep a stale clip out:

- A value that the key cannot describe, or a tool with no version, switches the cache off for that run.
- A clip is stored only if its key is the same before and after the render.
- A clip is used only if its bytes match the hash stored beside it.

The index is not in the key, so a clip that moved in the episode is still the same clip. `generate --fresh` renders everything again.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: hash all renderer input and all renderer code | No list of dependencies to keep up to date | Any code change renders every clip again |
| Hash only the modules that draw each kind of segment | Fewer clips render after a code change | The list goes stale silently when an import is added |
| Compare file times, as build tools do | Fast | A checkout or a copy changes times both ways |

## What this does not establish

- The key does not read fonts that Windows supplies. A page that fell back to a system font would not render again after a Windows font update.
- It does not read the Windows version or the graphics driver.
- It assumes that the same input gives the same picture. HyperFrames scenes were checked this way by comparing a cached and a fresh render, not proved.
- Every segment's key holds the whole art set and case look. A change to one suspect's art renders every clip again.

## Consequences

- A change to narration or a hint renders only the clips whose picture or length changes. The sound is mixed again on every run.
- Nothing removes old clips. Delete `video/cache/segments/` to free the space.
