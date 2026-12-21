# The Snowdrift Express: case sheet v2 (factory rules)

Date: 2026-12-21. Replaces the case sheet in the first draft script. Checked with the shared solver `contract/pack_contract/mystery_solver.py` in this session. Not yet loaded through the book factory, and no story pack for the train exists yet.

## Why v1 could not load

The factory's solver has seven clue kinds: `at`, `not_at`, `carried`, `not_carried`, `not_scene`, `not_weapon`, `not_culprit`. Each suspect is in a different place and holds a different item, so no two suspects share a car. Draft v1 used shared cars, "the killer was alone" and "an item was in a car". None of those exist in the solver.

## Board (unchanged names)

- Suspects: The Conductor, The Cook, The Violinist, The Colonel, The Porter
- Places: Engine Cab, Dining Car, Lounge Car, Sleeper Car, Baggage Car
- Items: Lantern, Scarf, Poker, Cane, Tea Tray
- Solution: culprit The Colonel, place Baggage Car, item Cane.
- Rules for the viewer (replace H8): everyone was in a different car and carried a different item. The crime happened in one car, with one of the items.

## The 10 clues, in order

Wording is wintermere.v2's templates. The train pack would need its own, so the sentences may change slightly.

| # | Fact | Clue text | Role |
|---|---|---|---|
| 1 | at Cook, Dining Car | The Cook was in the Dining Car. | places the Cook |
| 2 | carried Cook, Poker | The Cook carried the Poker. | **red herring** (a poker sounds like a weapon) |
| 3 | carried Conductor, Lantern | The Conductor carried the Lantern. | |
| 4 | not_weapon Scarf | The Scarf was not used. | |
| 5 | carried Colonel, Cane | The Colonel carried the Cane. | |
| 6 | not_weapon Poker | The Poker was not used. | the herring dies here |
| 7 | not_scene Engine Cab | Nothing happened in the Engine Cab. | |
| 8 | not_weapon Tea Tray | The Tea Tray was not used. | leaves only the Lantern and the Cane |
| 9 | at Colonel, Baggage Car | The Colonel was in the Baggage Car. | |
| 10 | at Conductor, Engine Cab | The Conductor was in the Engine Cab. | **clears the hunch suspect** |

The act break comes after clue 5.

## What the solver says (run in this session)

- All 10 clues leave exactly one answer: Colonel, Baggage Car, Cane.
- No single clue gives the culprit alone.
- Clue 2 passes the herring check: it points at an innocent suspect, and without it the other nine still give the Colonel alone.
- Suspects still possible after each clue: 1 to 5 all five; 6 to 7 Conductor, Colonel, Porter, Violinist; 8 to 9 Conductor, Colonel; 10 Colonel.
- Seven clues are needed (3 to 8 and 10, counting from 1). The rest are context.

## Deduction, in order

1. Clues 2 and 6: the Cook carried the Poker, and the Poker was not used. The Cook is innocent.
2. Clues 4 and 8: the Scarf and the Tea Tray were not used. The weapon is the Lantern or the Cane.
3. Clues 3 and 5: the Conductor carried the Lantern and the Colonel carried the Cane. The killer is the Conductor or the Colonel.
4. Clues 7 and 10: nothing happened in the Engine Cab, and the Conductor was there. The Conductor is innocent.
5. Clue 9 (with 5): the Colonel, in the Baggage Car, with the Cane.

## Hunch

The Conductor, innocent. Nothing on the board puts him anywhere until clue 10, so "Nothing on my board puts him anywhere yet" stays true through puzzle 9. Clue 10 kills the hunch on screen at puzzle 10.

## What changes in the draft script

The skeleton, scenes, idle directions, mini-games and puzzle words for puzzles 5 to 10 (except evidence beats) can stay. These need rewriting:
- H8 (rules).
- All ten evidence beats P1-evid to P10-evid, and P3-evid1 to evid3, which used shared cars.
- AB1 (the act break recap), P8-note, T1 to T3 and RV1 to RV6.
- Some of the puzzle words, because the missing word must be a word of the new clue (for example puzzle 3 DINING no longer has a clue).

## Not done

- No story pack for the train, no book, no pack export, no lint run.
- The puzzle words and timed words are not yet checked against the factory's grid builder.
