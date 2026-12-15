# Plan: video pack format 4

Approved and built 2026-12-08. The choices and their reasons are in [ADR 0018](../decisions/0018-video-pack-format-4.md).

## Built

1. Loader: formats 2, 3 and 4, suspects per case, poses, expressions, recolour, sheets and case notes.
2. Licence gate: kit parts through `likeness_of`, case scenes through `video_use` or `config/art-approvals.toml`.
3. Figure composer from SVG parts.
4. Themed screens: suspect cards from the pack figures, detective faces from the pack expressions, no drawn dog.
5. Import of Ghost Dog cases 1 and 2.

## Different from the approved plan

- The grey scene does not fill the opening or reveal screens. Those screens carry suspect cards, and the scene must not share a frame with colour figures. The scene shows in the puzzle side panel and on act dividers, as before.
- Suspect cards show head to chest, not head to waist. The faces were too small at waist height.
- A suspect whose name is not in the case is a warning, not an error.

## Open

- A full-screen scene beat in the opening or reveal needs a new screen. It is a Slice.
- Dog art waits for the factory.
