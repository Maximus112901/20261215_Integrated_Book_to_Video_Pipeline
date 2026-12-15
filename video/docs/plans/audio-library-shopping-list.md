# Audio library shopping list

For the owner. Written 2026-12-06. The agent has not opened YouTube's audio library. Search terms are suggestions. Download two or three extra files per type so you and the agent can choose.

## Record for each file

1. File name on disk.
2. Track name and artist.
3. Link to the page where you found it.
4. Does the page say the track needs attribution? Yes or no. Copy the attribution text if yes.
5. Date you downloaded it.

The agent reads the library's terms in run 11 and records the access date in the folder's `LICENCES.toml`. The render refuses any file without that entry. Any attribution goes into `description.md`.

## Music tab

Choose instrumental tracks with no vocals. Filter by mood (for example Dark, Mysterious or Calm) and genre (for example Cinematic or Jazz).

| Use | Count | What to look for |
|---|---|---|
| Round bed under narration | 2 | Calm and low-energy. Quiet melody. 2 to 4 min. Loops cleanly. Two beds avoid one loop for 24 min |
| Opening and "Who did it?" | 1 | Mysterious. Builds tension |
| Solution and culprit reveal | 1 | Dramatic, then resolves |
| Outro | 1 | Lighter and friendly |

## Sound effects tab

| Use | Count | Search terms |
|---|---|---|
| Found-word tick | 2 to 3 | click, tick, pop, pencil |
| Word reveal chime | 2 | ding, chime, success |
| Page turn | 2 | page turn, paper |
| Countdown clock | 1, 10 s or longer | clock ticking |
| Transition | 2 | whoosh, swoosh |
| Culprit sting and "Who did it?" hit | 2 | sting, dramatic hit, suspense |
| Wrong answer (break games) | 1 | buzzer, wrong |
| Rain or room ambience loop | 1 | rain, room tone |
| Scene extras (optional) | 2 to 3 | door creak, footsteps, pen scratch |

Total: about 5 music tracks and 15 to 20 effects. The "boom" and "pow" gag words are spoken by the voice, so they need no file.

## Where files go

Put music in `input/audio/beds/` and effects in `input/audio/foley/`. Do not write `LICENCES.toml` entries yourself. The agent writes them in run 11.
