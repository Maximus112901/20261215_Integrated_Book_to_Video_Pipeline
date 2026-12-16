# 20261215_Integrated_Book_to_Video_Pipeline: Backlog

Not ordered and not committed. A step moves to [ROADMAP.md](ROADMAP.md) when it is planned.

## Ideas

- Puzzles built on Boolean satisfiability.
- More puzzle types after the timeline puzzle.
- More voice models.
- **What a future book supplies to an acts video** (claude.ai advice, 2026-12-17). A pack field or a stored-format change here is a Decision.
  - Per clue: the exact text and the suspect, place or item that it clears or points to.
  - A clue order that clears at least one innocent suspect late (puzzle 8 to 10), with 2 to 3 clues about items and no item clue that names the culprit.
  - No suspect cleared by two clues (in case 2 the Supply Clerk is cleared twice).
  - A first-person opening scene of 2 to 3 sentences that names neither the culprit nor the crime scene.
  - One persona seed per case, tied to the setting.
  - One line of book text for each suspect, place and item.
  - Two method-only hints, and a priority order of the words of each puzzle for the word calls.
  - Optional "Auburn's note" lines (hunch, hints, margin notes) that a video can reuse word for word. These need a `voice-style.v2` prompt with the character of [voice-style.md](voice-style.md).
- **Screens of an acts video, not built:** the real book page, suspect portraits with their book text that appear one at a time, and an on-screen "Which suspect did that clue clear?" prompt if a test render shows that viewers don't pause.

## Later phases

- **Clone a person's voice (Run F item 3), with a signed consent file first.** Moved out of Run F on 2026-12-16. The owner decided that Run F builds no cloning of a person. The old roadmap text, kept as written:
  - Clone a voice (`0.6B-Base` or `1.7B-Base`) from a 3 to 15 second WAV and its transcript. Make it 24 kHz mono, trim silence and normalize the peak. Reuse the existing audio helpers.
  - Require a signed consent file before you clone another person's voice.
  - The voice profile format of [ADR 0025](../video/docs/decisions/0025-qwen3-tts-designed-voice-and-voice-stems.md) has a `kind` key, so a clone profile can come later without a format change.

## Not planned

- A rewrite of the two projects into one package ([ADR 0001](decisions/0001-one-repository-for-book-and-video.md)).
- A new master research CSV. The database and the existing files hold the research.

## Planning notes

- None yet.

## Moved from the book roadmap (2026-12-15)

Open work of the book that has no place in the order of the [main roadmap](ROADMAP.md). Not ordered and not committed. Items and gaps are as the book roadmap listed them. The "Next: be found" runs of that roadmap are now in Runs D, E and C. Anchors that pointed into the old file are gone.

### Open work

- **Web page:** frozen as review plus the fallback paste. Removing it would reverse ADR 0010 and FR-90, so it would be a Decision.
- **Settle on KDP's own pages first** (not values until then): per-keyword limit; whether keywords may repeat title words; whether a draft or a submission uses the weekly slot. Others: REQUIREMENTS §8.

### Story layer (case files)

Built (ADRs 0019, 0021): 6 mysteries of 10 puzzles whose culprit the solver deduces. We copy none of the rivals' wording or branding. The research's "sell a case, not just themed words" angle [111] is this layer.

- **9f. Real run (owner chooses):** a book on a narrative pack, uploaded as a draft and passed through the Previewer. A saved case cannot be edited (no `edit-case`; restore a backup).
- **Limits:** hints per mystery are generic; "Murder" trips the profanity screen in listing keywords.
- **Risks:** more text means more chance of a trademark, real name or profanity; page count and print cost rise; a beat could contradict the facts; no source says readers want beats.

### New formats and niches, after the order above

Order from the research ([113]; estimates, untested). Run the `research` skill on each before any build.

