# ADR 0016: Give each case its own look and cap the filmed cases per book

- **Status:** Accepted (2026-12-07). The owner dropped the channel-only cases, raised the printed grid cap to 30 and chose cases 2 and 3.
- **Size:** Decision (see `CLAUDE.md`). It changes domain rules and a stored format that needs a migration.

## Context

Every case video has the same purple gradient, grid panel and detective screen. The owner's brief of 2026-12-07 asks for a different look for each case while the show stays the same. It also asks for a cap on filmed cases per book, a book-only teaser and five new mini games. It also asked for cases written only for the channel. The owner dropped that part on the same day. The plan is [plans/per-case-variety.md](../plans/per-case-variety.md).

## Decision

1. **Theme per case.** `cases/<case_slug>/theme.json` holds the setting type, palette, panel frame and backdrop choices. `config/palettes.json` and `config/book-themes.json` hold the choices. A case with no `theme.json` renders as it does today.
2. **All art is drawn by code** with Pillow, as the thumbnail step does: backdrops, props, frames and suspect portraits. We add no dependency, image model or download. The tool writes a `LICENCES.toml` beside each saved art file, so the licence gate still applies.
3. **Contrast** is computed with the WCAG 2.2 formula [61]. Text needs 4.5:1. Timer and word list need 7:1. The thresholds are in config. WCAG is written for web content, so for video it is an analogue.
4. **Look-alike check.** The tool compares frames of two videos with a 64-bit difference hash, computed with Pillow. It leaves the grid card out of the comparison, because that area is fixed on purpose and shared borders make unrelated pictures match [63]. The result is a WARN, never a FAIL.
5. **No channel-only cases.** Every filmed case comes from a book.

## Domain rule changes (approved and applied to `CLAUDE.md` on 2026-12-07)

| Rule | Change |
|---|---|
| Book cap | Add: at most `max_video_cases` mysteries of a book are filmed (3 of 6). A video of a capped book never shows a word, solution or culprit of a book-only mystery. The printed grid cap goes from 20 to 30 |
| Reveals are exact | Add: "spot the difference" may show a copy of a grid crop with 3 changed letters. The unchanged crop comes from the pack |
| Folders | `cases/<case_slug>/` holds authored case data (theme, notes, missing inputs) and generated art |
| Rotation | Two videos in a row come from different books. The release report WARNs when they do not |

## Alternatives considered

| Option | For | Against |
|---|---|---|
| Chosen: art drawn by code | No dependency, no cost, repeatable, no licence doubt | Flat and simple. The owner judges it at the preview stills |
| Local image model | Richer scenes | New dependency and model, likeness and licence work, AI-use question, not repeatable |
| Stock or hand-drawn art files | Better quality | Owner effort per case. Each file needs a licence record |
| Channel-only cases (in the brief) | The channel does not run out of cases | New facts outside any book. The owner dropped them |
| Keep one look | No work | The owner's brief rejects it |

## What the sources do not establish

- **Visual variety may not answer the policy risk.** The YouTube page asks that "the substance of each video should be materially varied" [62]. It does not say that backgrounds, colours or portraits count. It names templated content as not allowed [62]. New cases, new narration and different mini games are the parts that change substance. The risk in `RISKS.md` stays open.
- No source says how often a series may reuse a layout.
- The difference hash is not one of the hashes that [63] tested. [63] gives no threshold. We calibrate the threshold on our own frames, and it stays a WARN.
- No source tests contrast over moving backdrops on a television.
- [61] exempts some large text at lower ratios. We apply the stricter values from the brief to all text.

## Consequences

- Each case needs a theme file and art before render. Unknown roles or places are guessed and listed in `missing-inputs.md`.
- The prop and role libraries grow with each new setting.
- `output/release-log.csv` gains columns. A one-time step migrates the existing log and keeps a copy.
- The channel has 2 more Ghost Dog videos until a reworked book is ready.
- Revisit if the code-drawn art fails the preview, or if YouTube limits the channel.

## References

[61], [62], [63] in `docs/REFERENCES.md`. See also [54], ADR 0009, 0010, 0012 and 0015.
