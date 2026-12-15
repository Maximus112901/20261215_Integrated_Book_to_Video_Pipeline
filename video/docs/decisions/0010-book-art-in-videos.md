# ADR 0010: Book art appears in the videos and moves

- **Status:** Accepted (2026-12-06). The owner approved the plan and the `pymupdf` dependency on that date. Phases A, B and C are built (ART-A, ART-B, ART-C). Phase D is not.
- **Size:** Decision (see `CLAUDE.md`). It adds a dependency (PyMuPDF), adds a licence reader, and later adds HyperFrames character segments (ADR 0007).

## Context

The pack carries art: `cover_pdf`, `cover_art` and `case_art[]` (ADR 0002). No video draws it today. The art files are flat, path-only SVG files from the factory. The largest scene file is about 640 KB. They hold no layers and no character parts.

The owner wants the art in the video and animated. The channel research (Quiz Dino deep dive, 2026-12-05) says the format is a detective identity, a case file look and play-along rounds. It also says to promote the book near the middle and at the end.

## Decision

1. **Rasteriser.** Add PyMuPDF [1]. It rasterises SVG and PDF once. The port `ArtRasteriser` lives in `application/`. The adapter lives in `infrastructure/`. The result goes to `cache/raster/<sha256>_<w>x<h>.png`. ADR 0001 already chose PyMuPDF. Its SVG fidelity is not yet tested. The first task of phase A is to test it against the factory scenes. If it fails, use the fallback in ADR 0001.
2. **Art licence gate.** A new reader, `ArtLicences`, reads the factory's `LICENCES.toml` (`[[asset]]`, `file`, `licence`, `commercial_use`). It matches an entry by path and by the sha256 in the pack. It refuses the render when:
   - the entry is missing,
   - `commercial_use` is not true,
   - the hash differs,
   - a likeness block exists and its `result` is not `unlike`,
   - `cover_pdf.licence` is null.
   The existing `LicensedFolder` is not reused. Its keys differ from the factory format.
3. **Art is on by default.** The owner chose this on 2026-12-06. The licence gate stays on. A book with no cover licence gets the text badge only.
4. **Motion.** Phase B uses Pillow: a rectangular camera box, a keyframe track as a pure function of time, a Ken Burns push, a cover badge and a book mention segment. Phase C ties art pulses to found words. Phase C also adds item cards to the case board (owner, 2026-12-06):
   - Each of the mystery's `items` gets one card: a silhouette drawn from its `item_tag` and the item name from the pack. Code draws the tag icons, and each icon has a licence entry as own work.
   - A card is crossed out only on a `not_weapon` fact, the same way names are crossed out (ADR 0009 rule 8). A `not_carried` fact adds a note.
   - A card whose name is a puzzle's `missing_word` stays dark or pixelated until that round, then sharpens.
   - The cards appear on the board screen, between rounds and at the reveal. They are not shown during the solve, when the panel shows only the clue.
   - No card hints at the real weapon. That would be a clue the book does not state, and it needs a new Decision.
   Phase D adds rigged characters with HyperFrames after the factory exports layered parts. Phase D needs its own contract change (ADR 0002 update).
5. **Config.** All art values go in `config/video.toml` `[art]`.

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: PyMuPDF with a raster cache | One library for SVG and PDF; ADR 0001 already named it | AGPL (accepted for local unshared use, RISKS.md); fidelity untested |
| cairosvg or resvg | Other licences | Cairo DLL on Windows (cairosvg); a second tool for PDF |
| Render SVG in the HyperFrames browser | No new Python dependency | Slower; the Pillow screens would need the browser |
| Cut the flat SVG into fake character parts | No factory work | The result looks wrong and breaks the no-invented-art spirit of the pack rules |

## Fidelity result (phase A, 2026-12-06)

PyMuPDF 2.2 rasterised one scene SVG and the cover PDF of each real book. Times at the sizes shown, on this PC: ghost dog scene 1 (3072 x 2304 pt) at 1920 x 1440 in 0.27 s, 174 KB PNG; ghost dog cover (900 x 666 pt) at 450 x 333 in 0.04 s; historical case 1 (1024 x 1024 pt) at 1920 x 1920 in 0.15 s, 83 KB; historical cover in 0.02 s. The PNG files were opened and compared with the intended look. The scene shapes, grey levels, the curtain folds, the glasses and the dog's collar and tag are all present. No path is missing and there are no black boxes. The cover text is sharp and its colours match. **PyMuPDF passes, so the ADR 0001 fallback was not needed.** Not tested: other SVG files than the first of each book (the six scenes of each book render in the frames checked), and any SVG feature the factory has not used yet.

Two facts the plan did not state:

