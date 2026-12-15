# Local image art tools (ADR 0023)

An outside tool for drawing art that is hard to write by hand: single objects, and drafts of a
whole cover front (ADR 0028). The app never imports or calls it. The image model draws a draft.
The cover gets only vector art, traced or redrawn from that draft.

## Install (once; not in git)

Everything heavy lives in `tools/comfy/`, which git ignores.

- ComfyUI 0.46.0, commit `7c78b5641ab2d6cb7f7766a183a8a43a59de0a8b`, in `tools/comfy/ComfyUI/`.
- A Python 3.12 venv in `tools/comfy/venv/`. Install PyTorch from the cu130 index with
  `--index-url`; `--extra-index-url` installed a CPU-only build.
- The three weight files below. **Take each from exactly this source**: copies elsewhere differ,
  and ComfyUI's own FLUX.2 klein tutorial links a different VAE from a repository tagged
  non-commercial. Check the hash with `Get-FileHash` before use.

| File (under `ComfyUI/models/`) | Hugging Face repository (licence tag Apache-2.0, 2026-11-28) | SHA-256 |
|---|---|---|
| `diffusion_models/flux-2-klein-4b-fp8.safetensors` | `black-forest-labs/FLUX.2-klein-4b-fp8` | `97ed34fe0567e436200f2faee3939b88f2b5d99f8af2a4dc16532c4245c0ccb6` |
| `vae/flux2-vae.safetensors` | `Comfy-Org/Flux-2-Klein-4B`, `split_files/vae/` | `868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3` |
| `text_encoders/qwen_3_4b.safetensors` | `Comfy-Org/z_image_turbo`, `split_files/text_encoders/` | `6c671498573ac2f7a5501502ccce8d2b08ea6ca2f661c458e708f36b36edfc5a` |

The 9B klein model is non-commercial: do not use it.

## Run

From the repository root, in one PowerShell window, start the server on this PC only, with its
internet access off:

```powershell
tools\comfy\venv\Scripts\python.exe tools\comfy\ComfyUI\main.py --listen 127.0.0.1 --port 8188 --offline
```

In another:

```powershell
uv run --no-project python tools/image_art/make_jobs.py <objects.toml> --style flat --first-seed 500 --to <jobs.json>
uv run --no-project python tools/image_art/generate.py <jobs.json>
uv run --no-project --with vtracer==0.6.15 --with pillow python tools/image_art/trace.py <out folder> <png>...
```

`make_jobs.py` reads one `name = "object description"` line per object, adds the style prompt (`flat`
or `grey`) and refuses to overwrite a jobs file. A jobs file is
`[{"name": "m_flat_seagull", "prompt": "...", "seed": 505, "width": 512,
"height": 512}]`. Each image is written to `tools/comfy/ComfyUI/output/` beside its workflow file.

Prompt shape that worked for one object: `Minimal flat vector illustration, shapes defined only by
solid colour blocks, absolutely no outlines, no line art, no strokes, no borders, no gradients, no
shading, no text, a single object: <object, its parts and colours>, centred on a plain solid bright
green background`.

## Whole-cover compositions (ADR 0028)

A composition is one draft of a whole cover front, for `template = "full"`.

```powershell
uv run --no-project python tools/image_art/make_jobs.py <briefs.toml> --style composition --colours "<palette in words>" --field "deep teal" --seeds 4 --first-seed 700 --to <jobs.json>
uv run --no-project python tools/image_art/generate.py <jobs.json>
uv run --no-project --with vtracer==0.6.15 --with pillow python tools/image_art/trace_scene.py --list <png>...
uv run --no-project --with vtracer==0.6.15 --with pillow python tools/image_art/trace_scene.py [--lift 60] <anchors.toml> <out folder> <png>
uv run --no-project python tools/image_art/redraw_keyhole.py <out folder>
```

