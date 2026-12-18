# Plan: HyperFrames scenes and drafts of Wintermere videos 1 to 3

Status: approved 2026-12-19. Size: Decision. Record: [ADR 0028](../decisions/0028-hyperframes-main-engine.md).

## Goal

Every moment scene and story screen moves with HyperFrames and GSAP. The owner gets drafts of Wintermere videos 1, 2 and 3.

## Owner answers (2026-12-19)

1. Thumbnail: the case collage, with the four case items added. It may go over 3 words.
2. Ace Attorney look inside the videos: yes, not too much.
3. Painted people in the plates are fine. The gold lettering on the piano stays.
4. HyperFrames is the main engine for all scenes.

## Steps

1. **Plates.** Resized to 1920 x 1080 and given licence entries. The owner approves batch `plates-001`.
2. **Moment scene.** A new page on HyperFrames. Eased pose changes, a camera move, light and props that react, dust and snow. Render it and compare frames with the Pillow pilot.
3. **Story screens, one kind at a time:** opening, case board, clue note, vote and hints, reveal steps, solution, outro, book mention and end screen, then the breaks that show no grid. A shared page plays a list of layers that Python makes with the same drawing code as now. So each screen keeps its facts, safe zone and badge.
4. **Ace Attorney touches** at the discovery, the vote and the reveal.
5. **For each video:** 3 titles and the collage thumbnail, then the full script. Each video has an opening scene (`wintermere_exterior`) and a discovery scene (great hall, dressing room, music room). No cold open. The acts structure stays.
6. **Script checks,** then a full draft of video 1, then 2, then 3, in the background. A failed video is recorded and the next one starts.

## Not doing

- Puzzle rounds: every frame with grid cells stays on Pillow.
- No new rig work, no new dependency, no network call from the app.
- No final render, release or upload. No change to `release` for the collage thumbnail: a script draws it.

## Tests

- Thorough: the layer list of each story screen (same texts as the Pillow screen, inside the safe zone, badge present) and the moment's frame data (eased poses, cue times).
- Light: each page fills without an unknown placeholder.
- The plate licence and approval gate stays as it is.
- Frames of each moved screen and each draft are looked at by eye.

## Done

`check.ps1` passes after the last edit. `/simplify` and `/code-review` ran. Each finished part is committed. Nothing is pushed.

## Known limits

- The rig cannot take real steps, turn, kneel, hold a prop or lip-sync.
- Known gaps that this plan does not fix: the opening card says "Auburn kneels" while the narrator says "I", the case note has no cover thumbnail, and the Banker is "broad" and "slim" in the case 2 prologue.
