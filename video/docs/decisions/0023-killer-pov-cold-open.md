# ADR 0023: The cold open is a 35 to 45 s HyperFrames animation from the hidden figure's point of view

- **Status:** Accepted (2026-12-10). The owner approved the [plan](../plans/killer-pov-cold-open.md) on 2026-12-10, before any code. Earlier that day the owner chose: wait for the factory's fact sheet, pack rigs plus code-drawn art, objects and shadow only in beat 3, and local pinned GSAP. These match decisions 1, 3, 5 and 6 below. Run A is built (see [As built](#as-built-run-a-2026-12-10)).
- **Size:** Decision (see `CLAUDE.md`). It supersedes the scene of ADR 0022 and changes the domain rule "No invented book facts". It adds an input file from the factory, a GSAP dependency and a second HyperFrames install.

## Context

The owner judged the ADR 0022 cold open a pan over stills. The new brief asks for 7 animated beats from the hidden figure's point of view: two greyscale flashbacks, the body in colour, the figure standing over it, and three portraits on black (shock, cursing, a grin). Thoughts show as typed text. The finale replays it unmasked.

What stands in the way:

- **Facts.** The brief needs a victim, a time, a motive moment, a frame target, three reactions and silhouette traits. The packs hold none of these except the victim as a role ("the visiting lamp inspector"). The brief says the factory writes them in `cold-open.md`. It does not today.
- **Art.** This project has no image model and makes no network call. The packs give each suspect a front-view rig with mouth and hand swaps, a case room and a background. They give no back view, no victim and no hallway.
- **Hiding the culprit.** A full outline of a rig can name the culprit. In mystery 2 the culprit is the only suspect with body kit `kit-b` (a dress).
- **ADR 0022's rule** "never shows a person harmed". The brief's beat 3 shows the victim on the floor.
- **GSAP.** ADR 0007 and ADR 0011 avoided GSAP because its licence does not name video. The brief asks for GSAP timelines.

## Decision

1. **Facts come only from the factory's sheet.** `video_pack/case-<nnn>-cold-open.md`, copied by `import-book`, parsed strictly in the format of the factory's ADR 0043 (fixed field order, six-part silhouette lines, ` (added)` flags) and cross-checked against the pack. `PLANTED_CLUE` is free text that the owner judges, because no code can check it. A missing sheet or field stops the render with an error. Our generated notes become `cold-open-notes.md`.
2. **New text lives in the spec's `cold_open` block:** 5 to 7 monologue lines of 2 to 8 words, the first line of the detective after the sting, layer and puppet picks, SFX cues. The ADR 0022 word checks stay.
3. **Art is built, not generated.** The puppet is the `POV_FIGURE`'s pack rig. Rooms come from the pack where they fit. Hallways, doors, windows, lamps, curtains and particles are the channel's own SVG drawn by code, with `LICENCES.toml` entries.
4. **Masking is a checked rule.** A masked frame draws the rig near-black with a rim light on the jaw, the mouth and the hands. Hair, eyes and brows never show. A pure function lists the traits that each masked frame shows. Every trait must be in `SHARED_TRAITS`, or the render stops. No full-body outline shows in a masked frame.
5. **No person is shown harmed.** The victim shows only as a generic backlit outline standing in a doorway (beat 2). After the cut to colour, objects and a long shadow tell what happened. The amended domain rule text is below.
6. **Engine.** A second pinned install, `work/hf_cold`: HyperFrames 0.10.30 [78] and GSAP 3.14.2 [79], loaded from local files. One composition with one sub-composition per beat, a paused GSAP timeline per composition on `window.__timelines`, per-case values through `--variables-file`. Python keeps the tested maths (beats, reading time, heartbeat, mask traits, particle seeds). The character scenes stay on 0.10.15.
7. **Sound is synthesized** by `make-sounds`. No voice in the cold open.
8. **Timing in config:** beat lengths from the brief, `max_s = 45`, `first_puzzle_deadline_s` 80 s for a spec with a cold open.
9. **Fake-outs** come in through `TYPE: fake_out`. The finale replay adds the explanation from the sheet.

**Domain rule wording, proposed.** Replace the ADR 0022 sentence in "No invented book facts" with:

