# Killer's POV cold open ("the killer's last 40 seconds")

Status: approved 2026-12-10. Run A is built (2026-12-10) on mystery 3 (`case-005`), not `case-004`: the owner chose it because only the case 3 sheet is exported. Where this plan says `case-004`, Run A used `case-005`. On 2026-12-10, after viewing `cold-open-masked.mp4`, the owner approved the Run A look: criteria 11, 12, 13 and 15 (criterion 13 checked by the owner). Run B is built (2026-12-12, not committed): section 7 integrated into the planner, renderer, sound mix and release checks, and the ADR 0022 scene removed. A full `case-005` render with the POV segments is not yet verified. Size: Decision. Decision record: [ADR 0023](../decisions/0023-killer-pov-cold-open.md) (Accepted, with an "As built" section). Source: the owner's brief `video-factory-cold-open-prompt.md`, kept unchanged at the end of this file.

## Owner answers (2026-12-10)

| Question | Answer |
|---|---|
| Facts for the `case-004` test render | **Wait for the factory.** The owner has already given the factory its prompt. Do not write a scratch sheet and do not write a factory prompt. The factory project has `docs/briefs/cold-open-facts.md` and `docs/decisions/0043-cold-open-fact-sheet.md`. They were not read in this session. Read them first in the next session, so the parser matches the factory's real format and path |
| Art source | **Pack rigs plus code-drawn layers** (section 3) |
| Beat 3 | **Objects and shadow only.** No body on the floor. The victim shows only standing, as a backlit outline in beat 2. The rule "never shows a person harmed" stays |
| Animation | **GSAP 3.14.2, local and pinned** in `work/hf_cold` beside HyperFrames 0.10.30. Never from a CDN |

Defaults stated with the questions, not objected to: install the HyperFrames Claude Code plugin as the brief asks, text only (no voice), all sounds synthesized, `first_puzzle_deadline_s` 80 s, keep the flash and the board card with the beat-7 masked still.

**Resume:** confirm with the owner that these answers approve the plan (a Decision needs explicit approval). Read the factory's fact sheet ADR and brief, adjust section 1 and criteria 1 and 2 to its format, then build Run A.

**Factory state, read 2026-12-10 (second session):** ADR 0043 is accepted and built, but its changes are not committed. Section 1 and criteria 1 and 2 now follow its format. Only the case 1 sheet is filled, and it waits for the owner's review. The case 2 sheet (our `case-004`) is a blank prefill, and case 2 is a `fake_out` (the factory's rule: cases 2, 5, 8 and so on). No sheet is in the exported `video_pack/` yet. So Run A cannot render `case-004` until the factory fills, approves and exports the case 2 sheet.

It replaces the scene of [ADR 0022](../decisions/0022-silhouette-cold-open.md) (18 s, a head outline in lamplight). That scene moved only a flicker, a prop fall and a ring. The owner judged it a Ken Burns still. The new cold open is a 35 to 45 s HyperFrames animation in 7 beats from the point of view of a hidden figure, with on-screen inner monologue and no narrator.

## What the repository has today (read 2026-12-10)

