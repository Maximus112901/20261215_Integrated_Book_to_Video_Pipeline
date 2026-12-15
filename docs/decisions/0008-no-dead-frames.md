# ADR 0008: Motion comes from animated elements, so the camera may stay still

- **Status:** Accepted (2026-12-02). The owner approved the plan in the session of that date.
- **Size:** Decision (see `CLAUDE.md`). It changes a domain rule. It adds no dependency and no stored format.

## Context

The domain rule said "No static frames. Every segment has camera motion." The renderer met it with a slow sine drift of 6 px (`drift_amplitude_px`). Earlier the owner removed the per-word pan and zoom, because it distracted. The drift was then the only camera motion left, and the rule existed to force it.

The owner prefers that movement comes from the animated characters, the timers and other elements in the video.

## Decision

The rule is now **No dead frames**. The picture always has motion. The motion comes from animated elements: characters, timers, reveals and transitions. The camera may stay still.

The drift code stays. The config value `drift_amplitude_px` is now 0.0, which turns it off. A value above 0 brings it back. The establishing push-in from zoom 1.00 to 1.06 stays.

This covers camera motion only. The safe-zone rule is unchanged.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: change the rule, set the drift to 0 | Matches the owner's wish; one config value to undo | A round with few moving elements may look like a still image |
| Keep the rule and the 6 px drift | No rule change | The owner does not want camera movement |
| Remove the drift code | Less code | Hard to undo; the owner may want a drift on some skins |

## What the sources do not establish

- No source was searched. The change removes a constraint on the owner's request and makes no design choice that needs evidence.
- YouTube's policy on "image slideshows" [1] is a reason to watch this. No source says how much motion avoids it.
- Nobody has watched a render with the drift off.

## Consequences

- Easier: no camera movement to judge for shimmer.
- Harder: until the animated characters exist, the timer and the reveals are the only moving elements in a solve window.
- The rule is no longer checked by a test that demands camera motion. Tests check that the drift is on when the config says so and off when it says 0.
- Revisit if the owner sees dead-looking rounds in the next render.

## References

[1] in `docs/REFERENCES.md`.