> A cold open ([ADR 0023](docs/decisions/0023-killer-pov-cold-open.md)) takes its facts only from the factory's `cold-open.md` for that case. It shows the pack's rooms and rigs and the channel's own code-drawn art. A masked frame shows only traits listed in `SHARED_TRAITS`. Its words live in the spec's `cold_open` block. It never shows a person harmed: the victim appears only standing, and afterwards only objects and shadows show what happened.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: pack rigs plus code-drawn layers | No new art source. Licences already cleared. The rig is one model across shots | Front views only. Mouths drawn for calm acting may read mild |
| Factory makes AI layered PNGs per shot (masked and unmasked) | Richer art, closer to the brief's "layer prompts" | A pack format change. Many assets per case. A round trip with the factory per case |
| Keep the page of numbers, no GSAP (ADR 0011) | No licence question. Already built | The owner asked for GSAP timelines. Writing easing and sub-timelines by hand is slower |
| GSAP from a CDN | The docs' example | A network call during render. Breaks "No network calls by the app" |
| Upgrade `work/hf_char` to 0.10.30 | One install | The character scenes were tested on 0.10.15 only |
| A victim figure on the floor | Closer to the brief | Breaks "never shows a person harmed". YouTube gives no ads for an implied moment of death [77]. No victim rig exists |

## What the sources do not establish

- GSAP's standard licence [79] covers commercial use and bars only tools that let people build animations without code in competition with Webflow. It does not mention video. HyperFrames has a browser keyframe editor. Whether rendering our own code-written compositions is a permitted use is our reading, not GSAP's statement. GSAP invites questions by contact.
- The HyperFrames CLI page [80] was read verbatim only in its first part. The flags `--variables-file`, `--workers` and `--fps` come from a summary of the rest. The build checks them against `--help` of the pinned version before use.
- The docs say a deterministic render needs `--docker` [80]. The ADR 0011 spike got 240 identical frames of 240 without Docker. Determinism is checked by frame hashes, not assumed.
- Whether `npx hyperframes add` downloads catalog items is not stated. Transitions are written in the composition with GSAP, not added from the catalog, unless the build shows `add` works offline.
- No source supports 35 to 45 s, the 80 s deadline or the triptych. They come from the owner's brief.

## Consequences

- Every filmed case needs a factory sheet before its video. Cases without one cannot have a cold open.
- About 60 s more per video (a longer cold open and a full replay).
- Two HyperFrames versions to keep. Retire 0.10.15 once the character scenes pass on the new one.
- The ADR 0022 scene code is removed in Run B.
- Revisit if the owner judges the rig puppets too mild: then ask the factory for back views and stronger mouths, a pack change.

## As built (Run A, 2026-12-10)

Run A renders a cold open alone, with the `cold-open` command. No full video uses it yet. Differences from the plan, and defaults chosen during the build:

