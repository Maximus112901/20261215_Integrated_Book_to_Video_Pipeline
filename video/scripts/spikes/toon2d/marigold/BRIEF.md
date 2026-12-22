# Marigold: the owner's production brief and the decisions since

A copy of the brief of 2026-12-22, so that a new session has it. "The owner" replaces the owner's name;
nothing else is changed. The brief is the source of the story's words.

## Since the brief (2026-12-22)

- **The story below is replaced** by [STORY.md](STORY.md), approved by the owner on 2026-12-22. The
  technique cards, toolkit recap, hint drawings and countdown are removed.

- The owner saw the first round 6 clip: "looks good so far but maybe before we write the full list, we
  animate the scenario and sub scenarios also?" Done for round 6: each clue is acted out in the cutaway
  steamer before the full list appears. Read as applying to rounds 1-5 too; not confirmed.
- **Go for stage 2 onwards** (2026-12-22, after the acted round 6 clip was called "looks good so far"):
  rounds 1-5, lineup, accusation, toolkit recap, cold open and full render are built. The stage 1
  stop below is lifted.
- Open: the title; cast likeness approval (all suspects are placeholders); the steamer picture (the
  cutaway is code-drawn, so it may not be needed for the clue scenes); a clue list during the pause.
- The stage 1 report said phone size (360 px): grid marks and badges clear, place names small, the names
  under the badges and the full clue list too small to read comfortably.

---

# Production brief for the video factory: "Marigold" logic-puzzle video (toon2d), STAGE 1 ONLY first
Self-contained: you cannot see the research project, everything you need is below. Work in the video factory repo. Follow your AGENTS.md and packaging docs except where the decisions below say otherwise.

## Decisions from the owner (2026-12-22), no longer open
1. **Voice: Kokoro** (already connected to toon2d). Use it for this video, test clips included.
2. **No-book exception: approved.** the owner said yes: video-only stories that have no book are an exception to the "story text and answers come only from a book's video pack" rule, the same exception made for the Snowdrift story. the owner's words were "all mobile videos are an exception just like we did for the Snowdrift story", read as video-only stories with no book. The script below is the source for this video.
## Still open
3. **Title/packaging:** not decided here. "Only 1%" style titles fit your one-in-three packaging limit only if the other two videos do not use them, and our evidence on them is mixed ("Only Real Detectives" is the alternative). Working title only: "Only 1% Can Solve All 6 Murder Clues". Follow your packaging docs.

## What the video is
Cartoon detective Auburn Curls, a paddle-steamer murder (the Marigold, 1894), about 11:00. Six deduction puzzles, each solved with one technique. In each round the viewer gets the premises on screen, then a 20-second silent "thought-bubble pause" where scratch paper in the detective's thought bubble fills in slowly, then the answer. Challenge tone, never a tutorial tone: a technique gets named only after it is solved. Suspects with letter badges: **A Odette Vane** (cabaret singer, heeled boots), **B Barnaby Quill** (purser, flat slippers, brown-black ink, has a cold), **C Dr. Imogen Frost** (ship's doctor, heeled boots, blue-black ink; the culprit), **D Silas Marsh** (deckhand, flat deck boots). Victim Lord Alder Crane, found in the locked pilot house, pocket watch smashed (cartoon-soft, no gore). Sign-off phrase: "Case closed. Mind how you go, detective." One dry joke per act. No book mention.

## Design decisions already made from your feasibility report (build these as given)
- Thought bubble: **fixed on screen to the right of the detective**, small tail circles pointing to her, a readable 4x4 grid fits inside. Not above her head.
- Hold her `think` pose for the 20 s; draw her chin hand in front of her head. **Camera hold option** during pauses (no creep).
- **Captions end with the last spoken word**; no caption stays up during silence. "Your turn. Pause and compare with a friend." is text drawn inside the bubble, not a caption.
- **Each pause sits inside its premise scene** (scenes start on a spoken word, so no scene is silent at its start).
- **One stroke-drawing function** for all scratch-paper drawings (Skia TrimPathEffect for strokes, left-to-right wipe for text), strokes and labels stored as data in each round's file.
- **One reusable card** (premise, technique name with a large plain name and small formal name, toolkit recap) and **one reusable A-D strip** (lineup, case board, accusation).
- Cold open rendered separately (like the Snowdrift cold open) and joined.
- Ring timer: generalise `E/gridcard.py` ring to take a start time and duration; used for the 20 s pause and the 10 s accusation.
- New night-river steamer backdrop is a picture asset (needs a licence entry). Use a placeholder (dark blue river gradient) until the owner supplies it; do not use `ship_deck` (mast and sails).
- Toolkit cards (6): Work backwards, Try each case, Spot the contradiction, Pair them up, Valid or just similar?, Cross it out.