1. **Cryptograms** (true crime or cold case theme): a new plugin ([ARCHITECTURE §4](../book/docs/ARCHITECTURE.md)). Fictional cases only, no real victims.
2. **Kid detective easy word search**, ages 7 to 10. Needs a reading age and its own categories.
3. **Crosswords** (owner, 2026-12-05): a new plugin with word and clue content and a grid-fitting algorithm, or templates. The source estimates 15 to 30 hours per quality book.
4. **Anagrams:** bonus pages in a story book, not a standalone book (the owner's earlier "empty niche" idea may also mean low demand).
5. **Extreme difficulty and narrower readers:** extreme needs a harder directions or grid setting. See "Niche down by audience" and "Niche ideas" in [BACKLOG](../book/docs/BACKLOG.md).

### Known gaps

- **Interior art:** rope is faint at 0.2 in, blade reads mostly by shape, case picture 3's parts are joined by a thin cord; some objects exceed the one-tenth black guide; the build does not check that an outer edge is dark enough; the web export page shows no art report; no finale picture.
- **Covers and research:** the flat cover is not seen in print; "100" overlaps in the back blurb; `space murder mystery word search` scored lowest of 4 (0.30), and the historical score (0.69) may read high (3 ranked books). Next idea source: BACKLOG "Niche ideas to brainstorm".
- **Open, not fixed:** the web export page does not show cover warnings; `status` does not see a scene description saved after an export; a very long author name can be set under the KDP minimum font size on `pop` and `full`; `full` spine text was not seen; a reworded chatbot name loses its link (ADR 0012), so answer the text disclosure YES by hand; web names prompt re-rendered on save; older-database `append_only_triggers` message; N+1 provenance queries; two word-list splitters and duplicated `errors`; the spoiler check is whole-word, so the owner reads every beat; clue props are small; the cover fingerprint depends on line endings, which `.gitattributes` pins only for interior art; a design outside `designs/` reads "cover unusable"; case beats and openings accept hidden characters; no command lists saved picture phrases; the research gate does not cover the illustration commands.
- **Not built:** `theme_ideas`, niche screens, stored discovery scans, listing thumbnails, single-puzzle regenerate, cover design contents in `book.json`, hand editing of niches (FR-5), per-book paper and sections (FR-10), FR-52, FR-53, `book.json` re-import, 24-page check, `resize` command.
- **Workflow risks:** the hooks match text and can be bypassed (ADR 0013); nothing proves Claude used the search results, so the owner reads the brief; the niche term leaves the PC to a search engine; no source shows research improves the lists.
- **Tools:** `scripts/*.ps1` are outside Ruff and pytest (scratch data only); the cover tools in `tools/image_art/` have no tests of their own and no test runs a tracer. `set-book` is refused once submitted; a hook denies `save-cases` and `save-illustrations` on the real database without a recent backup.
- **Not verified:** a real model reply on `eras.v3`, or whether an outline makes cases read better; scenes or the ghost dog cover in print or the Previewer; a person's look-alike search for the ghost dog scenes; a search for the invented names in that book; a character made from new candidates with the moved tools (the detective's art was retraced and matched byte for byte); a full real `content` or `research` run by a fresh session; combinations and `opening` on real keywords; a real narrative case reply and a v3 book; story pages, interior art or any new cover in print or the Previewer; the web page sentences, export form and interior-art build note (with case pictures) in a browser; a human-only book; 20 lists uncut; subagent search `session_id`; `preview` on a non-story book's real data; the era book's case art and phrases by the owner; other books' covers by eye after the new pop keys (default behaviour is tested).
- **Not run:** `/security-review` on ADR 0032 (`/simplify` and a medium `/code-review` ran), on the story outline (`/simplify` and a medium `/code-review` ran) or on A4 (`/simplify` and a medium `/code-review` ran); `/simplify` and `/code-review` (both ran on A1b, not on the ADR 0028 records), narrative, cover, `pop` layout, flat style and `research search` work; `/security-review` on `research search`; `/simplify` on the interior art review fixes, `previews/` and `--case-art`; `/code-review` on `art-workflow` or `cover-refine`. `/security-review` does not run here (no `origin/HEAD`). On the character gate: own cleanup pass and a low-effort `/code-review` (no findings).
