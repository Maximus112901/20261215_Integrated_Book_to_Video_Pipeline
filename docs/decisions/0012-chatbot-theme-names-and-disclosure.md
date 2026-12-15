# ADR 0012: Chatbot niche and sub-theme names, and what they do to the disclosure

Status: accepted (owner chose the options on 2026-11-18 and approved the build plan the same day; narrowed that day to sub-themes only). Date: 2026-11-18.

## Context
The owner wants a chatbot prompt that suggests sub-theme names once a theme is chosen (ROADMAP Phase 4 step 4). A prompt for niche ideas (`theme_ideas`) was in the first draft; it moves to step 6 with the niche screens, and the rules below apply to it unchanged when it comes. Niche and sub-theme names are not word lists: they become the theme, the title keyword and the printed puzzle headings. Today only word lists carry provenance (`ContentItem`, `ProvenanceEvent`).

KDP's guidelines apply to "book content, including title, cover art, and product description", define AI-generated content as "text, images, or translations created by an AI-based tool" even after substantial edits, and say that using an AI tool "to brainstorm and generate ideas" is AI-assisted, with nothing to disclose, if you created the text yourself [1]. The app cannot see whether the owner rewrote a suggestion. The rule of the project is: disclosure comes from provenance, and when unsure the answer is "yes" (ADR-4).

This changes the provenance and disclosure rule, so it is a Decision. Storage is in ADR 0011.

## Decision
- **One door.** A new prompt template, `subthemes`, is rendered and parsed only in `content/llm.py`. The prompt holds the book's theme, how many names, and the names to avoid; no owner data. It asks for no counts, volumes or grades, because a chatbot cannot see search data.
- **Strict parse.** Each reply is JSON, validated: one short name per entry, distinct, within a length limit, passing the trademark and profanity screens (ADR 0009), and not already saved as a list or stored as a name. Errors are shown with the prompt ready to resend; nothing is repaired silently.
- **Provenance.** A saved reply writes one `nameevent` row (`source="llm"`, chatbot name, template id and hash, prompt, raw reply, `kind`, the book, and the names after the owner's review) in one transaction. The accepted names are kept on the server, on that event; a name that is accepted but has no list yet is simply a stored name.
- **Auto-link.** Any list saved through either door whose folded sub-theme matches a name on an earlier `llm` name event of the same book gets `subtheme_event_id` set to the earliest such event (draft-one). The link is made by the server, never by a form field, so typing the words by hand does not hide the name's origin. There is no way to relabel a pasted item as human.
- **Edits stay `llm`.** A name the owner edits, or adds, in the review box is stored on the same `llm` event. It counts as "yes" (a deliberate over-claim; the diff of suggested against accepted is kept).
- **Disclosure.** `compliance/provenance.py` adds a first draft for each sub-theme name that has an event. Text is "yes" if any such first draft is not in `NOT_AI`, with evidence lines like `sub-theme name: Campfire Songs (first draft: llm)`. A later edit does not turn it into "no". Any sub-theme name from the chatbot that a book uses counts, even if KDP would call the owner's use brainstorming.
- **Human-only books (FR-33)** show no suggestion prompt and no stored name is used for it.
- **Screens.** Each name is checked whole and word by word (ADR 0009). A one-word mark inside a longer name is caught. A multi-word mark inside a longer name is not, unless the owner's list holds the whole name (known gap).

## Alternatives rejected
- **Display-only ideas** (nothing saved; the owner types the niche, so it counts as human). It matches [1] on brainstorming, but the app would hold no record of where an idea came from, and nothing stops a suggestion from being pasted into the typed box.
- **Count only sub-theme names.** Ideas would be brainstorming, but a title that reuses a suggested phrase would go unrecorded.
- **Provenance only when a book adopts the niche.** No new table, but unadopted ideas leave no record and the raw reply would hang on one idea.

## Trade-off accepted
- The rule is stricter than KDP's wording [1]: a book that uses a chatbot-suggested sub-theme, even rewritten, says text "yes". Over-claiming looked safer than under-claiming for an account-threatening box; KDP's page states no consequence for over-disclosure and none was found.
- A book cannot take a chatbot's sub-theme names and still be "human-only".
- A name the owner rewrote still says "yes", and a stored name that a book never uses says nothing (no list, no link).
- One more append-only table (ADR 0011).

## Sources and gaps
[1] KDP Content Guidelines, opened 2026-11-18; ADR 0009 for the screens; ADR 0011 for storage.

Gaps: the page gives no examples for titles, outlines or short topic phrases, so whether a one-line niche name is "text created by an AI-based tool" is our reading, not KDP's. It does not say what over-disclosure costs. The disclosure answers are internal and not shown to buyers (REQUIREMENTS §6, from a secondary transcript). No source says how KDP checks an answer.