## BUILD IN STAGES. STOP after stage 1.
**Stage 1 (only this, then stop and tell the owner):** a test clip of ROUND 6 alone with its full 20 s pause, 60 to 90 seconds: A-D lineup strip (placeholder faces fine), premise card, narration, thought bubble with the 4x4 grid drawn in two hints, ring timer, silent pause with music bed only, reveal, technique card "Cross it out". Render a short test video or stills outside the git tree and list what you saw. Report: effort spent, what broke, whether the grid is readable at phone size (about 360 px wide), and the revised estimate for the rest. Do NOT build rounds 1-5, the accusation, the cold open or the toolkit until the owner has watched the clip and said go. This stop stays in place.
Stage 2 (after approval): shared card + A-D strip + case board, rounds 1-5 data files, accusation, toolkit recap. Stage 3: cold open, full render, QA.

## Bubble pause format (all rounds, 20 s)
- 0-8 s: bubble opens, empty paper, pencil tapping, text inside the bubble: "Your turn. Pause and compare with a friend."
- 8-14 s: hint 1 drawn as strokes.
- 14-20 s: hint 2 drawn, stopping one step short of the answer. A thin ring timer fills around the bubble over the 20 s.
- Then the bubble closes; the answer is shown (about 25 s) with the technique card. Music bed only during the pause (duck, no narration).

## ROUND 6 (stage 1) in full
Technique: Cross it out (process of elimination). Time marker 8:05 in the full video.
Premise card lines: "At 11:40 each suspect was in a different place, one person per place: saloon, infirmary, boiler deck, pilot-house deck." / "1. Silas was not in the saloon, the infirmary or on the pilot-house deck." / "2. Barnaby was not in the saloon." / "3. A guest heard a man sneeze in the infirmary." / "4. Dr. Frost was not in the saloon and not in the infirmary." / "Where was everyone? Who was on the pilot-house deck?"
Narration (premise): "Last clue. Four people, four places, one each: the saloon, the infirmary, the boiler deck and the pilot-house deck. Silas was not in the saloon, the infirmary or on the pilot-house deck. Barnaby was not in the saloon. A guest heard a man sneeze in the infirmary. And Doctor Frost was in neither the saloon nor the infirmary. Where was everyone? Pause, and work it out."
Bubble hint 1: draw a 4x4 grid; columns = A B C D (letter badges), rows = Saloon, Infirmary, Boiler deck, Pilot-house deck. Hint 2: cross out all of Silas's (D) cells except Boiler deck; stop there.
Reveal narration: "Silas can only be on the boiler deck. The sneeze came from a man, and the only man left is Barnaby, so he is in the infirmary. The doctor is not in the saloon or the infirmary, and the boiler deck is taken, so she is on the pilot-house deck. That leaves Odette in the saloon." Technique card: large "Cross it out", small "process of elimination". Then: "A, B, C or D?"
Solution (single, verified): D=boiler deck, B=infirmary, C=pilot-house deck, A=saloon.

