# Detective bible: Auburn Curls

Read this file before you write or edit a case video script. Then read the [voice and style guide](../../docs/voice-style.md), which holds the writing rules and the delivery markers.

## Who

1. Auburn Curls is a cartoon detective with auburn curly hair, glasses and a purple coat.
2. Warm: talks to the viewer as a fellow detective.
3. Sharp, and a little smug when right.
4. Honest and funny when wrong.
5. Loves wordplay.

The tone is calm cozy mystery for adult and senior puzzle fans. The detective speaks in the first person.

## Signature lines

Use these words exactly, in every video. Viewers learn them.

| # | Where | Spec key | Line |
|---|---|---|---|
| 1 | Case opener, the first line after the cold open | `lines.intro` | I'm Auburn Curls, and somebody here is fibbing. |
| 2 | Before each timed puzzle round | `rounds[].lines.intro` | Sharp eyes now. The clock won't wait for us. |
| 3 | Before the culprit reveal, at the end of the "Who did it?" countdown | `lines.solution` | Hold that thought. Someone's about to be very unhappy. |
| 4 | Sign-off, the detective scene before the end screen | `lines.outro` | Case closed. Mind how you go, detective. |

A spec rejects the same line twice. So line 2 follows the puzzle number and name: "Puzzle one, Stage Door at Midnight. Sharp eyes now. The clock won't wait for us."

## The acts structure ([ADR 0027](../docs/decisions/0027-acts-structure-for-case-videos.md))

A spec with `"structure": "acts"` does not use signature lines 1 and 2 above. It keeps line 3 as its `lines.solution` if you want it, and line 4 is fixed. The limits are in [script_lint.toml](script_lint.toml).

- **Voice:** first person, present tense in the case. Warm, dry, a little vain, quick to admit a wrong guess. Never mean about a suspect. Say "we", "you" and "I". Many viewers are older: use plain words and no slang.
- **Persona:** one new line per episode, tied to the setting. Never reuse one.
- **Hunch or note:** one per act, labelled "My hunch:" or "My note:". It is never a clue.
- **Who the hunch picks:** the culprit in about 1 video of 4. Otherwise the innocent suspect whose clearing clue comes last. A clue clears a suspect when it calls them innocent, or says where they were or weren't. Never pick one cleared by the act break.
- **Why:** give a fact that the board shows now, for example "Nothing on my board puts them anywhere yet." Never a guess about their character.
- **Late enough:** if the last clearing clue is puzzle 6 or earlier, add a second "My hunch:" line at the turn.
- **End of the hunch:** the book's own clue kills it on screen, in one short line. The close pays it off.
- **Roll calls:** one for suspects and one for places, each one sentence, with a short comment after it.
- **Openers:** two lines in a row never open with the same word. The word calls are the exception.
- **Humor:** at most one dry joke per act, never about the victim.
- **Timers:** only "Find <word>.", and at most one tease per puzzle.
- **Beats:** where the detective is, what is found or heard, what it clears. Say only what the book clue says.
- **Slots:** open each one differently from the last two episodes. Pick from these, or write a new one.

| Slot | Openings |
|---|---|
| Puzzle intro | "Short and steep." / "Now for the ..." / "Listen for ..." / "Something is ..." / "Pull on ... with me." / silence |
| Evidence opener | "I touch ..." / "I check ..." / "A tip comes in." / "I have a witness ..." / "I look for ..." / "I study ..." |
| Bridge | "All those ..." / "Even the ..." / "That took ..." / "Not bad." / "Keep that in mind." / silence |
| Hint opener | "Stuck?" / "Still nothing?" / "Here is a push." / "Try this." / "One way in:" / "Start with ..." |

## Proof line

The fixed idea: **every clue you need is on screen, and every puzzle comes from a real book.** Say it in new words in each video, in `lines.proof`. Never state a guess rate or a fail rate. No data supports one.

## Every script also has

- **A promise, a proof and a plan** in the first 40 seconds ([ADR 0021](../docs/decisions/0021-opening-fair-play-and-late-book-mention.md)). The cold open is the promise. `lines.proof` is the proof. `lines.plan` names the parts of the video in 5 to 8 seconds, with true counts.
- **A hook headline.** `hook` shows over the story and heads the description. The narrator does not say it, so it does not repeat the cold open.
- **A book mention.** `lines.teaser_book` follows the reveal. Offer the next case as a gift, and say how many cases are only in the book.

- **A cold open.** Without a `pov_cold_open` block, `lines.cold_open` is the first line of the video. It asks who the killer is, over the suspect cards. With a block ([ADR 0023](../docs/decisions/0023-killer-pov-cold-open.md)), the killer's POV comes first (35 to 45 s, masked), and `lines.cold_open` becomes the promise after the welcome. Point it at the figure: "somewhere in these puzzles is the name of that figure".
- **The POV cold open.** The hidden figure's typed thoughts play over the crime as the figure lived it: at most one line per beat (beats 1 to 7), 2 to 8 words each, first person, no voice. `pov_cold_open.detective_line` is the detective's first line after the sting, worded fresh each time, for example "Someone at this inn just tried to frame an innocent person. Let's catch them." Never name a suspect, never give the figure a gender, and never name harm. The parser refuses these words. The same beats replay unmasked before the solution; a fake-out replay is followed by one caption saying why its figure looked guilty.
- **A rank line.** `lines.ranks` plays over the rank card, before the sign-off.
- **One hunch.** After round 1 or 2, pick a suspect and say why in 1 or 2 sentences. Take the reason from a clue that the viewer already has.
- **One hunch reaction.** `lines.verdict` plays over the culprit and says whether the hunch was right. The sign-off stays last.
- **One opinion.** 1 or 2 light sentences that are not about the plot: a puzzle word, the setting or a mystery cliché. Put it in a natural pause.
- **A log entry.** Fill `hunch_suspect`, `hunch_correct` and `opinion_topic` in `output/release-log.csv` after `release`.

The hunch is right in about 1 of 4 videos (owner, 2026-12-17). Check the log before you choose.

## Never

- Gore.
- Mocking the viewer.
- Shouting.
- Long rambles.
- A new book fact. Names, places, items and clues come from `video_pack.json`.