- `trace_scene.py` snaps each pixel to a colour anchor from the draft's own TOML file and drops the field.
- `redraw_keyhole.py` is the hand redraw of the keyhole drafts, in three surrounds. The auto trace failed on them.
- `styles/` holds five starter designs: `keyhole-arch`, `keyhole-shape`, `keyhole-plate`, `manor` and `lantern`. Each has `design.toml`, `art.svg`, `LICENCES.toml` and its reference drafts. A starter has no likeness record, so the build refuses it until the owner signs the record in the book's own copy. The `cover-designer` skill gives the steps.

## Interior art, in greys (ADR 0024)

Add `--grey` to `trace.py` (before the output folder). Prompt as above with the tone words of the
`interior-palette` skill and no colour names. A story pack's objects go to
`puzzlebook/assets/interior_art/<pack id>/<tag>.svg`, each with a `model-traced` entry in that
folder's `LICENCES.toml` and its PNG in `reference/`. Trace candidates elsewhere first: the
`interior-art` skill gives the order (pick, stage with its `stage_art.py`, judge on real book pages,
approval, install, opt in).

## Files in this folder

| File | Job |
|---|---|
| `make_jobs.py` | jobs for single objects and cover compositions |
| `character_jobs.py` | jobs for character candidates and poses |
| `generate.py` | send a jobs file to the local server. A job may name `references` |
| `character_reference.py` | render our grey pose of a character into `ComfyUI/input` |
| `trace.py` | objects, to the colour palette or (`--grey`) the six greys |
| `trace_character.py` | character pictures, by colour anchors |
| `trace_case_scene.py` | whole case scenes, to the six greys |
| `trace_scene.py`, `redraw_keyhole.py` | cover compositions |
| `trace_background.py` | case backgrounds for the video pack, in colour, 16:9 |
| `draft_colours.py` | the main colours of a draft, to pick anchors from |
| `svg_render.py` | render SVGs to PNGs and run the art checks |
| `contact_sheet.py` | many images on one labelled sheet |
| `install_character.py` | write a new character folder from picked pictures |
| `split_rig.py` | cut a traced A-pose into rig parts, with shapely (ADR 0036) |
| `rig_sheet.py` | the rig review sheet: rest pose, joints turned, swap states |
| `pose_sheet.py` | every pose and expression of a posable rig, composed as `video-pack` does |
| `assemble_rig.py` | rebuild `character_full.svg` after a hand edit of a part |
| `kit_cuts.py` | a suspect figure's `cuts.toml` and `rig.toml` from landmark points |
| `draft_rig_licences.py` | a candidate rig's licence records, without the owner's signature |
| `kit_sheet.py` | every kit head on every body, and the sheet record the owner signs |
| `pose_scene.py` | a case scene composed from posed rigs, in greys |
| `pixels.py`, `greys.py`, `trace_flat.py`, `job_records.py` | shared parts |

The tests for the pure parts are in `tests/test_image_art_tools.py`. The tracers need `vtracer`, which the project does not depend on, so no test traces.

## A series character (ADR 0029)

A character is a folder in `puzzlebook/assets/characters/<id>/`. A redesign takes a new id: books built with the old character must keep building the same.

Write the trial criteria and the pose pass bar before the first image. Keep trial files in a scratch folder. A prompt holds subject and style words only.

1. **Candidates.** Write a brief with `kind = "candidates"` and a `[variants]` table. Each variant describes the whole figure.

   ```powershell
   uv run --no-project python tools/image_art/character_jobs.py <brief.toml> --name <id> --first-seed 3300 --to <jobs.json>
   uv run --no-project python tools/image_art/generate.py <jobs.json>
   uv run --no-project --with pillow python tools/image_art/contact_sheet.py <sheet.png> 4 400 <png>...
   ```

