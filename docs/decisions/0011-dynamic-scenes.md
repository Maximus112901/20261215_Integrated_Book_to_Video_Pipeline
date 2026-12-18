# ADR 0011: Dynamic scenes (moment scenes) in the video

- **Status:** Accepted (2026-12-15, owner, as written). The owner decided to build D1 to D3 with synthetic placeholder plates. D2 prepares the prompts and the batch only.
- **Size:** Decision. It adds a block to the episode spec and a new kind of art.

## Context

Today a story scene puts the rigs in a flat, single-view room and they stand there. YouTube's policy on repetitive content is the reason for a change. The owner defines a dynamic scene as an animated scene that can loop. It shows one phase or moment of the story, like a cutscene in a visual novel. It is not a template of rigs placed in a room with objects.

The rules that bind this design:

- The app makes no network call. The owner makes any outside art (ADR 0006).
- Gemini polish is for backgrounds only. It never sees a rig part, a case scene, a series character or a companion master.
- Rigs, rooms and art need a licence entry. A likeness record is the owner's.
- Episode specs are strict JSON. Unknown keys are refused. The owner approves each spec.
- No dead frames. The picture always has motion.

## Decision

1. **A moment is the unit.** A moment is one story beat (the discovery, the lights going out, the lineup glance). It has 1 to 4 shots. The clip is 3 to 12 seconds.
2. **A shot is a camera view of a plate.** A plate is a background picture of one room from one angle: `wide`, `medium`, `close`, `over_shoulder` or `top`. A room has several plates. A shot also has a camera path (push, pull, pan, tilt, drift, hold with shake), a duration and a transition to the next shot (cut, match cut, dissolve, flash).
3. **Actors are rigs posed by keyframes.** An actor takes a pose and an expression from the rig's existing lists, at times along the shot. The actor has a position, a scale and a facing on the plate. A figure may enter, turn, react and leave. It does not stand still for the whole shot. A silhouette actor is a flat shape and needs no rig.
4. **Props and effects are closed lists.** Props are the pack's item pictures. Effects are `dust`, `light_pool`, `flicker`, `rain`, `smoke`, `lamp_swing`, `shadow_cross` and `vignette`. Each effect has an intensity from a fixed range.
5. **A loop is declared, not guessed.** A moment may set `loop = true`. The render then checks that the first and last frames match within a small limit, and fails otherwise. A loop moment is used for waiting beats and for the thumbnail or short reuse.
6. **The spec block `moments`.** It is a list of moments, each with `id`, `beat` (an existing beat id of the case planner), `shots`, `actors`, `props`, `effects`, `loop` and `narration_line` ids. Unknown keys are refused. The owner approves it with the rest of the spec. A moment names no fact that is not in the pack. Answers stay on screen as the pack gives them.
7. **Plate art.** The owner makes plates with Gemini, from background-only prompts that the run prepares. Each plate needs a licence entry, `video_use = true`, and the owner's approval through `factory approve`. A plate holds no rig, no figure and no likeness. Characters come only from the existing signed rigs.
8. **Engine.** HyperFrames, as in the video's ADR 0007. No new dependency. GSAP timelines are produced from the validated spec by Python.
9. **Repetition guard.** The planner picks, for each episode, shots and plates that differ from the last episodes' moments. A moment pattern may not repeat the last episode's. The guard warns and does not block, as in Run E item 6.
10. **Config.** Shot lengths, camera limits, effect ranges and the loop limit live in `video/config/video.toml`.

## Build order (each run needs no stop except the gate)

- **D1: moments in the spec and the engine.** The validator, the camera and effect library, the keyframe actors, the loop check and the planner hook. It uses synthetic plates made in tests. Exit: a fixture episode renders a moment with a camera move, a posed actor and a verified loop.
- **D2: plate art (owner gate).** The run writes the Gemini background prompts for three rooms at four angles each, the approval batch and the exact commands. The owner makes the plates, adds the licence entries, and answers the batch question.
- **D3: first real episode.** The run places approved plates into the next case's moments, renders a draft and writes a review sheet. The owner judges the look.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: plates, posed rigs and camera in HyperFrames | Fits every current rule. No new dependency. | Characters are still rig art, not painted cutscene art. |
| Painted cutscene stills per moment, made in Gemini | Closest to a visual novel. | A rule bars Gemini from seeing rigs or characters, so likeness breaks. It changes ADR 0006 and needs its own Decision. |
| A video model for each moment | Rich motion. | An outside call and a new service. Not allowed in v1. |
| Camera moves on the existing single view only | No new art. | The owner's goal is varied viewpoints. |

## Acceptance criteria

1. A spec with a `moments` block is validated. Each bad key, unknown effect, missing plate, unknown pose and a fact outside the pack is refused, once each, by a test.
2. A fixture moment renders. The frames show a camera move and a pose change. A test checks that the frames are not identical.
3. A `loop` moment passes only when its first and last frames match.
4. The same spec gives the same frames, as the video's other renders do.
5. A plate with no licence entry or no approval is refused at render.
6. The repetition guard warns on a repeated shot pattern.
7. The gate passes.
8. **Owner to judge:** the first real episode's look (D3), and the plates (D2).

## Not covered

- Painted character cutscene art. It needs a rule change and its own Decision.
- Lip sync. The narrator is a TTS voice.
- No source says how much variation avoids a repetitive content flag. The owner's reading of YouTube's policy is the basis, and the agent has not checked it.

## As built (2026-12-16)

- Config is in `video/config/moments.toml`, not `video.toml`: a new section of `video.toml` would change every settings fixture. The rules and their loader are in `moment_files.py`.
- A loop moment has exactly one shot, and every effect repeats a whole number of times, so the last frame is the first.
- Plates are `assets/plates/<room>-<angle>.png`. A plate needs a licence entry with `video_use = true` and an approval of its exact bytes in the art approvals (`factory approve`, kind `art-approval`).
- Synthetic placeholder plates are drawn by code and name themselves in every frame.
- The shot-pattern check in the repetition guard compares angle and camera path, not the room.
- Not built: the planner hook that turns a moment into a segment of an episode, and a rig actor in the draft (the draft uses silhouette actors). A missing plate file is refused at render, not at parse.

## Added (2026-12-19): the planner hook and the detective actor

- A moment of beat `opening` or `discovery` is one segment of an acts video. Other beats, and specs without `structure: acts`, are refused.
- A moment's `narration_lines` are said over it. A line longer than its shots is refused. In an acts spec, `lines.discovery` is allowed when a moment says it.
- A `detective` actor is the book's cleared rig, drawn with `figure_composer.draw_figure`. A `silhouette` actor is unchanged.
- The moment frame carries the attribution badge on a panel.
- `generate --draft --placeholder-plates` draws the code-made plates. A final render refuses the flag.
- A plate name is `<room>-<angle>`. The room takes underscores, not hyphens: `great_hall-wide`.
