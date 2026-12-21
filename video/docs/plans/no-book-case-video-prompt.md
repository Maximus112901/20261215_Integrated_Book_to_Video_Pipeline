# Prompt for the research workflow: a case video with no book

Paste everything below the line into the research workflow. Fill in the one setting line at the end.

Why it is shaped this way: the video tool renders only from a `video_pack`, and the book factory exports that pack and checks that the case has exactly one culprit. So the workflow invents a case sheet first. A developer loads it through the factory, and the script must match it exactly. No book is printed or published. Cold open: the plain version only, because a killer's-POV open needs the factory's cold-open sheet. Written 2026-12-21. Not yet tried on the factory's checker.

---

I make a cozy murder-mystery word search video series on YouTube. Each video is one case, told by the cartoon detective Auburn Curls. A tool renders the video from an approved script. I need you to write that script. Do not write code.

## What you are writing
One video script for ONE case: a hook, a cold open, 10 timed word search puzzles with an evidence beat after each, 2 to 3 mini-games, one act break, the viewer's turn, 2 hints, a vote, a step-by-step reveal and a close. Aim for about 17 to 22 minutes. Make it fun to watch and satisfying to solve with logic: every clue the viewer needs is on screen, and the culprit can be deduced from the clues.

## The case: you invent it, then write the script from it
There is no book yet. First write a CASE SHEET, then write the script using only the case sheet. A developer will load the case sheet into my book factory, which checks it. The video later reads only the factory's version, so the script must match the case sheet exactly.

Case sheet rules:
- Cozy, adult, no gore, no real people, events or places, and no real person's name in any suspect or place.
- 5 suspects, 5 places, 5 items, all with plain, distinct names. Name the culprit, the place and the item.
- 10 clues, one per puzzle. Each clue is one short sentence of at most 48 letters. It states one fact (or two at most) from this list only: a suspect was in a place; a suspect was not in a place; a suspect is innocent; an item was or was not in a place; a suspect did or did not carry an item. No clue names the culprit directly.
- Add 1 or 2 red herrings: clues that point at an innocent suspect. With the herrings removed, the remaining clues must still leave exactly one culprit, one place and one item.
- Give the deduction as numbered steps, each naming the clues it uses. The last step names the culprit.
- 10 puzzle words, one per puzzle, each a real word of 4 to 10 letters. Each is the missing word that reveals that puzzle's clue.
- Add 2 to 5 timed words per puzzle. Each is a plain word that fits the setting.
- Do not give a motive, a time window or a method. Leave them out.
- Do not invent a book. It is a video-only case.
- If you retell a clue or the story in the first person, keep every capitalised name and clue-bearing noun from the case sheet. The case sheet text stays on screen.
- Never show or describe a person being harmed.

## Voice (Auburn Curls)
First person, present tense inside the case. Warm, dry, a little vain, quick to admit a wrong guess. Never mean about a suspect. Plain words and no slang, because many viewers are older and watch on a TV. Use contractions. Mix short and long sentences. Talk to one person ("you", "we", "I"). Let a thought change mid-line. No list cadence.
- Maximum 2 sentences per line (3 in the reveal). Warn above 22 words in a sentence, fail above 28.
- Two lines in a row never open with the same word. The word calls ("Find <word>.") are the exception.
- At most 3 very short lines (3 words or fewer) per act.
- At most one dry joke per act, never about the victim.
- Banned phrases: "sharp eyes now", "the clock won't wait for us", "let's dive in", "without further ado", "welcome back", "smash that like", "in this video", "today we're going to", "guys", "buckle up", "you won't believe", "spoiler alert", "as i said before".
- The sign-off is exactly: "Case closed. Mind how you go, detective."
- Optional line before the culprit reveal: "Hold that thought. Someone's about to be very unhappy."
- One new persona line tied to the setting. Never reuse a line.

## Order and timing
1. **Hook (first 70 s):**
   - The first line is 12 words or fewer and states a stake: a question, or a word such as dead, killer, missing, lying.
   - The promise comes by 15 s, with a plan line naming the parts of the video with true counts. The first story beats come by 45 s. The empty case board is on screen by 70 s.
   - One line says, in new words, that every clue you need is on screen. Never state a guess rate or fail rate.
2. **Cold open:** write a short one that asks who the killer is, over the suspect cards, with no new facts.
3. **Empty case, suspects, places:** one roll call for suspects and one for places, each one sentence, with a short comment after it.
4. **10 puzzles:**
   - Each puzzle has 2 to 5 timed words, with a 10 to 16 second timer per word.
   - During a timer the narrator says only "Find <word>." and at most one tease per puzzle. Never talk over a timer.
   - After the last word, a short evidence beat follows: where I am, what I find or hear, and what it clears. Say only what the case sheet's clue says.
   - Open each puzzle intro and evidence line differently from the one before. Silence is allowed as an intro.
5. **Mini-games (2 or 3) and one act break** (a short recap of the board).
6. **The viewer's turn,** then 2 hints. The hints push without giving the culprit away.
7. **A vote line,** then the step-by-step reveal, built only from the clue facts and ending at the culprit, place and item.
8. **Close:** the sign-off only. Do not mention a book, a shop or a next case.

## The hunch (one per act, labelled "My hunch:" or "My note:")
- The hunch is never a clue.
- Choose the suspect: the culprit in about 1 video in 4. Otherwise the innocent suspect whose clearing clue comes last. A clue clears a suspect when it calls them innocent or says where they were or weren't.
- Never pick a suspect the act break clears.
- Give a reason that the board shows now ("Nothing on my board puts them anywhere yet."). Never guess a person's character.
- If the last clearing clue comes in puzzle 6 or earlier, add a second "My hunch:" at the viewer's turn.
- The case sheet's own clue kills the hunch on screen, in one short line. The close pays it off. State which suspect you chose and whether the hunch is right.
- Also write one light opinion, 1 or 2 sentences, not about the plot: a puzzle word, the setting or a mystery cliché.

## Fun and idle scenes
These are directions for the animator, not narration.
- For each puzzle, write one line of **idle-scene direction** for the seconds while the timer runs. Examples: Auburn taps a foot, the dog sniffs a suspect's shoe, a suspect fidgets, a clock hand moves. Use only the detective, the dog, the suspects and the rooms of your case sheet. The picture must always move. Do not invent a new character, prop or room beyond the case sheet.
- For each mini-game, give a clear rule the viewer can follow on screen. A "spot the difference" crop changes 4 or 5 letters that, read in order, spell a placed word of that puzzle. Never part of the answer.

## What to give me back
Plain text, not JSON. A developer maps it to the tool's spec.
1. **The case sheet.**
2. **Shape card:** the case title, the hunch suspect and why, the persona line, the opinion topic, and the signature lines you used.
3. **The script in order,** one line per row, each with an id (H1, C1, P3-intro, P3-find, P3-evidence, M1, ...), the spoken text, and for screens a one-line direction. Mark which lines retell clue or story text and give that source text beside them.
4. **Checklist:** each hard rule above, passed or not, with the line ids. Mark clearly any rule you could not meet.
5. **Open risks:** any clue you are unsure is fair or fits 48 letters.
6. **Counts:** the number of puzzles, mini-games, hints and an estimated length.

## Setting
[ONE LINE: for example "a snowed-in lighthouse in 1893", or "no preference, you choose"]
