# Plan: the detective on the cold open engine

Status: approved 2026-12-10, not started. Size: Decision. Decision record: [ADR 0024](../decisions/0024-gsap-engine-for-detective-and-story-screens.md) (Accepted). Source: the owner's request of 2026-12-10, after viewing `case-005/cold-open/cold-open-masked.mp4`: "I like this animation engine, switch our detective and other elements in the video to use this as well."

## Owner answers (2026-12-10)

1. **Scope: the detective only.** The character scenes (welcome, solution, sign-off) and the clue scenes move. The other story screens and the puzzle rounds stay on Pillow. The former Run B is out of scope.
2. **Look: case colours, new motion.** Each case keeps its palette and lighting. The detective scenes gain the cold open's tools: camera pushes, light pools, dust, the typed text box and flash cuts. The noir look and rim light stay in the cold open only.
3. **Order:** the owner approved the cold open Run A look (criteria 11, 12, 13 and 15 of [killer-pov-cold-open](killer-pov-cold-open.md)). This plan is built first. Run B of the cold open plan follows.
4. **Old install:** remove `work/hf_char` (HyperFrames 0.10.15) once the character scenes pass on 0.10.30.

## Goal

The detective moves with the cold open's tools: GSAP easing, camera pushes, light pools, dust, a typed text box and flash cuts. Each case keeps its colours. All other screens and the puzzle rounds stay on Pillow.

## Steps (one run)

1. Move the cold open's shared parts (puppet drawing on `hf-seek`, camera, dust, light, text box, flash) into `infrastructure/templates/stage/`. The cold open template uses them, and its render must not change (frame hashes before and after).
2. Rebuild the character scene page (`character_page.py`) on `work/hf_cold` with a GSAP timeline. Python still computes the pose of every part.
3. Draw the clue scene in HyperFrames: the backdrop push, the detective, the clue's item card and the case note. `ClueSceneComposer` stays until the new scene passes.
4. Route both through `HyperFramesRunner` with the `work/hf_cold` home. Add `still --screen scene|clue` through HyperFrames.
5. Render `case-004` as a draft with the new scenes. The owner judges the look.
6. Remove `work/hf_char` from config and ARCHITECTURE 2.5 once criteria 1 to 9 pass.

**Not doing:** the other story screens (opening, roadmap, board, cards, hints, solution, lineup, ranks, book mention, end screen, outro, break games), the puzzle rounds, the quiz mode, the thumbnail (Pillow), a new character rig, new pack fields.

## Touches

`infrastructure/templates/` (new `stage/`, `scene/`, `clue/`), `infrastructure/character_page.py`, a new `infrastructure/clue_page.py`, `infrastructure/clue_scene_composer.py` (removed once the new scene passes), `infrastructure/hyperframes_runner.py`, `infrastructure/segment_renderer.py`, `infrastructure/scene_still.py`, `application/case_planner.py` (segment kinds only, no rule changes), `domain/` (a pure module that turns a screen timeline into page data), `config/video.toml` (`[character] hyperframes_home`), `main.py`, ARCHITECTURE §2 and 2.5, ADR 0007 and 0011 notes.

## Tests

- Thorough: the page-data export (every value the page plays comes from it): the text boxes inside the safe zone, seeds, cue times against the screen timeline, and the frame-to-time mapping.
- Light: one smoke test per template that it fills without unknown placeholders. The licence gate refuses a font or rig file with no entry.
- None: animation curves and layout inside the page. Those are checked by eye and by the motion check.
- No full render in the default test run.

## Acceptance criteria

1. The cold open render is unchanged after the shared library moves out. Check: frame hashes of the `qa` render before and after.
2. Character scenes render on HyperFrames 0.10.30 with a GSAP timeline. Check: `clip --screen scene`, ffprobe shows 1920x1080, 30 fps, h264, yuv420p, bt709.
3. Clue scenes render on HyperFrames. Check: `still --screen clue` and `clip --screen clue`.
4. HyperFrames clips join Pillow clips with `concat -c copy`, with a colour step of 2 of 255 or less. Check: join a scene with a round, measure the backdrop.
5. Two renders of the same scene give the same frames. Check: frame hashes. If they differ, record it, as ADR 0007 rule 5 says.
6. No dead frames. Check: the cold open motion check (`qa` look) on each new scene, 0 failing pairs.
7. All text and the badge stay inside the safe zone. Check: a test over the boxes in the page data, and one still per scene by eye.
8. The licence gate holds. Check: tests that a font or rig file with no entry stops the render. No CDN or remote URL in any template (a test greps the templates).
9. No network. Check: socket polling during one render shows nothing beyond loopback. The offline render stays for the owner.
10. Render time of a HyperFrames scene is at most 3 times its length with 4 workers (the ADR 0011 limit). Check: timed `clip` runs. Report the full draft render time beside the last Pillow draft time.
11. `work/hf_char` is gone from config and ARCHITECTURE 2.5, and no code refers to HyperFrames 0.10.15. Check: grep.
12. The gate passes. Check: `.\check.ps1`.
13. **Owner judges:** the detective's look and motion in the `case-004` draft, beside the Pillow screens that stay.
14. **Owner, later:** the offline render.

## Risks

- Render time grows: every clue scene is now a HyperFrames segment. Criterion 10 measures it.
- GSAP now draws every detective scene, not only the cold open. Its licence does not name rendered video (ADR 0023, [79]).
- The character scenes have not run on 0.10.30.
- The text box in HTML can break lines differently from Pillow. A long pack line can overflow. The page shrinks the font to fit its box, down to a floor in config, and the render fails below the floor.
