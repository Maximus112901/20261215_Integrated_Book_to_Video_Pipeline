# ADR 0020: Per-book cover design folder and a commercial-use gate for fonts and art

Status: accepted (owner approved the plan on 2026-11-22: a design folder per book at `designs/<slug>/`, bundled OFL fonts only, a rule plus a build check). Date: 2026-11-22.

## Context
The owner wants illustrated, type-led covers like the saved Amazon results in `research/inbox/20261121/`, with the look chosen per book, not fixed in a template. ADR 0015 built the Edge cover renderer and rejected AI image generation; Claude-drawn vector art is in scope, and the owner accepts the "images = YES" answer. KDP puts the licence duty on the author [46]. This adds a domain rule and a per-book design format, so it is a Decision. FR-43.

## Decision
- **Design folder:** `designs/<slug>/` at the repo root holds `design.toml` (template, palette or `[colours]`, title font id, subtitle, art file, glow and dots switches), the art SVG and `LICENCES.toml`. `html-cover --design <folder>` reads it; without the flag, `designs/<slug>/` is used when it exists and no `--template` is given. No database change, so no migration.
- **Fonts:** only fonts bundled in `puzzlebook/assets/fonts/` and listed in `fonts.toml` (id, file, weight, licence, licence file, commercial_use, copyright, source, access date). A design names a font by id. Added: Bebas Neue (Regular only) and Oswald Bold, both SIL OFL 1.1 [47], [48]; Atkinson Bold was already there. The template turns font synthesis off and uses the real file's weight, because KDP lists faux bold as a cause of failure [46].
- **Art:** one SVG per design, vector shapes only. It must have a `LICENCES.toml` entry with an allowed licence (`OFL-1.1`, `CC0-1.0`, `public-domain`, `claude-drawn`, `owner-original`) and `commercial_use = true`. `<script>`, `<image>`, `<foreignObject>`, event attributes, DOCTYPE/ENTITY, and any link or `url()` that is not a `#fragment` are refused, not stripped.
- **The gate:** loading the design stops the build, before anything is recorded or written, if a font or art asset lacks a cleared licence. The build prints one `Licence:` line per asset.
- **Provenance:** the design hash (design.toml, LICENCES.toml, art bytes and font file, combined with the template hash) is part of the cover-design key, so redrawn art or a new font is recorded again as an `llm` images event. The `images` answer stays "yes" for Claude-made templates and art.
- **Rule (CLAUDE.md, ARCHITECTURE §7):** fonts and art are cleared for commercial print before use; the build refuses an asset with no recorded licence.

## Alternatives rejected
- **CLI flags only:** long commands and no single record of what a book used.
- **Database columns:** a stored-format change needing a migration, for no gain now.
- **Any font if a licence note is supplied:** relies on the owner or an agent reading the licence correctly each time.
- **A rule with no check:** easy to forget when an agent adds a font.

## Trade-off accepted
- The check proves a licence is recorded and allows commercial print. It cannot prove the entry is true: that rests on opening the font's source page when it is added.
- The OFL FAQ allows use in print work and embedding, and bars selling the font on its own. It does not say in so many words that a sold printed book is fine, and no source here covers print-on-demand [45]. KDP names no approved fonts, so the Print Previewer stays the real test [46].
- The design folder is not in the database. Since 2026-11-22 `export` records its folder name, hash and the Edge version in `book.json` (format 2) and `provenance.json`, and builds the Edge cover by default; the folder itself is still not stored in `book.json`, so a rebuild needs the folder.
- Oswald's repository is archived (read-only); the licence text is unchanged.

## Amendment 2026-11-28
[ADR 0023](0023-local-image-model-art-and-flat-style.md) adds the art licence `model-traced` with a record per traced object and its reference image, and build checks for the flat cover style.

[ADR 0024](0024-model-traced-interior-art.md) extends the art licence gate and model-traced art to interior pages (tag objects: code built).

[ADR 0028](0028-whole-cover-compositions.md) adds the composition and likeness records to the art licence gate.

## Sources and gaps
[45] OFL-FAQ, [46] KDP Paperback Fonts, [47] Bebas Neue, [48] Oswald, all opened 2026-11-22 through fetch agents. The OFL-FAQ was read verbatim only in part. The font TTF files were downloaded and checked as TrueType with the copyright line matching the licence file.