2. **Pick.** Look at every candidate. Pick one that keeps its features across the seeds of its prompt.
3. **Anchors.** Write a draft `character.toml`: `id`, `description` (one sentence, at most 200 characters), five `features`, `[grey_anchors]` and `[colour_anchors]`. Read colours with `draft_colours.py <png> [--box l t r b]`. Give white paper a light grey, or it vanishes on the page.
4. **Pose test.** Copy the picked PNG to `tools/comfy/ComfyUI/input/<name>.png`. Do not change it: the install compares it with the master. Write a brief with `kind = "poses"`, `reference`, `character` and `[poses]`. Make four seeds for each pose. A pose passes with 4 of 5 features and no broken body. The method passes with 5 of 6 poses. Do not lower the bar.
5. **Trace.**

   ```powershell
   uv run --no-project --with vtracer==0.6.15 --with pillow python tools/image_art/trace_character.py <draft.toml> colour <colour folder> <master png>
   uv run --no-project --with vtracer==0.6.15 --with pillow python tools/image_art/trace_character.py <draft.toml> grey <grey folder> <pose png>...
   uv run --with pymupdf python tools/image_art/svg_render.py --grey <png folder> <grey folder>\<name>.svg
   ```

6. **Install.**

   ```powershell
   uv run python tools/image_art/install_character.py <draft.toml> --jobs <candidates.json> <poses.json> --master <job> --colour-traced <colour folder> --grey-traced <grey folder> --pose p1=<job> --pose p2=<job>
   ```

7. **Likeness record.** The owner searches for look-alike characters and adds `[asset.likeness]` to the master's entry. An agent never writes or edits it.
8. **Check.** `uv run puzzlebook check-character --id <id>` must pass. A story pack names the character with `character = "<id>"`. A change of character is a new pack version.

## A character rig (ADR 0036)

The `interior-art` skill gives the order. Make one neutral front A-pose with `character_jobs.py` (a `poses` brief, the master as the reference), trace it with `trace_character.py ... colour`, then `uv run --no-project --with shapely python tools/image_art/split_rig.py <cuts.toml> <traced.svg> <rig folder>`. The rig folder holds `rig.toml` first. `rig_sheet.py` draws the review sheet and needs pymupdf and pillow. Flattening curves alone differs from the trace by about 0.09% of pixels, so a raster review of the full figure never reaches zero.

## Posed rigs and the suspect kit (ADR 0040)

A suspect figure is a neutral front A-pose on green, made with a `candidates` brief of `character_jobs.py`. Build it in a candidates folder, never in `puzzlebook/assets/`:

```powershell
uv run --no-project --with vtracer==0.6.15 --with pillow python tools/image_art/trace_character.py <anchors.toml> colour <trace folder> <png>
uv run python tools/image_art/kit_cuts.py <landmarks.toml> <kit folder>/<figure>
uv run --no-project --with shapely python tools/image_art/split_rig.py <kit folder>/<figure>/reference/cuts.toml <trace>.svg <kit folder>/<figure>
uv run python tools/image_art/draft_rig_licences.py <kit folder>/<figure> --jobs <jobs.json> --job <name>
uv run --with pymupdf --with pillow python tools/image_art/pose_sheet.py <kit folder>/<figure> <sheet.png>
uv run --with pymupdf --with pillow python tools/image_art/kit_sheet.py <kit folder>
```

Copy the traced picture to `<figure>/reference/rig-pose.png`. `<kit folder>/kit.toml` lists the figures, colour variants, skin and greys. The owner approves the sheets before install, and signs `[sheet.likeness]`. An agent never signs it.

A posed scene: `uv run python tools/image_art/pose_scene.py <scene.toml> <candidates>`, then the case scene steps below from the likeness check on. Use a candidates folder under `previews/`, because `sign_scene.py` refuses other folders in the repository. The tool reads only rigs and a kit that the owner has signed. `--trial` reads unsigned candidates (`--rigs`, `--kit`) for a look on a page. Never install a trial scene.

In a scene, a light skin on a light grey wall disappears. Give the wall white paper behind the figures.

## A companion dog rig and case backgrounds (ADR 0042)

**Dog rig.** Cut it from the companion's `master.svg` with `split_rig.py`, in a candidates folder. `rig.toml` has `kind = "dog"`, `palette` (the companion's colour anchors) and `master_sha256`. The rig folder holds its own `poses.toml`. Draft the records with `draft_rig_licences.py <rig folder> --from designs/<slug>/companion/LICENCES.toml`. The owner signs the full figure.

