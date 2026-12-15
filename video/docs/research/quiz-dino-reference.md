# Reference video: Quiz Dino, "Guess the word by the emojis"

Source: the owner pasted the auto-caption transcript on 2026-12-02. This file records its structure and timing only. It does not copy the content. Caption times mark when speech starts, not when a puzzle appears.

Channel figures and genre research are in the [niche worksheet](youtube-niche-worksheet.md#channel-research-from-the-owners-document).

## Shape of the video

- Length: about 29:55. 25 chapters. The host says "80 puzzles, 10 seconds each". The chapter titles number puzzles up to 74.
- Intro: 0:01 to 0:41 (40 seconds). Order: greeting, game name, puzzle count and timer, thanks for comments, comment request, subscribe request, "let's start".
- Puzzle blocks of 3 to 8 puzzles, titled "Emoji puzzles N-M".
- A mini-game between blocks, about every 2 to 3.5 minutes. Types seen: gift challenge, memory test, odd one out, solo emoji, spot the differences, letter puzzle, counting, voice test, true or false, puzzle piece, logo spot.
- Ending: final challenge at 29:24, comment request at 29:40, score request, subscribe and bell request at 29:45 to 29:53.

## Puzzle rhythm

Each puzzle has three beats:

1. **Prompt line** (2 to 4 seconds). One of about 12 variants, such as "Can you name the word?".
2. **Timer phase** (about 10 seconds). Music only, no speech. The captions show `[Music]` here.
3. **Reveal line** (3 to 6 seconds). Short praise, then the answer. Sometimes a one-line fact or joke.

Measured cost per puzzle: 14 to 20 seconds, average about 17. Examples: block 4 is 6 puzzles in 100 seconds. Block 12 is 8 puzzles in 137 seconds. Block 14 is 7 puzzles in 101 seconds.

Narration is sparse. Many captions are only `[Music]`. Speech fills perhaps 40 percent of the time.

## Engagement calls

- Early gift challenge at 1:28 (5 percent in). Like, comment and subscribe are offered as "gifts", with a promised shout-out next episode.
- Comment, subscribe and score requests appear at the start and end, and in the gift block. The middle is mostly clean.
- Praise varies ("Boom", "You got it", "Nice"). A persona line recurs ("Dino knows").

## What to copy, what to change

| Idea | For `kdp_longform` |
|---|---|
| Three-beat puzzle cycle with a silent timer | Copy. Make beat lengths config values in `config/video.toml`. |
| Intro states count and timer | Copy. Compute the count from the spec, never type it. |
| Mini-game every 6 to 8 puzzles | Copy the rhythm. Use only games the book data can supply, such as word search and odd word out. |
| 25 chapters, each 10 seconds or more | Copy. YouTube's chapter rules: first at 0:00, at least 3 chapters, each at least 10 seconds. |
| Varied prompt and praise lines | Copy as a pool of validated lines in the episode spec. |
| Naming brands, cartoon characters, movie voice clips | Do not copy. It is copyright and trademark risk. Answers must come from the book's `video_pack.json`. |
| Shout-outs to named commenters | Do not copy. The tool has no network access and no comment data. |
| Comment requests | Check audience. A `made_for_kids` episode has no comment prompt (domain rule). A kid-style host with comment requests suggests the channel is not set as made for kids. Check this in the niche worksheet. |

## Open questions for the owner

- Which mini-games suit word search books?
- Should the timer be 10 seconds for all puzzles, or vary by difficulty?
- Which engagement calls do you want, and where?

## YouTube Audio Library

- The owner downloads tracks and sound effects by hand in YouTube Studio. The app makes no network calls (domain rule).
- Put files in the audio folder. Add one `LICENCES.toml` entry per file before render. The licence gate refuses any file without an entry.
- Each entry records: track title, artist, source page, access date, licence terms, and attribution text if the track requires it.
- Some tracks require credit in the video description. Open each track's own licence text in Studio and record it. Do not assume.
- Use: a low-level music bed for timer phases, ducked under narration (audio duck schedule). Sound effects for tick, correct answer and transitions.
