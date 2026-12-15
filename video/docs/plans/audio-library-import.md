# Plan: import the YouTube Audio Library tracks (Slice)

Status: built 2026-12-07 (run 11). Written 2026-12-06. The built version differs in places: it converts each file to a WAV, the credit goes to `description.md` as a Music block, and stingers are keyed by chapter title. Run 11, Slice (a). It needs owner stop A first: the owner downloads the files from [audio-library-shopping-list.md](audio-library-shopping-list.md) into `input/audio/youtube_audio_library/` and records the facts the list asks for.

## Size

Slice. It uses the existing licence gate, the existing mix and the existing config. It adds no dependency and no stored format. It does not change a domain rule.

## Does

The owner drops downloaded tracks and sound effects in a folder. One command records their licence entries. The mix then uses them as the bed, the stingers and the effects. The attribution text that a track needs goes into `description.md` of each video that uses the track.

## Facts the agent checks in run 11 (not known today)

1. The Audio Library terms of use. The agent opens the page and records its URL and the access date. It must confirm that the tracks may sit in a monetized video on the owner's own channel.
2. Each track's attribution rule, as the owner recorded it. The agent does not guess one.
3. Whether the terms allow a track to be edited, looped or layered under speech.

If the terms forbid any of these uses, the agent stops that file and reports. The render keeps refusing a file without an entry.

## Steps

1. **Entries.** A new command `import-audio` reads a small `input/audio/youtube_audio_library/sources.toml` that the owner fills in. It has one table per file: track name, artist, link, attribution text (empty if none), download date. The command writes `LICENCES.toml` in that folder with `commercial_use = true` only if the owner's record says no restriction applies. It also writes the access date of the terms page. The command never downloads.
2. **Slots.** `config/audio.toml` gets named slots: `bed_files` (two beds, played in turn), `opening_file`, `reveal_file`, `outro_file` and the effect files. Each has a level in dB. The slot names replace the single `bed_file` key. The old key keeps working until the first final video, then it goes.
3. **Effects unmuted.** The `foley_db` values change from `-120.0` to start levels, chosen by the owner's ear at stop B. The agent starts with the old values: tick -14, chime -10, page -16, clock -20.
4. **Attribution.** The episode output writer adds a "Music" block to `description.md` with each used track's attribution text. A track with no attribution text adds no line.
5. **Loop.** Each bed crossfades into the next one. The cross-fade length already exists as `bed_crossfade_s`.

## Owner decisions (2026-12-07)

1. **Folders:** the files stay in `input/audio/beds/` and `input/audio/foley/`. The records go in a `sources.toml` next to each `LICENCES.toml`, not in `youtube_audio_library/`. This replaces step 1's folder.
2. **Music:** beds are "Calm ambient music" and "Silent Partner - Calm". Opening and "Who did it?" is "Mysterious Strange Things". Reveal is "Dramatic Swarm". Outro is "Friendly Dance".
3. **Effects:** tick is "Pen Clicking", page turn is "Paper Folding", chime is "Magic Chime", clock is "Clock Ticking". The other effect files stay unused.
4. **Still needed:** track name, link, attribution text and download date for each used file.

## Tests

- Thorough: the `sources.toml` parser (a missing field, an unknown key, an empty attribution), the licence write, the refusal of a file with no entry, and the attribution block (one track with text, one without).
- Light: one smoke test that the mix accepts two bed slots.
- None: levels and file names in config.
- Fixtures: tiny generated WAV files in a temp folder. No real library track enters the repository.

## Not doing

- No download inside the app. No network call.
- No music selection by the agent. The owner picks the tracks.
- No onomatopoeia effects. They are not on the path to the first video.

## Accept

`import-audio` writes a `LICENCES.toml`. A render with the new slots passes the licence gate, and `description.md` lists the needed attribution. The owner listens at stop B and picks the levels.

## Risks

- The terms may change. The access date in `LICENCES.toml` records which version the agent read.
- A track may be claimed by Content ID. The owner learns this only after upload. The tool cannot check it.
