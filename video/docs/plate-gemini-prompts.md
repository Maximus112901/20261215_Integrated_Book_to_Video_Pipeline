# Plate prompts for Gemini (ADR 0011, D2)

Written 2026-12-16. The owner makes the plates. The app makes no call (ADR 0006). A plate is a
background picture of one room from one angle. It holds no figure, no rig and no likeness.

## Rules for every plate

- Make a background only. Show no person, no hand, no face, no animal and no silhouette.
- Make no text, no sign, no logo and no brand mark.
- Use the 16:9 ratio. Save as PNG at 1920 x 1080.
- Keep the horizon low enough that a figure 55 percent of the frame height can stand on the floor.
- Keep the same palette, light and furniture style in all four angles of one room.
- Do not give Gemini a rig part, a case scene, a series character or a companion master.

## Prompt template

Replace `<room>`, `<angle text>` and `<detail>`.

> A background plate of <room> on a 1930s cruise ship, seen from <angle text>. Flat storybook
> illustration, soft warm light, muted colours, clear floor area in the lower third. <detail>.
> No people, no figures, no text, no logos. Wide 16:9 frame.

## Rooms and angles

| Plate file | Room | Angle text | Detail |
|---|---|---|---|
| galley-wide | the ship's galley | a wide view from the doorway | steel counters, hanging pots, one lamp |
| galley-medium | the ship's galley | a medium view of the main counter | tray of cups on the counter |
| galley-close | the ship's galley | a close view of the counter top | blurred pots behind |
| galley-over_shoulder | the ship's galley | a view past a doorframe edge into the room | the frame edge blurred in front |
| library-wide | the ship's library | a wide view from the door | shelves, reading lamp, armchair |
| library-medium | the ship's library | a medium view of the reading table | lamp on the table |
| library-close | the ship's library | a close view of the shelf spines | book spines only |
| library-over_shoulder | the ship's library | a view past a chair back into the room | chair edge blurred in front |
| deck-wide | the promenade deck at night | a wide view along the rail | lamps, rail, dark sea |
| deck-medium | the promenade deck at night | a medium view of two deck chairs | one lamp |
| deck-close | the promenade deck at night | a close view of the rail and a lamp | dark sea behind |
| deck-over_shoulder | the promenade deck at night | a view past a funnel edge along the deck | the funnel edge blurred in front |

Rooms follow the case. Rename the rooms to the places of the next case when its pack is known.

## After the owner makes the plates

1. Save each PNG as `assets/plates/<plate file>.png`.
2. Add one entry per file to `assets/plates/LICENCES.toml` after reading Gemini's terms page.
   Keys: `path`, `licence`, `source`, `commercial_use`, `video_use`, `accessed`. Set
   `commercial_use` and `video_use` to `true` only if the terms allow it.
3. Check each picture shows no person or text.
4. Propose the approval batch from the repository root, then answer its question:

```powershell
uv run factory approve propose-batch --id plates-001 `
  --item art-approval=assets/plates/galley-wide.png `
  --item art-approval=assets/plates/galley-medium.png `
  --item art-approval=assets/plates/galley-close.png `
  --item art-approval=assets/plates/galley-over_shoulder.png `
  --item art-approval=assets/plates/library-wide.png `
  --item art-approval=assets/plates/library-medium.png `
  --item art-approval=assets/plates/library-close.png `
  --item art-approval=assets/plates/library-over_shoulder.png `
  --item art-approval=assets/plates/deck-wide.png `
  --item art-approval=assets/plates/deck-medium.png `
  --item art-approval=assets/plates/deck-close.png `
  --item art-approval=assets/plates/deck-over_shoulder.png
```

5. When the answer is Approve, run `uv run factory approve apply` for batch `plates-001`.

## Plate swap run

Run after step 5. The swap changes `video/scripts/moment_draft.py` from `PlaceholderPlates` to
`LicensedPlates(root, load_art_approvals(...))`, then renders again.

```powershell
Set-Location video
uv run python scripts/moment_draft.py
```

A plate with no licence entry, `video_use` false, or no approval for its exact bytes stops the
render with a message that names the plate.
