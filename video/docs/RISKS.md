# Word Search Faceless YouTube Channel: Risks

Risks to the project and how each is handled. Status lives in [ROADMAP.md](../../docs/ROADMAP.md).

| Risk | Impact | Mitigation | State |
|---|---|---|---|
| YouTube rejects the channel as inauthentic or repetitive content. Its policy names "image slideshows, templated storylines" with little narrative, and AI content from generic templates [1]. The reused-content rule applies to the whole channel [1]. | No monetization for the whole channel | Original per-episode narration with commentary; a variation check across episodes; distinct skins and beds; Phase 0 research | Open |
| Model-written word facts are wrong | Viewer trust; corrections | The owner reviews each script before render | Open |
| Music or ambient beds get Content ID claims | Revenue goes to the claimant | The licence gate; beds with clear commercial licences | Open |
| Motion fatigue over 30 min | Viewers leave | Zoom and speed caps in config; drift, not constant pans; owner review of M2 output | Open |
| A round looks like a still image when the camera holds still, because few other elements move yet (ADR 0008) | Viewers leave; the channel looks like a slideshow [1] | The timer and reveals move today. Animated characters come later. The owner judges the next render. The drift can return with `drift_amplitude_px` | Open |
| Long render times | Slow iteration | 2x layer cache, parallel segments, segment cache, optional NVENC; measured in M2 | Open |
| `video_pack.json` drifts between the two repos | Wrong or failed reveals | `format_version`, strict validation, one shared fixture (ADR 0002) | Open |
| PyMuPDF is AGPL or commercial [8] | Licence obligations if the code is ever conveyed or run as a network service [13] | Owner accepted for local, unshared use (ADR 0001); revisit before sharing this repo | Accepted |
| The local TTS model or voice does not allow commercial use | Cannot monetize narrated videos | ADR 0003: Kokoro-82M weights and voices are Apache-2.0 [34]. Open gap: its training data includes synthetic audio from closed TTS providers, whose terms are not known here | Reduced |
| Loudness target unverified: no primary source for YouTube's playback level [45] | Videos may play quieter or be turned down | `config/audio.toml` target −14 LUFS is a start value. Reaching it needs about 7 dB of peak limiting on speech; the owner judges the sound | Open |
| AI-use disclosure is answered wrongly | Label added by YouTube, or YPP action [2] | `upload_notes.md` suggests an answer with its reason; the owner decides | Open |
| Quiz videos give away the book's puzzles | Fewer book sales | A cap on printed grids per book, counted by `generate`; extra video grids (ADR 0005, ADR 0015) | Open |
| Quiz timers are unfair; the starting values are untested [17] | Viewers leave | Config values; the owner watches Q3 output and tunes them | Open |
| Quiz videos look templated despite style packs [1] | No monetization | Reviewed text per episode; phrase banks; history warning | Open |
| The channel or a video counts as made for kids, which turns comments off [19] | Comment prompts fail; no personalized ads | A required `audience` field; the owner reads YouTube's guidance before the first upload | Open |
| A model-written clue is wrong, or `odd_word_out` has two answers | Viewer trust | Strict checks; the owner approves each spec | Open |
| A case file video is mostly silent puzzles and story cards, and six mysteries share one structure [1] | No monetization | No upload before narration; reviewed commentary per episode (ADR 0009) | Open |
| A case file video gives away one mystery, with the same clue sentences as the printed book | Fewer book sales | One mystery per video; the finale is never shown (ADR 0009) | Accepted |
| Case file timers (60 and 90 s) are untested [32] | Viewers leave | Config values; the owner watches the first draft | Open |
| The ghost dog book art involves a local image model and counts as AI-generated. The factory has not checked that its licence and likeness records cover video use (factory report, 2026-12-05) | A video uses art without the right to, or the AI-use disclosure is wrong | Art is on by default since 2026-12-06 (ART-A, ART-B). The licence gate checks each file against its record, but nothing verifies that the records cover video use, so that stays open. A cover is cleared by the entry for its art, because the factory lists no entry for the PDF (ADR 0010). The render report names every art file and says the AI-use disclosure may not apply to non-realistic art. The owner decides at upload. `--no-art` or `enabled = false` turns art off | Open |
| HyperFrames and GSAP-era releases move fast (0.9.106 to 0.10.15 in 6 days), so a new release may change output or network behaviour | A broken or non-repeatable scene | Exact pin, scene check before an upgrade, the offline render once (ADR 0011) | Open |
| The factory's licence and likeness records may not cover video use of the character parts | Cannot publish scenes | The gate needs `video_use = true` and the owner's `unlike` record on the full file | Open |
| A format 5 case picture is cleared for video by the pack's own `video_use` flag, which this tool does not check against the approval | A video uses a picture that the owner did not approve | The factory refuses a case with no approval (its ADR 0042). A record with `video_use = false` still refuses (ADR 0019) | Accepted |
| A new look per case may not count as varied content: the policy asks for varied substance and names no visual feature [62] | No monetization | New cases, new narration and different mini games per video, plus the look (ADR 0016). `release` shows frames beside the previous video | Open |
| The same cold open shape in every video may read as a templated storyline [1] [54] (ADR 0022) | No monetization | Each cold open has its own room, prop, caption, lines and detail. The owner reviews retention after 5 cold open videos (BACKLOG) and decides whether to keep it | Open |

References: [docs/REFERENCES.md](REFERENCES.md).
