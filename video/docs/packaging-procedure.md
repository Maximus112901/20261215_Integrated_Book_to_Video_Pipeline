# Packaging a case video

Do these steps in this order ([ADR 0020](decisions/0020-living-scenes-and-outlier-packaging.md)).

1. Choose the case theme.
2. Check demand.
3. Write 3 titles and the thumbnail plan.
4. Tell the owner if no option is strong.
5. Write the script.

## One viewer

The channel serves one viewer: a person who might buy a murder mystery puzzle book. When you suggest a case theme or an idea from another niche, drop each idea that pulls in other viewers. Examples are generic emoji quizzes, content for children and shock true crime. Do not borrow from such a swipe row.

## Every visual helps

Keep a scene, an animation or an effect only if it helps the viewer follow the case, see a clue or play the round. Cut one that only moves. Note the cut in the QA report. The variety rules win over this one.

## Swipe file

[metadata/outlier-swipe.csv](../metadata/outlier-swipe.csv) holds videos of other channels. An outlier has at least 1.5 times the usual views of its channel.

- The owner adds rows by hand. Never invent a row.
- Add rows only at the end. A row number identifies a row. Row 1 is the first row under the header.
- The channels need not publish word search videos.

## Demand check

Count the rows on the case theme or a close one. Write this line in `cases/<case_slug>/brief.md`:

> Demand check: N outliers on this theme in the swipe file (rows ...).

No outlier is a warning of low interest. Say so, and suggest a theme that has outliers. Do not block the video, because book rotation may need this case.

## Titles and thumbnail

1. Pick 2 or 3 swipe rows.
2. Take one piece from each row, such as a title shape, a layout or a text placement.
3. Never copy a whole title or thumbnail.
4. Name the rows in `borrowed_from` of the packaging file. A `took` text holds no semicolon.

A title stays true to the video. Do not use a fail rate such as "99% fail". The variety rules in `config/release.toml` come first.

```json
"borrowed_from": [
  {"row": 13, "took": "title shape"},
  {"row": 15, "took": "calm tone"}
]
```

## Title rules

From a flop-rate check of 3,095 uploads of 88 puzzle and mystery channels (YouTube Data API, December 2026, supplied by the owner). `release` checks these with the lists in `[title]` of `config/release.toml`.

1. Each title has exactly one difficulty word: Hard, Tricky, Impossible, Tough or Extreme. The default title never repeats the word of the last video.
2. A title never ends on "?". After a question come " | " and a tag that holds the difficulty word.
3. Option A is `Can You Solve [the <Case Name> Murder | This Murder]? | <Difficulty> <tail>`. Rotate the tails.
4. "Word search" goes only after " | ".
5. At most 1 of the 3 options has an elite tag ("Only 1%", "Only a Genius", "Only Real Detectives"). An elite default title appears on at most 1 of every 3 videos. Prefer "Only Real Detectives". A broken limit is a warning.
6. A number is optional. Use one only when it means something about the case, such as "10 Clues, 1 Killer".
7. A title has at most 60 characters. A question ends inside the first 40.

With the name of the case, option A fits 60 characters only for a name of up to about 9 letters. Use "This Murder" for a longer name.

## Remix our winners

A video wins when its `views_7d` is at least 1.5 times the average of the 5 videos before it. `release` writes `winner` in `output/packaging-log.csv`.

The numbers above are in `[outliers]` of `config/release.toml`.

When a winner has no remix in the last 3 videos:

1. Make one title option reuse its title shape and hook, with the words of the new case.
2. Make the thumbnail plan reuse its layout, with the new grid word, hue and face.
3. Add `"remix": "<book slug>/<episode>"` to the packaging file.

Only the packaging is reused. The story and the puzzles are new. `release` warns when a waiting winner has no remix.