| Need of the brief | What exists | Gap |
|---|---|---|
| Fact sheet `cold-open.md` from the factory | Nothing. `generate` writes its own `cases/<case_slug>/cold-open.md` (notes, ADR 0022) | The factory does not write the sheet. The name clashes with our notes file |
| Victim, time, motive moment, frame target, reactions, silhouette traits | Pack mystery 2 gives the victim as "the visiting lamp inspector", the place (Boat Shed), the item (Gutting Knife), the culprit (Weather Watcher), 5 suspects with head kit, body kit, age, feature, clothing | No time, no motive, no frame target, no reactions, no shared traits. These are new story facts. Only the factory may supply them (domain rule "No invented book facts") |
| A cut-out puppet with mouths and hands | Every suspect has a pack rig: `head`, `hair_back`, `torso`, arms, forearms, legs, hands `open`/`fist`/`point`, mouths `closed`/`open`/`wide`/`smile`/`sneer`/`frown`/`side`, eyes, brows, 9 expressions and 8 poses | No back view, no gloves, no victim rig. The rigs are front views only |
| Rooms and props | Pack case room and background PNG per mystery. Channel props drawn in code (`prop_shapes.py`, `case_art.py`) | No hallway, doorway, window or lamp art as separate layers |
| HyperFrames | 0.10.15 in `work/hf_char`, Node 22.22.3, Chrome headless shell, `HyperFramesRunner` with all opt-outs. Pages play numbers from Python on `hf-seek`, no GSAP | Newest HyperFrames is 0.10.30 (2026-12-10). GSAP is not installed |
| Sound | `make-sounds` synthesizes foley (`tick`, `chime`, `page`, `clock`, `thud`) with licence entries | No heartbeat, drone, creak, sting, blip or motif |
| Finale replay, board card, flash | Built for ADR 0022 (`cold_open_composer.py`, planner, `release` checks) | Replay is 6 s of one still, not the whole cold open |

Mystery 2 is spec `case-004`, folder `cases/ghost-dog-2-greyfinch-lighthouse/`.

## Proposed design

### 1. Facts: the factory's `cold-open.md`

Adjusted on 2026-12-10 to the factory's built format: its [ADR 0043](../../../20261117_Amazon_KDP/docs/decisions/0043-cold-open-fact-sheet.md) and plan `docs/briefs/cold-open-facts.md` (read in the factory project, not copied).

