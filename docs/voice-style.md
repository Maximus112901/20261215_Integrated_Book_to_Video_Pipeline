# Voice and style guide

One guide for the words of the book and the video. The goal is text that sounds like one person telling a story, not like a form.

**Status:** approved by the owner on 2026-12-17. The character and the split into shared, video and book rules come from claude.ai's advice. No study or viewer test supports them.

It does not override any domain rule in [AGENTS.md](../AGENTS.md#domain-rules-non-negotiable). Facts, names and counts still come from the book's data. Text that a model writes is still AI-generated for disclosure.

## Where it applies

| Text | Applies | Delivery markers |
|---|---|---|
| Video narration in an episode spec | yes | yes |
| Book story text: openings, beats, reveals, hints, prologues | yes | **never** |
| Printed clue sentences | no, they come from the story pack | never |
| Signature lines in the [detective bible](../video/config/detective-bible.md#signature-lines) | no, keep their words exactly | allowed |
| Titles, descriptions, listings | no | never |

## Character (shared)

The detective is warm, dry, a little vain and quick to admit a mistake. The detective is never mean about a suspect.

It applies to video narration and to first-person or dialogue text in future books. Book story text stays in the third person, and published books do not change. When a video retells it, keep the book's names and nouns exactly.

## Shared rules

1. **Use contractions.** In speech and dialogue. A clue sentence on screen stays as the book wrote it. Write "it's", "don't", "we'll", "can't" and "that's". Keep the long form only for stress: "You did not."
2. **Mix sentence lengths.** Follow a long sentence with a short one. Do not write 3 sentences in a row of nearly the same length.
3. **Add light fillers, not many.** Use "well", "now", "so", "right", "look" or "you know". Use at most one in every 4 lines. Never use one in two lines in a row. Never use one in a hook, a clue line or an evidence line.
4. **Vary the openers.** Two lines in a row do not start with the same word. The word calls ("Find lens.") are the exception.
5. **Avoid list cadence.** Do not write "the rope, the lamp, and the key" for effect. Name one thing, or two. A list of 3 suspects that the plot needs is fine. So is one roll call of suspects and one of places in a video, each as one sentence, with a short comment after it.
6. **Talk to one person.** Say "you". Ask a real question and wait for it.
7. **Let a thought change.** "It was the porter. Or so I thought."
8. **Use plain words.** Say "looked at", not "examined closely". Cut "indeed", "moreover" and "however".

## Video only

The rules of the acts structure are in the [detective bible](../video/config/detective-bible.md#the-acts-structure-adr-0027): timer silence, the hunch, one joke per act, hints, vote, reveal, banned phrases and the script lint.

## Book only

The third-person story prose and the illustrated scenes. The [book prompt](../book/puzzlebook/content/prompts/voice-style.v1.txt) carries the shared rules.

## Examples

| Stiff | Better |
|---|---|
| It is time to examine the evidence. We will look at each clue. We will find the culprit. | Right, the evidence. There's a lot of it, and one piece doesn't fit. |
| The cabin, the deck, and the galley were all searched. | They searched everywhere. Well, almost. |
| You have not found the word yet. You have ten seconds. | Still looking? Ten seconds. |

## Delivery markers (video only)

A marker goes inside a spoken line of an episode spec. Captions and on-screen text never show it.

| Marker | Effect |
|---|---|
| `{pause 300}` | Makes the silence at a punctuation mark at least 300 ms long (50 to 2000) |
| `{slow}` | Slower from here to the end of the line |
| `{fast}` | Faster from here to the end of the line |
| `*word*` | Nothing. The voice takes no emphasis instruction. It is accepted, so a script can note stress |

`{slow}` and `{fast}` change nothing now: `config/audio.toml` sets both speeds to 1.0 (ADR 0025, amendment 5).

1. Put `{pause}` only after punctuation. Put `{slow}` and `{fast}` at the start of a line or after punctuation. Anywhere else is refused.
2. To pause before a word that surprises, write punctuation first: "It was the porter, {pause 500} of all people."
3. Keep a pause between 200 and 1000 ms, the range of an ordinary spoken pause ([reference [85]](../video/docs/REFERENCES.md)).
4. Use `{slow}` for the last clue and the culprit, not for whole screens.
5. The voice speaks the line whole and speech is never cut. A marker acts on the silence the voice made. If it finds none, `generate` warns and the line plays unchanged.
6. A pause the voice already made longer than you marked stays as it is.
7. A recorded stem ignores the markers, because you speak them yourself.

A wrong or unknown marker is refused when the spec is read.

## Check

`uv run python -m kdp_longform style-lint <spec>` in `video/` lists the lines that break rules 1 to 5. `generate` prints the same warnings. Neither one blocks. Rules 6 to 8 need your ear.

The book side has no lint. Its prompt carries these rules in [voice-style.v1.txt](../book/puzzlebook/content/prompts/voice-style.v1.txt). If a rule here changes, add `voice-style.v2.txt`. Never edit a version that a book used.
