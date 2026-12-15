# Word Search Faceless YouTube Channel: Requirements

Add a requirement only for a lasting contract: behaviour that other parts of the system or the owner rely on. When to write it: [CLAUDE.md](../CLAUDE.md#workflow-three-sizes-of-change).

## Functional requirements

| ID | Requirement | Acceptance |
|---|---|---|
| FR-01 | `check-pack` validates a format 2 or 3 `video_pack.json`, or a folder of format 3 case packs, and exits 1 with a JSON path for each fault it finds. It rejects duplicate keys, a wrong version, and any placement whose cells do not spell its word. An unknown key is a warning. | `python -m kdp_longform check-pack tests\fixtures\pack\video_pack.json` exits 0 |
| FR-02 | `import-book` copies a valid pack and its assets into `input/books/<slug>/` only. It checks each asset hash. It refuses to replace an imported book without `--force`. A failure leaves no partial book. | Run it twice on the fixture: the second run exits 1 |
| FR-03 | The loader rejects a case file grid whose unused cells do not spell the clue, or whose missing word is placed or readable. It rejects a story that does not match its puzzles or contradicts itself ([ARCHITECTURE §3](ARCHITECTURE.md#3-data-and-stored-formats)). | `check-pack` passes on `tests\fixtures\video_pack\story_v2.video_pack.json` and exits 1 after one clue letter changes |
| FR-04 | `check-pack` lists each mystery and its puzzles. It prints no solution, hint, clue or finale text for a valid pack. | Test `test_check_pack_lists_mysteries_without_spoilers` |
| FR-05 | A case file round highlights every placed word and never the missing word. Its clue reveal lights exactly the cells that spell the pack's clue, in reading order, and the sentence on screen matches the lit cells. | Test `test_lit_cells_spell_the_shown_sentence_at_every_moment` |
| FR-06 | A case file video shows one mystery. Its spec rounds are exactly that mystery's puzzles in book order. The third hint and the reveal text appear only on the solution screen. | Test `test_nothing_gives_the_answer_away_and_no_other_story_enters` |
| FR-07 | The case board crosses out a name only for a `not_culprit`, `not_weapon` or `not_scene` fact. It deduces nothing. | Test `test_only_the_three_not_facts_cross_out_a_name` |
| FR-08 | The narrator speaks only the approved spec's lines and sound words and the pack's story text, unchanged, in video order. A sound word never talks over a narration line. A solve window never stretches for speech: a line that does not fit fails `generate` and names its puzzle. | Tests `test_the_narrator_says_the_lines_and_the_pack_text_in_video_order` and `test_a_line_too_long_for_the_solve_window_names_itself`, `test_a_sound_word_never_talks_over_the_narrator` |
| FR-09 | `generate` refuses a model file, foley or bed with no `LICENCES.toml` entry, and a model file whose SHA-256 differs from `config/audio.toml`. | Tests `test_the_licence_gate_refuses_unlisted_missing_and_non_commercial_files` and `test_the_model_must_be_listed_and_match_its_pinned_hash` |
| FR-10 | The loader accepts `licence: null` on `assets.cover_pdf` only, and warns. The `licence` key is required on every asset. `import-book` copies that cover, checks its hash and copies no licence file for it. | Tests `test_cover_pdf_licence_may_be_null_and_warns`, `test_only_the_cover_pdf_may_have_a_null_licence` and `test_cover_without_a_licence_is_copied_and_hash_checked` |
| FR-11 | For a format 3 case book, `import-book` stores every case pack or none. It rejects packs that differ in book data, export hashes or cover, a missing case pack, and a `case` block that disagrees with its story. The filmed cases, the book-only count, the on-screen counts and the Amazon link (when `config/upload.toml` has none) come from the packs. `release` states that it cannot check a script for names of book-only cases ([ADR 0017](decisions/0017-video-pack-format-3.md)). | Tests in `tests/test_video_pack_v3.py` |
| FR-12 | The tool reads video pack formats 2 to 6: the companion dog, the case rooms and `video_use`. A picture with `video_use` false is not used. A room must match its hash and be 1920x1080. Each dog pose drawn from the parts matches the factory's sheet. | Tests in `tests/test_video_pack_v5.py` |
| FR-13 | In a themed case video the characters move and the detective's feet never slide. A spec may name the face and pose of each clue scene, and a name the rig lacks is rejected. Suspect cards move alike, whatever the solution is. | Tests in `tests/test_acting.py` |
| FR-14 | The changed letters of "spot the difference" spell the spec's word in reading order. The word is placed in that puzzle and gives away no part of the answer. | Tests in `tests/test_case_variety.py` |
| FR-15 | A format 3 packaging file names 2 or 3 rows of the swipe file. `release` stops on a row that does not exist, and warns when a winner waits for a remix. | Tests in `tests/test_outliers.py` |
| FR-16 | A spec with a `cold_open` block opens on the crime scene (ADR 0022): the culprit's head outline in darkness, a prop that falls, never a person. The outline fits the culprit and 1 or 2 other suspects, and a clue narrows them. The flash, the board card and the replay come back later. `release` FAILs on each fault the brief lists. | Tests in `tests/test_cold_open.py` |

## Non-functional requirements

| ID | Requirement | Acceptance |
|---|---|---|
| NFR-01 | The tool never writes into the KDP project. | `import-book` leaves the source folder unchanged (test `test_import_never_writes_into_the_source_folder`) |