- The factory's `video-pack` copies an owner-approved sheet byte for byte to `out/<slug>/video_pack/case-<nnn>-cold-open.md`, beside the case's JSON. The pack JSON does not change and `format_version` stays 5. `import-book` copies the sheet to `input/books/<slug>/video_pack/`. It is untrusted input.
- **Format** (the factory's rules): one `FIELD: value` line per field, in this fixed order: `TYPE`, `VICTIM`, `LOCATION`, `TIME`, `WEAPON_OR_OBJECT`, `CULPRIT`, `POV_FIGURE`, `FRAME_TARGET`, `MOTIVE_MOMENT`, `REACTION_SHOCK`, `REACTION_CURSE`, `REACTION_PLAN`, `SUSPECT_SILHOUETTES`, then one `- <suspect>: <six parts>` line per suspect, `SHARED_TRAITS`, an optional `WARNING`, and `PLANTED_CLUE`. Blank lines are allowed. A value may end with ` (added)`: the parser strips it and keeps an `added` flag. A silhouette line has six comma-separated parts in this order: height, build, hair outline, hat, clothing shape, carried prop. `SHARED_TRAITS` is a comma list of parts of the `POV_FIGURE` line.
- **The parser rejects** (it never repairs): a missing, unknown, repeated, out-of-order or empty field; a line outside the format; 40 lines or more; a `TYPE` other than `culprit` or `fake_out`; a silhouette line that does not have six parts; silhouette lines that do not name each pack suspect exactly once; a `SHARED_TRAITS` entry that is not a part of the `POV_FIGURE` line in its own position.
- **Cross-checks against the pack:** `CULPRIT`, `LOCATION` and `WEAPON_OR_OBJECT` equal the pack solution's culprit, place and item. `POV_FIGURE` and `FRAME_TARGET` are pack suspects. `FRAME_TARGET` is neither the culprit nor the `POV_FIGURE`. For `culprit`, `POV_FIGURE` is the culprit. For `fake_out`, `POV_FIGURE` is not the culprit. No line holds a gendered pronoun.
- **`PLANTED_CLUE`** is `none` or free text. The code cannot check that it is a board clue (the factory says the same). The owner judges it when the sheet is approved in the factory. The parser checks only that it is present and not empty.
- The factory runs its own checks too (fake-out pick, clue places, production words). This parser repeats only the checks above, because the video must not trust a file it did not check.
- Our generated notes file is renamed `cases/<case_slug>/cold-open-notes.md`, so the factory's name stays free.
- No factory prompt is written: the factory already has its plan (owner, 2026-12-10). A missing sheet stops the `cold-open` command with a message that names the expected file and says to run the factory's `cold-open` and `video-pack` commands.

**Mask categories.** The six silhouette parts map to what the masked frames can show. Hat, hair outline and carried prop never show (darkness above the mouth line, no full figure, hands empty). Height never shows (no full-body outline). Build shows in beat 1 (the shoulder) and beats 5 to 7 (chest-up). Clothing shape shows in beats 5 to 7 (the top of the outfit). So the render needs the `POV_FIGURE`'s build part and clothing shape part in `SHARED_TRAITS`. Otherwise it stops before any frame and names the missing trait.

### 2. The render block in the episode spec

The spec's `cold_open` block is replaced (a spec of ADR 0022 is refused with a message that names the new keys). It holds what the video factory writes: the 5 to 7 monologue lines with their beats, the masked and unmasked layer list per beat, the puppet part picks per beat, motion notes and SFX cues. The parser keeps the ADR 0022 word checks (no name, no gendered pronoun, no violence word) and adds: 2 to 8 words per line, 5 to 7 lines, one line at most per beat.

### 3. Art: built from pack rigs and code-drawn layers

- **Puppet:** the `POV_FIGURE`'s pack rig. Mouth swaps map to the brief's shapes: neutral `mouth_closed`, gasp `mouth_open`, gritted teeth `mouth_sneer`, grin `mouth_smile`. Hands: open, fist, and "trembling" as motion on the open hand.
- **UNMASKED:** the rig in its colours.
- **MASKED:** the same rig in the same composition. Each part is filled near-black. A rim light in the case accent colour lights only the jaw edge, the mouth shape and the hands. A gradient of darkness covers everything above the mouth line. `hair_back`, `eyes_*`, `brows_*` and the hair inside `head` never show. A pure function lists every trait that a masked frame shows. Each trait must be in `SHARED_TRAITS`, or the render fails before any frame.
- **Beat 4 (standing over the body):** no full-body outline, because a body kit can be unique (mystery 2: the Weather Watcher's dress). It shows the hands at the frame edge and a blurred shadow with no readable outline.
- **Victim:** never a suspect's rig. Beat 2: a generic backlit outline in a bright doorway (a backlit person reads as a flat shape). Beat 3: no figure on the floor. The toppled object, the dropped item and a long shadow from off frame tell it. Owner question 3 covers this.
- **Rooms and props:** the pack's case room and background where they fit (beats 3 and 4), plus the channel's own layers drawn as SVG in code: hallway, door, window, lamp, curtains, rain, dust, film grain, vignette. They go through `case_files.py` into `cases/<case_slug>/art/` with `LICENCES.toml` entries, as the props do today.
- One model: every pose comes from the same rig, so the figure stays one character across shots.

### 4. Animation: one HyperFrames composition

- A new pinned install of HyperFrames 0.10.30 and GSAP 3.14.2 in `work/hf_cold` (Node 22.22.3 meets the 22.19 minimum). The character scenes stay on 0.10.15 in `work/hf_char` until checked on the new version. GSAP loads from the local `node_modules`, never from a CDN.
- `cold-open/index.html` with one sub-composition per beat (`data-composition-src`). `data-start` and `data-duration` place them. Paint order uses CSS `z-index`, because the docs say the render never reads `data-track-index`.
- One paused GSAP timeline per composition on `window.__timelines`. Easing `power2`/`power3`/`back.out`, linear only for shakes. No `Math.random`: particle positions come from Python with a seed.
- Per-case values (lines, colours, image paths, beat times) go in through `--variables-file`, declared in `data-composition-variables`. One template renders every case.
- Python keeps the maths that needs tests: beat times, line typing and reading times, heartbeat rate, the motion budget per beat, mask traits. The page reads these numbers. Motion curves live in GSAP.
- The renderer joins the MP4 like a character scene: ffmpeg re-encodes it to the Pillow clip format.

### 5. Sound

All synthesized by `make-sounds` (self-made, no outside file): drone bed, heartbeat (rate rises from beat 2 to beat 5), door creak, sting, thud plus a falling object, typewriter blip, sly motif, title sting. Levels in `config/audio.toml`. Text only, no whispered voice: Kokoro voices are gendered (brief: "otherwise, text only").

### 6. Timing

Beat lengths as in the brief, in a new `[cold_open]` table of `config/video.toml`: 0 2 s, 1 5.5 s, 2 5.5 s, 3 3.5 s, 4 4.5 s, 5 4 s, 6 4 s, 7 5.5 s, then 0.5 s of silence and the title sting. Total about 35 s plus the sting. `max_s = 45`. A line's minimum time on screen after typing is `1.2 + 0.06 × characters`, and a line that does not fit its beat is an error that names it.

### 7. The rest of the video (Run B)

- After the sting: Auburn's first line (written per case in the spec, checked by the detective bible), then promise, proof and plan.
- `first_puzzle_deadline_s` rises from 50 to 80 s (config).
- The flash at the middle puzzle and the board card keep, with the beat-7 masked still.
- The finale replays the whole cold open with the UNMASKED layers, same order and timing. A fake-out replay adds one caption that explains why the figure looked guilty, from the fact sheet.

## Two runs

- **Run A (this approval):** sections 1 to 6, a standalone render of `case-004`'s cold open (masked and unmasked), the contact sheet of 7 beats, and the QA checks on that render. Nothing changes in a full video. Stop for the owner.
- **Run B (after the owner approves the look):** section 7, the `release` checks and log columns, the notes files, and the removal of the ADR 0022 scene code.

## Files, by run

Run A:

- New: `application/cold_open_facts.py` (fact sheet parser), `domain/cold_open_mask.py` (trait check), `domain/cold_open_timeline.py` (beats, lines, heartbeat, motion budget), `infrastructure/cold_open_page.py` (writes the composition and the variables file), `infrastructure/cold_open_layers.py` (code-drawn SVG layers, masked and unmasked rig layers), `infrastructure/motion_check.py` (frame sampling and differences), the HTML templates under `src/kdp_longform/infrastructure/templates/cold_open/`.
- Changed: `domain/cold_open.py` (keeps the word checks, drops the 18 s beats in Run B), `domain/case_episode.py` and `application/case_spec.py` (new `cold_open` block), `domain/settings.py`, `infrastructure/config.py`, `config/video.toml`, `config/audio.toml`, `infrastructure/sound_maker.py`, `infrastructure/hyperframes_runner.py` (home folder per use, `--variables-file`, `--fps`), `application/import_book.py` (copy the fact sheet), `infrastructure/case_files.py`, `main.py` (a `cold-open` command: render alone, `--unmasked`, `--contact-sheet`).
- Documents: this plan, ADR 0023, `docs/plans/factory-cold-open-facts-prompt.md`, ARCHITECTURE (HyperFrames setup and the new segment), ROADMAP, REFERENCES [78]–[80], the domain rule text in `CLAUDE.md` after approval.
- Tests: the fact sheet parser (thorough), the spec block parser (thorough), mask traits, timeline maths, the variables file, the HyperFrames command line, the motion check maths.

Run B: `application/case_planner.py`, `application/cold_open_check.py`, `application/cold_open_notes.py`, `application/episode_outputs.py`, `application/fair_play_report.py`, `application/opening_check.py`, `application/packaging.py`, `infrastructure/segment_renderer.py`, `infrastructure/cold_open_composer.py` (removed or cut down to the flash and the board card), `infrastructure/release_runner.py`, `config/release.toml`, `config/detective-bible.md`.

## Acceptance criteria (Run A)

| # | Criterion | Check |
|---|---|---|
| 1 | The fact sheet parser accepts the factory's format (a copy of its case 1 sample as a test fixture, `(added)` stripped and flagged) and rejects: an unknown, repeated, out-of-order, empty or missing field; 40 lines or more; a bad `TYPE`; a silhouette line without six parts; a suspect missing or named twice; a `SHARED_TRAITS` entry not on the `POV_FIGURE` line; a name that is no suspect; `CULPRIT`, `LOCATION` or `WEAPON_OR_OBJECT` unlike the solution; `FRAME_TARGET` equal to the culprit or the `POV_FIGURE`; a `POV_FIGURE` that does not match `TYPE`; a gendered pronoun. `PLANTED_CLUE` is owner-judged | Parser tests |
| 2 | A missing fact sheet stops the `cold-open` command with a message that names the expected file and the factory's `cold-open` and `video-pack` commands | Test; run the command without the sheet |
| 3 | The spec block parser accepts a valid block and rejects: unknown keys, fewer than 5 or more than 7 lines, a line under 2 or over 8 words, a suspect name, a gendered pronoun, a violence word | Parser tests |
| 4 | The mask check fails when a masked frame would show a trait that is not in `SHARED_TRAITS` | Unit tests |
| 5 | Beat times follow config. The total is 35 to 45 s. Each line stays on screen at least `1.2 + 0.06 × characters` s after typing ends, and a line that does not fit names itself | Unit tests on the timing maths |
| 6 | `case-004` renders as a standalone 1920x1080, 30 fps MP4, masked, and a second one unmasked, with the same beat times | `ffprobe`; the frame counts match |
| 7 | Motion: frames sampled every 0.5 s differ beyond a camera move in every pair, except the planned 0.5 s stillness of beat 7 | `motion_check` on the render, with the numbers in the report |
| 8 | Beats 5, 6 and 7 share framing: the puppet's box is the same in all three | Unit test on the layout numbers; the contact sheet |
| 9 | The render is repeatable: two renders of the same inputs give the same frames | Frame hashes of two renders |
| 10 | A contact sheet shows a frame from the middle of each of the 7 beats, masked and unmasked | Opened and looked at by the agent |
| 11 | No puppet seams or floating limbs at 1080p | Agent looks at the mid-beat frames. **Owner judges too** |
| 12 | No gore, no person shown harmed, nothing graphic at thumbnail size | Agent looks. **Owner judges** |
| 13 | A reviewer shown the 7 masked frames and the suspect list cannot pick the culprit above chance | **Owner judges** (or a person the owner names). The agent records who checked |
| 14 | Every synthesized sound has its licence entry, and the mix plays each cue at its beat | `make-sounds` in a temp folder; a test on the cue list |
| 15 | The style looks like "the killer's last 40 seconds" and not a pan over stills | **Owner judges** |
| 16 | The gate passes | `.\check.ps1` |

## Risks

- The pack rigs are front views. "Over the shoulder" and "seen from behind" use cropping and darkness, not a back view. If that reads poorly, the factory must draw back-view parts (a pack change).
- Rigs were drawn for calm acting. A gasp or a grin from the existing mouth set may look mild. The owner judges.
- HyperFrames releases often (0.10.15 to 0.10.30 in 6 days). A pinned folder per use limits the damage.
- A 35 to 45 s cold open plus a 35 to 45 s replay adds about 60 s to each video against the ADR 0022 version.
- GSAP's licence does not name video (see ADR 0023).

## Source brief

The owner's brief, unchanged, is the attached file `video-factory-cold-open-prompt.md` of 2026-12-10. Its full text follows.

```text
/plan Rebuild the cold open for every Detective Auburn Curls video. The first version did not meet expectations. Plan the change before writing any code.

## Context
- Channel: Detective Auburn Curls. 20-25 minute murder mystery word search play-alongs built from KDP puzzle books. Viewers name the culprit in the comments before the reveal, so the culprit's identity must stay hidden until the finale.
- Detective Auburn: cartoon detective with auburn curly hair, glasses and a purple coat. Auburn does NOT appear in the cold open and enters right after it.
- The current cold open is a short silhouette crime scene (15-20 s, fake-out about 1 in 3, replayed at the finale). Replace it with the style below. Keep the fake-out rule and the finale replay.
- First, read this repo's pipeline (case pack format, image generation, renderer, TTS, captions, QA checks) and reuse what exists. Name every file you will change.
- The cold open must be ANIMATED with HyperFrames (HeyGen's open-source HTML-to-video framework, Apache 2.0, https://github.com/heygen-com/hyperframes). Subtle Ken Burns pans on flat stills are NOT acceptable. That is what the last version did wrong.
- Setup: install the HyperFrames Claude Code plugin (`claude plugin marketplace add heygen-com/hyperframes`, then `claude plugin install hyperframes@hyperframes`) or the skills (`npx skills add heygen-com/hyperframes`). Read its docs and skills before planning; do not guess the API. Check that Node.js 22.19+ and FFmpeg are installed. Use `npx hyperframes init`, `preview` and `render`. Check the current docs in case the commands have changed.

## The style we want: "the killer's last 40 seconds"
The reference is an inverted crime-story opening told from the culprit's point of view as a sequence of dramatic illustrated shots. We keep its shot list and beats but bring every shot to life with real animation. Take only the structure and beats. Use none of its characters, art, wording or music. Everything is drawn in our own cartoon world with each case's palette.

Beat structure (in this order):
1. FLASHBACK A (greyscale). Over the shoulder of the hidden culprit: from a hallway or doorway they watch {FRAME_TARGET}, an innocent suspect, leave {VICTIM}'s room. This sets up who will be blamed.
2. FLASHBACK B (greyscale). The culprit is caught in the act ({MOTIVE_MOMENT}, e.g. stealing, forging, a secret meeting). {VICTIM} stands in a bright, backlit doorway. We see the culprit's startled body language (hands freezing, papers dropping), not their face.
3. PRESENT, colour returns. {VICTIM} lies on the floor of {LOCATION}, shot from a tilted top-down angle. Cartoon-safe: no blood or wound. Use a toppled {WEAPON_OR_OBJECT}, a dropped item and a long shadow.
4. PRESENT, wide low angle. The culprit stands over the body, seen from behind or as a dark silhouette against the window or lamp. Gloved hands hang at their sides. This is the "what have I done" frame.
5. INNER STATE 1, black void. Chest-up portrait of the culprit on a pure black background: shock. Breathing hard.
6. INNER STATE 2, same framing, black void: cursing their luck. Jaw clenched, a fist.
7. INNER STATE 3, same framing, black void, slow push-in: a sly grin as they decide to frame {FRAME_TARGET}. This is the hook. Hard cut to black.

The black void triptych (beats 5-7) is the signature of the style. It shows three emotional turns in a row with the same pose and framing. Only the expression and lighting change, and it builds from panic to a cold plan.

## Keeping the culprit hidden (required)
- Never show the culprit's eyes, hair, clothing colour, height cue or any trait that only one suspect has. In beats 5-7, crop or shadow the face so only the mouth, jaw and hands read. Alternatively, use a full silhouette with a rim light, where the grin shows as a light shape. The emotion must read from mouth, hands, breath and lighting alone.
- Anything that is shown must be true in the solution. A detail that narrows the suspects (a glove type, a sound, a scent) is allowed only if the case pack marks it as a planted fair-play clue that is also listed on the case board.
- Render every culprit shot twice: MASKED (used in the cold open) and UNMASKED (the culprit's real face and costume, same composition). The finale replays the cold open with UNMASKED frames, so the payoff is "now you see who it was".
- Fake-out cases (about 1 in 3): the POV figure is a different suspect who finds the body and decides to hide something, such as taking a letter or wiping a glass. Beat 7 becomes "they'll blame me, unless..." The finale replay shows their real face and explains why they looked guilty. The case pack must state which kind of cold open each case uses.

## Words: inner monologue, not narration
- No narrator voice-over. The culprit's thoughts appear as on-screen text boxes (bottom third, dark translucent box with a thin border in the case's accent colour) and are typed letter by letter with a soft typewriter blip.
- Optional: a whispered, low-passed voice reading the same lines, only if the TTS can sound gender- and age-neutral. Otherwise, text only.
- 5-7 lines in total, with 2-8 words each. Use short broken thoughts with ellipses. Write them fresh for each case from its facts. Line pattern (examples to rewrite, not to copy):
  - Beat 1: "{FRAME_TARGET}... leaving at this hour?"
  - Beat 2: "No. Not now. Not you."
  - Beats 3-4: "I... didn't mean..."
  - Beat 5: "What do I do. What do I DO."
  - Beat 6: "Of all the nights..."
  - Beat 7: "Unless... they saw {FRAME_TARGET} first."
- Never say the culprit's name or a giveaway word. A gendered pronoun for the culprit is not allowed.

## Animation with HyperFrames
Build the cold open as one HyperFrames composition (`cold-open/index.html`) with one sub-composition or clip per beat. Use `data-start`, `data-duration` and `data-track-index` for timing, and a paused GSAP timeline registered on `window.__timelines` for all motion. Per-case values (names, lines, colours, image paths) come in through `data-composition-variables`, so one template renders every case. Render 1920x1080 at 30 fps to MP4 and drop it into the existing video assembly in place of the old cold open.

### Layered art (needed for real animation)
Do not generate a flat picture per shot. For each shot, produce separate transparent PNG layers so parts can move independently:
- Background (room), midground props (door, lamp, curtains, the toppled {WEAPON_OR_OBJECT}), the victim, and the culprit.
- The culprit is a cut-out puppet: body, head, separate arms/hands, and swappable mouth shapes (neutral, gasp, gritted teeth, grin). If an eye area is shown at all, it stays shadowed. Hands get open, clenched-fist and trembling poses.
- Particles and overlays as their own layers: dust motes in the window light, rain on glass if the case has weather, film grain, vignette.
- Keep one character model across all shots. Generate the base culprit once and derive every pose from it.

### Motion per beat (minimum bar; add more if it helps)
- Beat 0: the location card types in, and a faint heartbeat pulses the vignette.
- Beat 1 (greyscale): 3-layer parallax dolly down the hallway (foreground shoulder, corridor, distant door). The door swings shut behind {FRAME_TARGET}, who walks out of frame. The culprit's shoulder rises with breath.
- Beat 2 (greyscale): a light spill grows as the door opens. The culprit's hands freeze, then the stolen item slips and falls (with a little bounce and rotation). A quick snap zoom (about 15% in 6 frames) lands on the sting.
- Beat 3: a hard cut to colour with a 4-6 frame camera shake. The toppled object rolls to a stop. Curtains drift, and dust floats in the light shaft. The camera rotates slowly to a 2-3 degree dutch tilt.
- Beat 4: a slow crane-down over the culprit's silhouette. Their shadow stretches across the floor as a lamp swings. Gloved fingers twitch.
- Beats 5-7 (black void triptych): same framing for all three. Only the puppet animates.
  - 5 Shock: fast shallow breathing (shoulders up and down about 4 times a second), trembling hands, mouth in gasp shape, a faint sweat glint.
  - 6 Cursing luck: head turns away and back, the jaw clenches, a fist slams up into frame on the SFX hit, and breathing slows.
  - 7 Grin: stillness first (0.5 s), then the mouth swaps from neutral to grin in 3 steps. Rim light shifts to the case accent colour, the camera pushes in about 10% with ease-in, and there's a hard cut to black on the music hit.
- Transitions: use the HyperFrames catalog where it fits (for example `flash-through-white` between flashbacks and into beat 3). Use hard cuts between the triptych shots.
- Monologue text boxes are HTML elements in the composition, typed per character, synced to the blip SFX.

### Quality bar
- Every second of the cold open has visible motion beyond a camera pan. A frame held for more than 1 s with nothing moving fails QA.
- Use easing (power2/power3, back.out for small pops), not linear tweens, except for shakes.
- No puppet seams or floating limbs at 1080p. Check frame grabs at each beat's midpoint.
- Rendering is deterministic, so the same case pack always gives the same video.

## Sound
- Bed: low drone or room tone with a slow heartbeat that speeds up from beat 2 to beat 5.
- Hits: a door creak for beat 1, a sharp sting on "caught" (beat 2), a heavy thud plus a falling object on the colour cut (beat 3) and a music drop to near silence for beat 6.
- Beat 7: one low, sly musical motif under the grin, then a hard cut to 0.5 s of silence.
- Then the channel title sting and Auburn's first line, e.g. "Someone in {LOCATION} just tried to frame an innocent person. Let's catch them." After that, run the existing promise/proof/plan opening.
- Use only royalty-free or self-made music and SFX. Log each source in the case pack.

## Timing (target 35-40 s, hard max 45 s)
| Beat | Shot | Length |
|---|---|---|
| 0 | Black, heartbeat fades in, location card "{LOCATION} · {TIME}" in small type | 2 s |
| 1 | Flashback A | 5-6 s |
| 2 | Flashback B | 5-6 s |
| 3 | Body, colour returns | 3-4 s |
| 4 | Standing over body | 4-5 s |
| 5 | Void: shock | 4 s |
| 6 | Void: cursing luck | 4 s |
| 7 | Void: grin and plan | 5-6 s |
| - | Silence, then title sting into Auburn | 1-2 s |
Each text line stays on screen long enough to read twice: at least 1.2 s plus 0.06 s per character after typing ends.

## Content safety (ads)
Cartoon style only. No blood, wounds, weapons in use, or the moment of the attack. The death happens between beats 2 and 3, off screen. Nothing is graphic in the thumbnail-sized frames.

## Case pack additions
The facts come from each case's `cold-open.md`, which the separate book factory writes as a fact sheet with no visuals. Read it as the source of truth. Do not invent case facts, and stop with a clear error if a required field is missing. Its fields, with names used exactly as written here:
- `TYPE`: `culprit` or `fake_out`
- `VICTIM`, `LOCATION`, `TIME`, `WEAPON_OR_OBJECT`
- `CULPRIT`: used only for the UNMASKED finale frames and never shown in the cold open
- `POV_FIGURE`: who the cold open follows (the culprit, or the innocent suspect in a `fake_out`)
- `FRAME_TARGET`: the innocent suspect who gets blamed, seen in beat 1
- `MOTIVE_MOMENT`: what the victim caught the POV figure doing (beat 2)
- `REACTION_SHOCK`, `REACTION_CURSE`, `REACTION_PLAN`: the three inner states for beats 5-7, as facts
- `SUSPECT_SILHOUETTES`: each suspect's visible outline traits (height, build, hair shape, hat, coat, props), plus a `SHARED_TRAITS` line naming traits several suspects share
- `PLANTED_CLUE`: a fair-play detail shown in the cold open that is also on the case board, or `none`

The {PLACEHOLDERS} in this prompt are these fields. Mask the culprit using only traits listed in `SHARED_TRAITS`.

The video factory adds the rest to its own `cold_open` render block: the 5-7 monologue lines (written from the `REACTION_*` fields), per-beat layer prompts for MASKED and UNMASKED versions, the puppet parts list, per-beat motion notes, and SFX cues.

## QA checks to add
- Culprit is unidentifiable in every masked frame. A reviewer shown the 7 frames and the suspect list cannot pick the culprit above chance. Note who did the check.
- Every shown fact matches the solution, and no line contradicts the case board.
- Length is 35-45 s, and beats 5-7 share framing.
- Motion check: sample a frame every 0.5 s. Consecutive samples must differ beyond the camera move (puppet, particle or prop motion), except the planned 0.5 s stillness in beat 7.
- No gore. The audio sources are logged.
- The finale replay uses the UNMASKED frames in the same order and timing.

## Deliverables of the plan
1. Changes to the pipeline and pack schema, file by file.
2. The HyperFrames setup: install steps, the composition file layout, how variables feed in per case, and how the render joins the main video.
3. The layered art approach: how layers and puppet parts are generated and cut out consistently, including MASKED/UNMASKED pairs and the void triptych.
4. A test render of the cold open for one past case (case-004 Greyfinch Lighthouse) as a standalone MP4, plus a contact sheet of its 7 beats, for review before anything is rolled out.
```
