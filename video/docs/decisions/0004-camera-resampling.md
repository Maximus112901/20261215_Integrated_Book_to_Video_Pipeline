# ADR 0004: Move the camera with `Image.resize` and a float source box, not an affine transform

- **Status:** Accepted (2026-12-02). The owner delegated the call to the agent on 2026-12-02. The agent compared the spike's enlarged stills (`work/spike_pan/comparison.png`): B and C look close to the reference, A draws some lines darker. On 2026-12-03 the owner viewed the clips, could not tell them apart, and told the agent to keep its recommendation. The filter stays bicubic. It is a config value, so the owner can switch to Lanczos.
- **Size:** Decision (see `CLAUDE.md`). It changes one method in ADR 0001 and [PLAN.md](../PLAN.md) §2.

## Context

ADR 0001 draws static layers at 2x and then applies one bicubic affine transform for the camera. That shrinks the layer by about 1.5 to 2.0 times (zoom 1.35 to 1.00). In Pillow 13.0.0, `transform` with a bicubic filter reads a fixed 4x4 neighbourhood at any scale [15]. `resize` widens its filter by the shrink factor [16]. A fixed-width filter on a shrinking image causes aliasing [14].

The M1 spike (`scripts/spikes/pan_spike.py`) measured four methods. It used a synthetic 888 px stage, three camera paths and 180 frames per path. The reference was a 4x drawing, shrunk with Lanczos. Values below are the range over the three paths, on the owner's PC, one run.

| Method | Max motion error, px (limit 0.1) | RMS error vs reference | Shimmer RMS | Median ms per frame |
|---|---|---|---|---|
| A: affine bicubic (ADR 0001) | 0.000–0.094 | 9.30–13.21 | 4.92–8.43 | 60–61 |
| B: `resize` Lanczos, float box | 0.001–0.010 | 1.20–1.69 | 0.39–1.00 | 39–47 |
| C: `resize` bicubic, float box | 0.001–0.008 | 2.38–2.43 | 0.65–1.52 | 30–34 |
| D: affine to 2x, then `reduce(2)` | 0.000–0.025 | 4.12–5.73 | 2.24–3.77 | 243–266 |

- RMS error and shimmer are on grayscale values from 0 to 255, over the whole stage. Shimmer is the frame-to-frame change of (method − reference).
- In enlarged still crops, A draws some grid lines darker and sharper than the reference. B and C look close to the reference.

## Decision

The composer moves the camera with `Image.resize(stage_size, resample, box=camera_box)` on the 2x layer. The box holds floats [16], so the camera moves by fractions of a pixel. The resampling filter is a config value. It starts as **bicubic** (C). It changes to **Lanczos** (B) if the owner sees shimmer in the bicubic clips.

This covers camera motion over cached layers only. All other parts of ADR 0001 stay.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: `resize` with a float box | Passes the motion limit; much less error and shimmer than A; faster than A | The camera cannot rotate (the plan has no rotation) |
| Affine bicubic (A) | The approved plan; can rotate | Worst error and shimmer; slower than B and C |
| Affine to 2x, then `reduce(2)` (D) | Adds antialiasing and keeps affine | About 5 to 9 times slower than B or C, with more error |

## What the sources do not establish

- The paper [14] tests still images in machine-learning evaluation, with larger shrink factors than this tool uses. It is a preprint as read here. It does not study video or shimmer.
- No Pillow document states that `transform` does not antialias. That is a reading of the C source [15].
- The reference uses the Lanczos filter, so the error numbers favour B over C.
- The owner saw no difference between the clips by eye (2026-12-03). This is one viewer on one display, not a measurement.
- The timings cover the stage resample only. Overlays, the 1920x1080 frame and encoding are not included.
- The test scene has grid lines, letters in Pillow's built-in font and one dot. It has no paper texture and no book art.

## Consequences

- Easier: the camera becomes a source rectangle, which is simple to test.
- At 30 fps, a 20 min episode has 36,000 stage frames. In one process, the resample alone takes about 18 to 20 min with C, or 23 to 28 min with B. M2 needs the parallel segments and the segment cache in the plan.
- Revisit if the design needs camera rotation, or if M2 shows shimmer on real art.

## References

[14], [15], [16] in `docs/REFERENCES.md`.