**Background.** The model edits the case scene draft: the reference is `interior/reference/scene-<n>.png`, the size is 1344 x 768, and the prompt names the same room with no people and no animals. Trace it with `trace_background.py`. The files go to `designs/<slug>/video/` after the owner approves them: `background-<n>.svg`, `reference/`, and an `[[asset]]` entry in `LICENCES.toml` with `video_use` and a part with `scope = "composition"`. The owner signs `[asset.likeness]`.

## A case scene (ADR 0029)

The `interior-art` skill gives the whole procedure, with the preview and approval steps. The image part is:

```powershell
uv run puzzlebook scene-jobs --book <slug> --first-seed 4100 --seeds 4 > <jobs.json>
uv run --with pymupdf python tools/image_art/character_reference.py --id <id>
uv run --no-project python tools/image_art/generate.py <jobs.json>
uv run --no-project --with vtracer==0.6.15 --with pillow --with numpy --with scikit-image==0.26.0 python tools/image_art/trace_case_scene.py puzzlebook/assets/characters/<id>/character.toml <out folder> <png>...
uv run --with pymupdf python tools/image_art/svg_render.py --grey <png folder> <out folder>\<name>.svg
uv run --with pymupdf python .claude/skills/interior-art/scripts/black_share.py <out folder>\*.svg
```

After staging, the scene needs a likeness record. Claude signs it with `sign_scene.py` after the check in the `interior-art` skill (ADR 0030), or the owner signs it by hand.

`scene-jobs` reads the saved descriptions. The app writes the prompt and calls no model. The reference pictures are our own art, from `character_reference.py`.

### With a book companion (ADR 0032)

A book on a pack with `[companion]` also needs `designs/<slug>/companion/`, with the owner's likeness record on its master. `scene-jobs` then names two reference pictures. Render both, and give the tracer the companion's spec:

```powershell
uv run --with pymupdf python tools/image_art/character_reference.py --id <character id>
uv run --with pymupdf python tools/image_art/character_reference.py --id <companion id> --book <slug>
uv run --no-project --with vtracer==0.6.15 --with pillow --with numpy --with scikit-image==0.26.0 python tools/image_art/trace_case_scene.py --companion designs/<slug>/companion/companion.toml puzzlebook/assets/characters/<character id>/character.toml <out folder> <png>...
```

The tracer reads the companion's colours first, with a colour floor of 24 and a reach of 28, so a pale animal does not trace as the wall. One scene with two references took about 125 s.

`trace_case_scene.py` first cuts the draft into regions of like colour and gives each region one grey (ADR 0033). Pixel by pixel, a flat wall that sits halfway between two greys traced as blobs of both. It keeps black for L* below 7. A colour that leaks from the character takes her grey. It traces at 4 times the draft size and drops only specks under 8. At 2 times, or with the object tracer's threshold, a face in a scene loses its eyes and mouth.

## Known faults of whole pictures

Look for each of these in every draft and every trace.

- A face or white paper merges into a white wall.
- Glasses go faint in profile.
- Colour leaks into a grey prompt.
- The model draws broken hands, sleeves or props.
- In no crouching pose did the character look through the magnifying glass at the floor.
- The model draws lines that imitate writing.
- Her hair traces in two greys with dark patches. Change that path to `#595959` in a copy.
- A scene object can look like an answer: torches came out shaped like lanterns.
- The model adds a flat square shape, like a notebook or pocket, at her hand or hip.
- A large pale area traces with ragged patches. A thin light edge can ring her figure.

## After tracing

Look at every object: the model has drawn a magnifier with two handles and a life ring with extra
rope. For interior art follow the `interior-art` skill. For a cover, follow the `cover-designer`
and `colour-palette` skills: copy the reference PNG to `designs/<slug>/reference/`, record an
`[[asset.part]]` in `LICENCES.toml`, and snap the colours.

## Measured (2026-11-28, GTX 1660 Ti 6 GB)

25 to 35 s per 512 px image, peak about 5.7 GB, no extra precision flags. `--offline` is the
documented flag in this ComfyUI commit; the spike did not run with it.