- **Test case.** The owner chose mystery 3 (`case-005`, Larchmoor Mountain Inn), not `case-004`, because the factory exported only the case 3 sheet. `video_mysteries` for the book is now `[1, 2, 3]`.
- **Names.** The spec block is `pov_cold_open`. The config tables are `[pov_cold_open]` in `config/video.toml` and `[cold_open_mix]` in `config/audio.toml`. A spec has this block or the ADR 0022 `cold_open` block, never both. Run B may rename or merge them.
- **Spec block.** It holds only the typed lines (beats 1 to 7, at most one each) and the detective's first line. Layers, puppet poses and sounds come from the template and config, not from the spec.
- **Composition.** One `index.html` with seven beat groups and one paused GSAP timeline, not sub-compositions. HyperFrames passes CLI variables only to the top-level composition. The variables carry only the look (`masked`, `unmasked`) and the `qa` switch. A per-case `case.js` carries seeded data.
- **Puppet.** Python computes each part's matrix per frame. The page draws them on `hf-seek`, as the character scenes do.
- **Art.** The code-drawn art (hallway, doors, night room, props, shadows) is inline SVG in the template, the channel's own work. It has no separate files and so no licence entries. The victim and shadows are generic shapes, not rigs.
- **Beat choices for case 3.** Beat 1 shows the porter walking the hall (the sheet's `REACTION_PLAN`), not leaving the victim's room. Nothing drops in beat 2, because the sheet names no stolen item. Beat 3 shows a toppled wine bottle and the planted candle stub, not the weapon, for spoiler and ad safety.
- **Beat 4, revised 2026-12-10 after owner review.** Masked, a grey rim copy lights each sleeve, as in beats 5 to 7. Beat 4 therefore shows "clothing shape" in `MASKED_SHOWS`, so `check_mask` guards it. The right hand grips a candle, from the sheet's `REACTION_SHOCK` ("a candle shaking in one hand"). It is the owner's choice, and the knife stays out. The rig's fist is used where the rig has one. The candle trembles and flickers on seeded data. The floor shadow is now the figure's own: legs, torso and a plain round head, thrown forward by the candle and blurred so it shows no trait. The spec adds the beat 4 line "What have I done?" (7 lines in all).
- **Location card.** It shows the room's name, as the brief asks. This spoils the place before the puzzles. The owner judges it.
- **Test fixture.** The parser tests use a synthetic sheet in the factory's format, with invented names, not a copy of a real sheet. The project's test rule allows no real data.
- **Voice and plugin.** Text only, no voice. The HyperFrames Claude Code plugin was not installed. The agent read the docs shipped in the npm package.

## As built (Run B, 2026-12-12)

Run B puts the cold open into the full video and removes the ADR 0022 scene (§7 of the plan):

- **Planner.** A spec with a `pov_cold_open` block needs its fact sheet, passed to the planner as `pov_facts` (read beside the pack, checked with `check_mask`). The masked open is the first segment, uncut; the beat-7 still is pinned on every case board and flashed ("Remember this?") after the middle puzzle's board; the whole cold open replays unmasked before the solution. The spec's `detective_line` is spoken first on the roadmap, then the welcome and the promise; puzzle 1 starts by `first_puzzle_deadline_s = 80`.
- **Still.** `generate` renders the masked project once and saves beat 7's middle frame to `cache/cold_open/<slug>/<episode>-beat7.png`. The flash, a fake-out's caption screen and every board card draw that one picture.
- **Fake-out caption.** After an unmasked fake-out replay, one caption screen (`[pov_cold_open] caption_s`) shows the sheet's `MOTIVE_MOMENT`: why the figure looked guilty.
- **Sound.** The cold open's pre-mixed track (Run A's `mix_cold_open`) is placed at the masked and unmasked segments by the sound mix, with the bed and room tone muted beneath. It is regenerated into `cache/cold_open/` on each `generate`.
- **Checks and logs.** `rounds.json` carries `cold_open` entries (mode, kind, `fits`, shared traits; never the figure's name) and a `cold_open_caption` entry. `release` FAILs on a mistimed or unfair mask, a violence word, a missing board card/flash/replay/caption, or a late puzzle 1. The release log's `silhouette_detail` column is now `cold_open_kind`; an ADR 0022-named header still parses.
- **Removed.** `[cold_open]` config, the `cold_open` spec block (refused with a message naming the change), `ColdOpenChoice`/`ColdOpenPlan`, the Pillow scene composer, the per-suspect head outlines and `head_shapes`. `domain/cold_open.py` keeps only the shared word checks. The `thud` foley sound stays (no planner emits it now).
- **Not verified by a full render:** a complete `case-005` video with the POV segments. The planner, round list, checks and audio spans are unit-tested; the HyperFrames segment rendering reuses Run A's verified project writer unchanged.

## As built amendment (2026-12-12, owner request)

Beat 1 foreground now carries a generic oblong head (near-black in the masked look, a plain skin fill in the unmasked colour look, per the owner's hand-placed `update_svgs.py`), sized from torso width via `[pov_cold_open]` config (`head_width_frac`, `head_aspect`, `head_overlap_frac`); masked traits unchanged (`build` only). The oblong is a vertical ellipse, not the rig's real head: no hair, hat, or head-size trait leaks. The existing `<img id="shoulder">` / `#shoulderC` placement, `blur(5px)` filter, and breath tween apply to the head automatically so it breathes with the torso.

## References

[77], [78], [79], [80] in `docs/REFERENCES.md`.
