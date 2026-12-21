# Object render plan for the Snowdrift video (ten puzzles)

Status 2026-12-21: a plan. Only the opening, suspect intro, puzzle 1 and its evidence line are
staged; every row for puzzles 2 to 10, the mini-games and the reveal is a proposal.

## How to read it

- **Size:** height in world units. On the 1080p screen it is `units × 1080 / camera height`: × 1.08
  beside a grid (camera 1000), × 1.3 in an evidence shot (820), × 1.7 in a close-up (640).
- **Angle:** all objects are straight-on side views, level. Tilts and bounces are done by code.
- **From:** `code` (trainprops.py or fx.py), `S1` (sheet1.jpg), `new` (needs a picture).
- **Room:** as `ROOMS` in make_project.py.

## Spoiler rules (every scene)

1. None of the five items is in anyone's hand before the evidence line that proves who carried it:
   Poker to the Cook after puzzle 2, Lantern to the Conductor after 3, Cane to the Colonel after 5.
2. The Violinist and the Porter never hold one of the five items. The script never gives them one.
3. Before the reveal nothing is raised or swung like a weapon, and the Colonel is not shown in the
   Baggage Car before the evidence line of puzzle 9.
4. A spotlight word's object appears only when the grid shows that word, so a room is not dressed
   with it beforehand. The five items on the introduction table are the one exception.
5. A mini-game word is not shown before its reveal: CINDER (after puzzle 2), DRILL (after 5), the
   row of LANTERNS (after 10), the ruled-out car (after 7).
6. Nothing from mystery 2, which stays in the book.

## Opening and introduction (staged)

| Scene | Object | Size | From | Extra states | If shown early |
|---|---|---|---|---|---|
| lounge | magnifier, held | 142 | code | huge eye at the lens (code) | no |
| suspects | violin case, held by the Violinist | 215 | S1 | none | no: it is that suspect's feature |
| suspects | luggage cart, beside the Porter | 250 | S1 | none | no |
| objects | lantern, scarf, poker, cane, tea tray on one table | 135 to 215 | code, code, code, S1, S1 | drop and bounce (code) | no: nobody is near them |

## Puzzles

"On found" objects pop up when the grid shows the word. "Gag" is optional decoration.

| # | Room | Object | Size | From | Extra states | If shown early |
|---|---|---|---|---|---|---|
| 1 | Dining | decanter, on found | 135 | code | none | gives DECANTER |
| 1 | Dining | napkin, on found | 85 | code | none | gives NAPKIN |
| 1 | Dining | plate, on found | 108 | code | none | gives PLATE |
| 1 | Dining | silver dome; biscuit under it (gag) | 110; 46 | code | dome closed and lifted | no |
| 1 | Dining | snowman outside (gag) | 280 | code | four distances | no |
| 1 | Dining | flour hand prints, evidence | 60 | code | appear one by one | points to the Cook |
| 2 | Dining | iron stove | 320 | new | door shut; fire is code | gives nothing, but not named FLUE early |
| 2 | Dining | stove flue pipe, on found | 260 | new | smoke is code | gives FLUE |
| 2 | Dining | kindling bundle, on found | 90 | new | none | gives KINDLING |
| 2 | Dining | coal shovel, on found | 170 | new | none | gives SHOVEL |
| 2 | Dining | poker in the Cook's hand, evidence | 215 | new | held | Cook carried the Poker |
| 3 | Lounge | wall bracket, on found | 120 | new | none | gives BRACKET |
| 3 | Lounge | gaslight, on found | 160 | new | unlit and lit (glow is code) | gives GASLIGHT |
| 3 | Lounge | pool of lamplight, on found | n/a | code | fades in | gives LAMPLIGHT |
| 3 | Lounge | lantern in the Conductor's hand, evidence | 180 | code | held, flame flickers | Conductor carried the Lantern |
| 4 | Sleeper | flannel, folded, on found | 90 | new | none | gives FLANNEL |
| 4 | Sleeper | pair of gloves, on found | 80 | new | none | gives GLOVES |
| 4 | Sleeper | scarf, on found | 110 | new | on a hook for the evidence shot, clean | gives SCARF |
| 5 | Lounge | bugle, on found | 100 | new | none | gives BUGLE |
| 5 | Lounge | cane, on found | 215 | S1 | stands upright | gives CANE |
| 5 | Lounge | MARCHING: the detective marches, no object | | code | | gives MARCHING |
| 5 | Lounge | cane in the Colonel's hand, evidence | 215 | S1 | upright, never raised | half the solution |
| 6 | Lounge | ashes, soot, embers, on found | n/a | code | puff | give ASHES, SOOT |
| 6 | Lounge | iron grate (IRONWORK), on found | 130 | new | none | gives IRONWORK |
| 6 | Lounge | poker in its stand, evidence | 215 | new | cold, no glow | ruled out as weapon |
| 7 | Engine | brake lever, on found | 200 | new | released and pulled | gives BRAKE |
| 7 | Engine | coupling, on found | 100 | new | none | gives COUPLING |
| 7 | Engine | piston, on found | 120 | new | code slides it | gives PISTON |
| 8 | Dining | crumpet, sandwich, on found | 60, 70 | new | none | give CRUMPET, SANDWICH |
| 8 | Dining | saucer, on found | 40 | new | none | gives SAUCER |
| 8 | Dining | tea tray with teapot, evidence | 135 | S1 | untouched, steam is code | ruled out as weapon |
| 9 | Baggage | bundle, crate, holdall, on found | 110, 160, 120 | new | none | give BUNDLE, CRATE, HOLDALL |
| 9 | Baggage | trunk with a chalk mark, evidence | 180 | new | mark appears (code) | points to the Colonel |
| 10 | Engine | flag, on found | 180 | new | code waves it | gives FLAG |
| 10 | Engine | ticket punch, on found | 80 | new | open and shut | gives PUNCH |
| 10 | Engine | semaphore arm, on found | 300 | new | arm up and down (two parts) | gives SEMAPHORE |

## Mini-games, hunch and reveal

| Part | Objects | Spoiler care |
|---|---|---|
| Missing letters (after 2) | a cinder in the stove, after the reveal line | CINDER |
| Coordinate (after 5) | a drum stick or marching feet, not a drill tool | DRILL |
| Which room (after 7) | the train from outside, cab crossed out after the reveal line | the ruled-out car |
| Scrambled (after 10) | a row of lanterns, after the reveal line | LANTERNS; they say nothing about the Conductor |
| Hunch (after 2) | no object in the Violinist's hand | rule 2 |
| Reveal | the five items again; cane with the Colonel in the Baggage Car | only after "So it's the Colonel" |

## Sheets still needed

Code drawings stay for moving or glowing things and as the fallback for every missing picture.

| Sheet | Objects |
|---|---|
| 1b | scarf, poker (redo), decanter, napkin, kindling bundle, coal shovel |
| 2 | iron stove, flue pipe, wall bracket, gaslight, folded flannel, gloves |
| 3 | bugle, iron grate, brake lever, coupling, piston, ticket punch |
| 4 | crumpet, sandwich, saucer, bundle, crate, holdall |
| 5 | chalked trunk, flag, semaphore post, semaphore arm |