- The historical case art is square (1024 x 1024), the ghost dog art is 4:3. `clamp_rect` therefore takes any picture shape and any frame shape.
- A cover PDF is a wrap-around: back, spine and front. The pack gives no trim size, so the front panel is the right part with `cover_front_aspect` (0.662, from a 6x9 trim with bleed) times the page height. This is a config value.

## Choices made while building

- **Cover clearance.** The factory's record for a cover (`designs/<slug>/LICENCES.toml`) lists the art printed on the PDF (`art.svg`), not the PDF. Read strictly, the PDF has no entry and the gate would refuse every cover. So a cover with no entry of its own is cleared by a valid entry for the pack's `cover_art` in the same record. The PDF's own bytes are still checked against the pack hash. **The owner should confirm this reading.** If an entry for the PDF itself exists, it is checked strictly instead. A stricter rule is a one-line change in `ArtLicences.check_cover`.
- **Scene and cover failures differ.** A scene that fails the gate stops the render (the gate refuses). A cover that fails or has no record is left out with a warning, because the owner decided that a book with no valid cover licence gets the text badge only.
- **Book mention and end screen exist only with a cleared cover.** They have no narration, because narration is new text that needs an approved spec line.
- **Scene choice.** A case file video draws the scene with the index of its mystery (mystery 1: first `case_art`). A quiz video draws the scene of the act. Scenes repeat when there are fewer than asked for.
- **The cover thumbnail does not sit inside `bottom_right_box`.** That box is a keep-clear corner for YouTube's player controls. The thumbnail sits in the badge at the left of its box, clear of the corner.
- **Full-bleed art is exempt from the box check.** The hook backdrop fills the stage under a scrim. Every foreground art layer (vignette, strip, thumbnail, cover, slots) has a layout box in the safe-zone check, and tests check each paste at many times.

## Choices made while building phase C (2026-12-06)

- **Pulses.** At each found word's reveal start the round's art window zooms a little and its frame thickens and brightens for `pulse_s`. A case file round pulses. A quiz round does not yet. The values are in `[art]`.
- **Closing pull-out.** The outro draws the scene full-bleed under the hook scrim and pulls out from `outro_zoom_start` to 1. It has no narration of its own beyond the outro line.
- **Cards are on the board screens only.** The three board kinds carry them: the first board, the board after each puzzle, and the all-clues board. The solution screen does not. The Items column holds the cards, so a render with `--no-art` keeps the plain name list.
- **Icons are code.** They are flat silhouettes drawn with Pillow from the pack's `item_tags`. They are files nowhere, so the licence gate has nothing to check and there is no own-work entry (item 4 above said each icon has one). A tag with no shape draws the plain icon. A pack with no `item_tags` gives every card the plain icon.
- **Lock rule.** The card of an item that is a later puzzle's missing word (matched on the pack's text, ignoring case and spacing) shows a dark, pixelated icon and `???`. It sharpens over `card_sharpen_s` at the start of the board after that puzzle. The all-clues board shows it sharp. **A clue sentence on an earlier board may still name the item** (ghost dog case 1: clue 1 names the Gong Mallet, the missing word of puzzle 7). The sentence is the pack's text, so it stays. **The owner may want the card to unlock when a clue names it.** That is a small change in `card_sharpness`.
- **Note wording.** A `not_carried` fact adds "Not carried by <suspects>" under the item name, with the pack's names. The note appears with its clue.

## What the sources do not establish

- Whether the factory's licence and likeness records cover video use. The risk stays open in RISKS.md.
- Whether the AI-use disclosure applies. YouTube requires it for AI content that "seems realistic" and exempts non-realistic content [2]. The art is flat and stylised, so the disclosure may not apply. No source rules on this art. The owner answers at upload.
- How much art motion avoids the "image slideshows, templated storylines" wording of the inauthentic content policy [3]. No source gives a number. The policy allows AI used to visualize an invented character and narrative [3]. The mystery stories come from the pack, not from the owner. Whether that counts is not stated.
- PyMuPDF lists SVG as an input type [1]. No source says how well it draws these files. Phase A measured it (see above).

## Consequences

- The render report lists the art files used and prints a reminder about the AI-use question. The reminder says the disclosure may not apply to non-realistic art [2].
- Art that holds still for several seconds needs its own motion to meet ADR 0008.
- `CLAUDE.md` Stack line and `docs/PLAN.md` §2 changed when phase A was built.
- Phase D also updates ADR 0001, PLAN §11 and ADR 0002.

- Art must add motion and narration, not only slides. Act on [3] by keeping the play-along rounds and the narration in every video.

## References

[1] to [3] here are entries [48] to [50] in `docs/REFERENCES.md`, accessed 2026-12-06.

[1] PyMuPDF "Features Comparison" (licence, SVG input).
[2] YouTube Help, "Disclosing use of GenAI content".
[3] YouTube Help, "YouTube channel monetization policies".

Also: ADR 0001, ADR 0002, ADR 0007, ADR 0008, `docs/RISKS.md`.