## ROUNDS 1-5 (build only after Stage 1 approval)
Each round: premise card + narration, 20 s bubble, reveal + technique card, case-board tick.
**R1 Work backwards (1:00).** Card: "Silas shouted 'Murder!' when the saloon clock struck twelve. Dr. Frost reached the pilot house 5 minutes later. She says Crane had been dead 25 minutes when she arrived. When did he die?" Hint 1: "12:00", "+5 = 12:05". Hint 2: left arrow labelled "undo the 25 min". Answer: 11:40. Reveal: "Start at the end and undo each step: 12:05 minus 25 is 11:40." Card: "Work backwards".
**R2 Try each case (2:25).** Card: "The prints leading from the pilot house have narrow heels. Barnaby wears flat slippers. Silas wears flat deck boots. Odette and Dr. Frost both wear heeled boots. The killer is one of the four and left those prints. Who can it be?" Hint 1: four small heads, a shoe under each. Hint 2: "If B did it: flat prints?" with a question mark. Answer: A or C. Reveal: "If it were Barnaby, the prints would be flat. They aren't. Same for Silas. Only A or C fit." Card: "Try each case" / "proof by cases".
**R3 Spot the contradiction (3:50).** Card: "The log says exactly one of these three statements is false. Barnaby: 'Dr. Frost and I were together in the infirmary from 11:15 to 11:30.' Dr. Frost: 'Barnaby is telling the truth.' Silas: 'I knocked at the infirmary at 11:20 and nobody answered.' Who lied?" Hint 1: three boxes S1, S2, S3. Hint 2: "if S1 is false, then S2 is..." with an arrow. Answer: Silas. Reveal: "If Barnaby lied, the doctor lied too, and that is two. So both told the truth and Silas lied. That clears Barnaby and the doctor until 11:30. The watch stopped at 11:40. Silas lied about something. Keep an eye on him." Card: "Spot the contradiction" / "proof by contradiction".
**R4 Pair them up (5:15).** Card: "The purser's board holds spare keys numbered 1 to 12. One is missing. The keys still on the board add up to 70. Which key is gone?" Hint 1: numbers 1 to 12 in a row. Hint 2: arcs pairing 1 with 12 and 2 with 11, each marked 13. Answer: key 8. Reveal: "Pair the ends: six pairs of 13 is 78. 78 minus 70 is 8. Key 8 is the spare pilot-house key. It turns up in the infirmary cabinet, open to anyone, so Barnaby or the doctor." Card: "Pair them up" / "Gauss pairing". Joke 2: "I do hate when a cabinet talks."
**R5 Valid, or just similar? (6:40).** Card: "The ink smudge on the door handle is blue-black. Barnaby's pen writes brown-black. The infirmary pen writes blue-black, and so does the pen at the saloon writing desk. Which conclusion is justified: (a) the smudge was not made by Barnaby's pen, or (b) it was made by the infirmary pen?" Hint 1: two arrows "If Barnaby's pen -> brown-black" and "If infirmary pen -> blue-black". Hint 2: a check mark by the first reasoning and a question mark by the second. Answer: (a). Reveal: "If Barnaby's pen made it, it would be brown-black. It is blue-black, so it was not his. (b) does not follow: the saloon pen is blue-black too. Looks like is not the same as is." Card: "Valid, or just similar?" / "modus tollens vs affirming the consequent".
(Rounds are placed at the times above; R4's joke and R1's win-early beat; one dry joke also in R4 candle-free version, keep jokes to two total.)

## Other scenes (stage 2-3)
- **Cold open (0:00-0:20, separate render, join):** stopped pocket watch, fog bands, swinging lamp. Narration: "Eleven-forty. A watch stops. Six clues, one killer. Only 1% get all six. Ready?" (adjust the "1%" line to the final title decision).
- **Lineup (0:20-1:00):** A-D strip with badges. "Four people were aboard who matter. A, Odette the singer. B, Barnaby the purser. C, Doctor Frost. D, Silas the deckhand. One of them did it. You can solve every clue with nothing but a pencil. No guessing."
- **Accusation (9:30-10:25):** case board (corner strip), six ticks with the answers: 11:40; A or C; alibi only to 11:30; key 8 from the infirmary; not Barnaby's pen; doctor on the pilot-house deck and Odette in the saloon. 10 s countdown ring over the A-D strip, then dark overlay with a spotlight on the culprit. "It was C. Doctor Frost." She waited for Crane and checked her face in the hand mirror (only thing moved in the pilot house). Silas lied because he was asleep in the coal bunker.
- **Toolkit recap (10:25-11:00):** six technique cards in turn, "Next time something doesn't add up, grab one of these. Case closed. Mind how you go, detective." Prompt to comment the letter.

## Uniqueness check (so you can QA the logic)
R1: 12:05 - 25 = 11:40. R2: B, D contradicted, leaves A, C. R3: exactly one false; Barnaby and the doctor are both true or both false, so Silas is the liar; their alibi ends at 11:30. R4: 78 - 70 = 8. R5: modus tollens valid, the infirmary-pen conclusion invalid. R6 unique grid above. Culprit only C.

## Report back after stage 1
(a) clip location, (b) what worked and what broke, (c) grid readability at phone size, (d) hours spent versus the 4-5 hour estimate for stages 1-2, (e) anything still unanswered (the title). Then stop.
