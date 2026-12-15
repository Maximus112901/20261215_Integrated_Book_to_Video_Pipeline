# ADR 0001: Render frames with Pillow, rasterize with PyMuPDF, encode and mix with the ffmpeg CLI

- **Status:** Accepted (2026-11-29). The owner approved the plan ([PLAN.md](../PLAN.md)) and accepted the PyMuPDF AGPL licence on 2026-11-29 (see Consequences).
- **Size:** Decision (see `CLAUDE.md`).

## Context

The pipeline must turn a KDP book's grids, SVG art and PDF cover into 10–30 min 1920x1080 H.264 videos with smooth camera motion, timed overlays and a mixed audio track. It must run on one Windows PC, be deterministic, and be testable without rendering video. The PC already has ffmpeg 7.1 (with `loudnorm`, `acrossfade`, `sidechaincompress`, `xfade`, and the encoders `libx264`, `h264_nvenc`, `h264_amf`, `h264_qsv`; checked 2026-11-29). The book art is SVG and the cover is PDF.

Without a decision, no milestone can start.

## Decision

> **Note (2026-12-06, ADR 0011):** character scenes are drawn by HyperFrames, not Pillow. Pillow and ffmpeg still draw and join everything else.

- **Pillow** draws each frame. Static layers are drawn once at 2x size and cached. Each frame applies one affine transform for the camera and then draws the timed overlays. Pillow is MIT-CMU licensed [10]. Its `Image.transform` method takes a transform method and a resampling filter [9].
- **PyMuPDF** rasterizes SVG art and the PDF cover to PNG. Its documentation lists SVG and PDF among the input types it opens [7], and its feature table lists page rendering for "All document types" [8].
- **ffmpeg runs as a subprocess.** Python builds the argument lists (pure, tested functions) and pipes raw RGB frames to the encoder. No wrapper library is used. Segments are joined with the concat demuxer, which needs the same streams, codecs and time base in every file [6]. The pipeline encodes every segment with one settings profile for this reason.
- **Loudness:** a two-pass `loudnorm`. The filter implements EBU R128 and supports a two-pass linear mode when `measured_I`, `measured_LRA`, `measured_TP` and `measured_thresh` are all given [5], [4].
- **pydantic** validates `video_pack.json` and narration scripts at the boundary, with `extra='forbid'` [11] and strict mode [12].
- **pytest-cov** measures coverage on `domain/` and `application/` (dev dependency only).

Dependencies are added with the milestone that first uses them (M1), not before.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: Pillow frames + ffmpeg CLI | Sub-pixel camera motion; one drawing model that tests can check; ffmpeg already installed | Python draws every frame (CPU cost; mitigated by caches, parallel segments, the segment cache) |
| ffmpeg filter graph only (`zoompan`, `crop`, `overlay`) | Fast; no per-frame Python | Integer-pixel crops can stair-step on slow pans; long filter graphs are hard to test; timed overlays become long expressions |
| moviepy | High-level API | Another layer over ffmpeg that hides the command; per-frame Python cost stays |
| cairosvg or resvg for SVG | Possibly better SVG fidelity | cairosvg needs the Cairo DLL on Windows; one more dependency besides the PDF rasterizer |
| ffmpeg-python wrapper | Builder API | Not needed: argument lists are plain data and easier to test as golden lists |

## What the sources do not establish

- **Pillow affine plus bicubic (checked by the M1 spike, 2026-11-29):** `transform` accepts bicubic, but it aliases when it shrinks the 2x layer. `resize` with a float box did better in the measurements. [ADR 0004](0004-camera-resampling.md) (proposed) replaces the camera method.
- **PyMuPDF SVG fidelity** is not described in [7] or [8]. The KDP art may use SVG features MuPDF draws differently. M1 compares a raster with the KDP preview PNGs.
- **Speed:** no source gives a frame rate for this design. Render time is measured in M2, and the NFR target is set from that measurement.
- **The loudness target:** EBU R 128 recommends −23 LUFS for broadcast programmes [4]. No source read here states YouTube's playback reference level. The plan's −14 LUFS starting value is not supported yet. It is checked against a primary source before M2 fixes it.
- **The concat demuxer** page does not say in so many words that it joins without re-encoding [6]. M2 checks it with `-c copy` and `ffprobe`.

## Consequences

- **The AGPL licence of PyMuPDF (accepted by the owner, 2026-11-29).** PyMuPDF is offered under the AGPL or a commercial licence [8]. The owner's reasoning: PyMuPDF is a local content-creation tool here. It is not embedded in, distributed with, or exposed through an application or service, and only its output (images) goes into videos. The AGPL text supports this [13]:
  - §2: covered works that you do not convey may be made, run and propagated "without conditions so long as your license otherwise remains in force".
  - §2: output is covered "only if the output, given its content, constitutes a covered work". Rasterized pages and art are not PyMuPDF.
  - §13 applies only to a *modified* PyMuPDF that users reach over a network.
  - So no commercial licence and no PyMuPDF credit in videos are needed for this use.
- **What the licence does not grant:** rights to the source material. The PDFs and SVGs are the owner's own KDP books and art, and the licence gate (`LICENCES.toml`) still applies to every asset.
- **Revisit if** this repository is ever shared or published, the tool is offered to other people, or it runs as a network service. Sharing code that uses PyMuPDF is conveying under §0, and the AGPL terms then apply. The decision also covers SVG rasterization, under the same reasoning. This is the owner's licence reading, not legal advice.
- Easier: deterministic frames, unit tests on all geometry and command assembly, smooth motion.
- Harder: render time is CPU-bound. The design depends on the caches.
- Revisit if M2 renders a 20 min episode much slower than real time even with parallel segments, or if SVG fidelity is poor.

## References

[4], [5], [6], [7], [8], [9], [10], [11], [12], [13] in `docs/REFERENCES.md`.
