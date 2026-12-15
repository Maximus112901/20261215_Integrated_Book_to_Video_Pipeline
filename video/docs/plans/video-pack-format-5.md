# Plan: video pack format 5

Approved and built 2026-12-08. The choices and their reasons are in [ADR 0019](../decisions/0019-video-pack-format-5.md).

## Built

1. Loader: format 5, the companion dog, backgrounds and `video_use`.
2. Licence gate and art library: the format 5 picture check, the dog and the case rooms.
3. Figure composer: a figure with no expression.
4. Room composer: figures placed on a case room.
5. Themed case screens: the room as the backdrop and the pack's dog on the title card and two clue scenes.

## What the pack lacks

- Figure positions, a floor line, the scale of the detective against the dog, and the direction each figure faces.
- A pointer from `case_art` to the factory's approval record (`video/LICENCES.toml`).
- A licence entry for a background PNG, or a record that ties it to its SVG.
- A pose that uses the dog's `eyes_closed` part. A blink is our own choice.

## Open

- The detective and the dog do not stand on the room's floor line. The pack gives none, and the screens keep their own positions.
- The dog holds one pose per video. Its other five poses are not used.
- `room_composer.py` has no caller outside its tests.
