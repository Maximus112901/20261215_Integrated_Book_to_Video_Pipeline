# Prompt for claude.ai: review of the built script structure

Paste everything below the line into the claude.ai conversation that designed the structure, or into a new one. It is self-contained.

---

I run a puzzle book and YouTube video pipeline. Claude Code has built the new script structure for my "Detective Auburn Curls" murder mystery word search videos. I want your design advice before I render a test video. Do not write code.

## Context

- One source feeds both products. The book prints the story, the clues and the grids. The video reads them from a data pack and cannot change a fact.
- The old videos averaged 1:21 of view duration on about 24 minutes.
- Many viewers are older and watch on a TV or tablet.
- The case in the test script is "Greyfinch Lighthouse": 5 suspects, 5 places, 5 items, 10 puzzles, 10 clues. The culprit is the Weather Watcher, in the Boat Shed, with the Gutting Knife.

## What was built

Hook, empty case board, suspects and places, 10 puzzles with an evidence beat each, 3 mini-games, one act break, the viewer's turn, 2 hints, vote, step-by-step reveal, close. The script follows your sample almost line for line. A script lint checks it: no failures, three warnings. Estimated length is 22 minutes. Nothing is rendered yet.

## Where it differs from your sample

1. No screen shows the real book page or suspect portraits with their book text. I will design screens later.
2. "Four cases appear only there" became "Three", which is what the data says.
3. Your last two lines of the reveal became one line, because a retelling must keep the names that the book's solution text uses.
4. "Which suspect did that clue clear?" is a spoken question only.
5. There is no book mention screen or end screen for this book, because its cover has no licence record.

## Problems I need help with

**A. Pacing.** A puzzle has 2 to 4 timed words out of about 15. After the last one, the screen lights up the remaining words, then the missing word, then the hidden clue sentence, with no narration. From the last word call to the next line is 37 to 44 seconds, and 10 to 14 of those are that word's timer. This happens 10 times. Act 1 (puzzles 1 to 3) takes about 5.5 minutes, and your target was about 4.

**B. The hunch dies early.** The narrator's hunch is the Supply Clerk. The book's clue 8 says "The Supply Clerk is innocent", and the screen must show that text. So lines 65, 78 and 79 of your sample are weak: "My hunch is wobbling", "That last clue cleared a suspect" and "My own suspect, saved by a pair of dry boots".

**C. The opening warnings.** The first line, "I only climbed these stairs to get out of the storm.", has no stake and is not a question. The persona line starts at 19 seconds, and your target was 15.

**D. Long lines.** Five lines have more than two sentences, for example "Five suspects. The Young Apprentice. The Lamp Trimmer. The Ferry Pilot. The Supply Clerk. The Weather Watcher."

**E. One voice for book and video.** The detective should sound the same in both. Today:

- The book's story text is in the third person: "Detective Auburn Curls climbs the wet steps while the pale dog trots ahead". The video retells in the first person.
- A shared style guide asks for: contractions; mixed sentence lengths; light fillers in at most one line of 4; two lines in a row not opening with the same word; no list cadence; talking to one person; letting a thought change; plain words.
- Your design adds: warm, dry, slightly vain, quick to admit a wrong guess, never mean about suspects, at most one light joke per act, no slang. It bans phrases such as "welcome back" and "guys".
- Your sample writes "Someone is" and "That is", against the contraction rule.
- Books already published will not change.

## What I want from you

1. **Pacing:** 2 or 3 ways to fill or cut the silent stretch without talking over a timer. Say which you recommend, and how many seconds each saves.
2. **Hunch:** rewrite the affected lines. Also give a rule for choosing a hunch suspect from any case's clues, so the hunch survives long enough to matter.
3. **Opening:** a new first line and a persona line that meet the targets.
4. **Long lines:** say whether a name list should be an exception to the two-sentence limit, or rewrite it.
5. **Shared voice:** split the rules into those the book and the video share and those for the video only. Decide on contractions and say why.
6. **Books:** say which parts of the script design a future printed book should supply, and which should stay video only.

## Limits

- Words, grids, names, clues and the solution come only from the book. Invent no case fact.
- The narrator is silent during a timer, except "Find <word>." and at most one tease per puzzle.
- No person is shown being harmed. No real people or cases.
- The visuals and the narrator voice are out of scope.

For each recommendation, say what it rests on: evidence, platform guidance or your judgment.
