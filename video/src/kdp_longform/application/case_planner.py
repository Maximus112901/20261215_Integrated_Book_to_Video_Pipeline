"""Turns a case file episode spec into segments and chapters. Plans only, never draws.

All story text is the pack's, unchanged. Chapter titles are fixed labels, so none of them can
name the culprit, place or item.
"""

import dataclasses
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from pack_contract.book import Book

from kdp_longform.application.acts_planner import ScreenKit, plan_ending, plan_opening
from kdp_longform.application.case_break import odd_one_out_index
from kdp_longform.application.case_round import find_mystery, plan_case_round
from kdp_longform.application.chapters import check_chapters
from kdp_longform.application.mini_games import build_game
from kdp_longform.application.speech import SpeechClip, SpeechSynth
from kdp_longform.domain.case_board import board_clues, clue_subjects
from kdp_longform.domain.case_episode import (
    BEAT_RETOLD_PREFIX,
    BreakChoice,
    CaseEpisodeSpec,
    CaseRoundChoice,
    RevealChoice,
)
from kdp_longform.domain.case_round import (
    CaseRoundPlan,
    reading_seconds,
    with_spotlight_reveals,
)
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.character_scene import CharacterScenePlan
from kdp_longform.domain.cold_open_facts import FAKE_OUT, SILHOUETTE_PARTS, ColdOpenFacts
from kdp_longform.domain.cold_open_mask import check_mask, shown_parts
from kdp_longform.domain.cold_open_plan import (
    FLASH,
    MASKED,
    REMEMBER_TITLE,
    UNMASKED,
    PovColdOpenPlan,
)
from kdp_longform.domain.cold_open_timeline import (
    location_card_line,
    place_lines,
    pov_length_s,
    sound_cues,
)
from kdp_longform.domain.coordinate_round import (
    CoordinateRoundPlan,
    plan_coordinate_round,
    with_reveal,
)
from kdp_longform.domain.episode_plan import (
    Chapter,
    EpisodePlan,
    SegmentSpec,
    round_parts,
    whole_frames,
)
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.mini_game import GAME_TITLES, MAX_GAME_S
from kdp_longform.domain.narration import (
    CHIME,
    CLOCK,
    PAGE,
    TICK,
    Cue,
    SoundEvent,
    gap_factor,
    pause_after_s,
    punctuation_pause_s,
)
from kdp_longform.domain.pose import SIDES, motif_puzzles, pose_sequence
from kdp_longform.domain.score import ask_line, rank_lines
from kdp_longform.domain.settings import (
    CaseEpisodeSettings,
    CaseRoundSettings,
    NarrationSettings,
    VideoSettings,
)

COLD_OPEN_QUESTION = "Who is the killer?"
ROADMAP_TITLE = "The plan"
RANKS_TITLE = "Your detective rank"
BOARD_TITLE = "Case board"
MENTION_TITLE = "The book"
END_TITLE = "More cases"
COORDINATE_TITLE = "Coordinate round"
WHO_TITLE = "Who did it?"
REVEAL_TITLE = "The reveal"
FIGURE_TITLE = "The figure"  # the unmasked replay after the vote (ADR 0023)
ODD_TITLE = "Odd one out"
ODD_SUBTITLE = "Which word is not in the puzzle you just solved?"
SHOWN_HINTS = 2  # the third hint states the answer and heads the solution


PLAYED_BEATS = ("opening", "discovery")


@dataclass(frozen=True)
class Voiceover:
    """Narration for the planner: where lines sit, and how long each line takes to say."""

    settings: NarrationSettings
    speech_s: Callable[[str], float]  # measured clip length, or an estimate for `plan`
    # A dry run only collects the lines. Its lengths are zero, so it cannot judge the chapters.
    dry: bool = False


def spoken_texts(
    spec: CaseEpisodeSpec,
    book: Book,
    timings: CaseRoundSettings,
    screens: CaseEpisodeSettings,
    settings: VideoSettings,
    narration: NarrationSettings,
    until_puzzle: int | None = None,
    promote: bool = False,
    themed: bool = False,
    pov_facts: ColdOpenFacts | None = None,
) -> list[str]:
    """Every text the narrator says, in video order, without repeats. A dry run of the planner
    with silent lines finds them, so this list can never drift from the plan."""
    dry = plan_case_episode(
        spec,
        book,
        timings,
        screens,
        settings,
        Voiceover(narration, lambda text: 0.0, dry=True),
        promote=promote,
        until_puzzle=until_puzzle,
        themed=themed,
        pov_facts=pov_facts,
    )
    return list(dict.fromkeys(cue.text for cue in dry.cues))


def voice_lines(
    spec: CaseEpisodeSpec,
    book: Book,
    timings: CaseRoundSettings,
    screens: CaseEpisodeSettings,
    settings: VideoSettings,
    narration: NarrationSettings,
    synth: SpeechSynth,
    until_puzzle: int | None = None,
    promote: bool = False,
    themed: bool = False,
    pov_facts: ColdOpenFacts | None = None,
) -> tuple[dict[str, SpeechClip], Voiceover]:
    """Synthesize every line once, so the plan can use the measured lengths."""
    texts = spoken_texts(
        spec,
        book,
        timings,
        screens,
        settings,
        narration,
        until_puzzle,
        promote,
        themed,
        pov_facts,
    )
    clips = {text: synth.clip(text) for text in texts}
    lengths = {text: clip.duration_s for text, clip in clips.items()}
    return clips, Voiceover(narration, lengths.__getitem__)


def plan_case_episode(
    spec: CaseEpisodeSpec,
    book: Book,
    timings: CaseRoundSettings,
    screens: CaseEpisodeSettings,
    settings: VideoSettings,
    voiceover: Voiceover | None = None,
    promote: bool = False,
    scenes: bool = False,
    until_puzzle: int | None = None,
    themed: bool = False,
    pov_facts: ColdOpenFacts | None = None,
) -> EpisodePlan:
    """A spec with a `pov_cold_open` block (ADR 0023) opens with the killer's POV cold open
    instead of the question screen and the told story, and needs its fact sheet (`pov_facts`,
    read from `case-<nnn>-cold-open.md` beside the pack). The same beats return unmasked at
    the solution, and a beat-7 still flashes at the middle puzzle.

    With `themed` (the case has a `theme.json`, ADR 0016) the case note after each puzzle
    plays over its own scene, and the detective enters the opening from one side.

    Without `voiceover` the plan is silent: no cue, and screens last their reading time.

    With `promote` the plan adds a book mention after the solution and an end screen. Both draw
    the book's cover, so the caller sets `promote` only for a book with a cleared cover. The
    mention says the spec's `teaser_book` line. With no cover the closing screen says it.

    With `scenes` a character scene (ADR 0011) says the welcome after the cold open, and another
    says the sign-off before the end screen (ADR 0021). A scene adds no text: with no line it is
    silent. The caller sets `scenes` only for a book with a cleared rig.

    With `until_puzzle` the plan stops after that puzzle of the video (1 is the first) and its
    break games. It has no solution and no outro, so it is a short draft to check sound and
    narration. The chapter rules do not apply to it, and the caller never renders it as final."""
    if until_puzzle is not None and not 1 <= until_puzzle <= len(spec.rounds):
        raise PlanError(f"the video has puzzles 1 to {len(spec.rounds)}, not {until_puzzle}")
    for item in spec.moments:  # never drop a moment without a word
        if spec.acts is None or item.beat not in PLAYED_BEATS:
            raise PlanError(
                f"moment {item.moment_id}: only the beats {', '.join(PLAYED_BEATS)} of the acts "
                "structure play a moment"
            )
    mystery, puzzles = find_mystery(book, spec.mystery)
    names = (mystery.suspects, mystery.places, mystery.items)
    clues = board_clues(mystery.clues, [puzzle.case.clue for puzzle in puzzles])
    # The acts structure shows every item from the first board (ADR 0027).
    item_unlocks = tuple(None if spec.acts else mystery.unlock_clue(item) for item in mystery.items)
    port = mystery.port
    fps = settings.stage.fps
    cold = _pov_cold_open_plan(spec, mystery, pov_facts, settings)
    segments: list[SegmentSpec] = []
    chapters: list[Chapter] = []
    cues: list[Cue] = []
    sounds: list[SoundEvent] = []

    backdrop = 0  # the case backdrop behind the segments that follow
    opening_side = SIDES[spec.seed % len(SIDES)]

    def now() -> float:
        return sum(segment.frames for segment in segments) / fps

    def chapter(title: str) -> None:
        chapters.append(Chapter(now(), title))

    def speak(texts: Sequence[str], offset_s: float = 0.0) -> float:
        """Queue lines one after another from `offset_s` into the next segment.
        Returns the time from `offset_s` to the end of the tail, or 0 with nothing to say."""
        said = [text for text in texts if text]
        if voiceover is None or not said:
            return 0.0
        timing = voiceover.settings
        at = now() + offset_s + timing.lead_s
        for i, text in enumerate(said):
            duration = voiceover.speech_s(text)
            cues.append(Cue(at, text, duration))
            # A marked pause adds silence after the line. It also lengthens the tail of the last.
            gap_s = timing.gap_s * (1 + timing.gap_jitter * gap_factor(text))
            gap_s += punctuation_pause_s(text, timing.punctuation_pauses)
            at += duration + pause_after_s(text) + (gap_s if i < len(said) - 1 else 0.0)
        return at + timing.tail_s - now() - offset_s

    def effect(sound: str, at: float, narration: Sequence[Cue] = ()) -> float:
        """Say the sound's word, or play its effect. Returns the length of a spoken word.
        A word never talks over a line in `narration`: the effect plays there instead."""
        word = spec.sound_words.get(sound)
        if word and voiceover is not None:
            duration = voiceover.speech_s(word)
            if not any(cue.start_s < at + duration and at < cue.end_s for cue in narration):
                cues.append(Cue(at, word, duration))
                return duration
        sounds.append(SoundEvent(at, sound))
        return 0.0

    def screen(plan: CaseScreenPlan, texts: Sequence[str] = (), sound: str = "") -> None:
        word_s = effect(sound, now()) if sound else 0.0
        said_s = speak(texts, word_s)  # the lines start after a spoken sound word
        needed = word_s + said_s
        add("case_screen", dataclasses.replace(plan, duration_s=max(plan.duration_s, needed)))

    def add(kind: str, plan: CaseRoundPlan | CoordinateRoundPlan | CaseScreenPlan) -> None:
        parts = round_parts(
            len(segments), kind, plan.title, plan, fps, settings.render.max_segment_s
        )
        # Every segment of a video draws the scene of its mystery.
        segments.extend(
            dataclasses.replace(part, art_index=mystery.number - 1, backdrop=backdrop)
            for part in parts
        )

    facts = f"{book.total_puzzles} puzzles · {book.total_mysteries} mysteries"

    def promo(kind: str, title: str, duration_s: float, line: str = "") -> None:
        screen(
            CaseScreenPlan(kind, title, port, duration_s, lead=book.title, text=line or facts),
            (line,),
        )

    def board(
        subtitle: str,
        duration_s: float,
        build_s: float,
        shown: int,
        first_new: int,
        highlight: bool = False,
        texts: Sequence[str] = (),
        aside: str = "",
        recap: bool = False,
        lit: tuple[int, ...] = (),
    ) -> None:
        screen(
            CaseScreenPlan(
                "board",
                BOARD_TITLE,
                subtitle,
                duration_s,
                build_s,
                appear_s=screens.cross_out_s,
                names=names,
                clues=clues[:shown],
                first_new_clue=first_new,
                highlight_new=highlight,
                recap=recap,
                lit_clues=lit,
                board_rows=len(clues),
                item_tags=mystery.item_tags,
                item_unlocks=item_unlocks,
                aside=aside,
                pov_cold_open=cold,  # the beat-7 still card, pinned from the first board on
            ),
            texts,
            PAGE,
        )

    def character_scene(line: str, side: str = "", enters: bool = False, card: str = "") -> bool:
        """Add a scene that says `line`. Returns True when the scene took a line to say."""
        said_s = speak((line,))
        duration_s = max(settings.character.scene_s, said_s)
        speaking = None
        if said_s and voiceover is not None:
            start_s = voiceover.settings.lead_s
            speaking = (start_s, start_s + voiceover.speech_s(line))
        segments.append(
            SegmentSpec(
                len(segments),
                "character_scene",
                whole_frames(duration_s, fps),
                "The detective",
                scene=CharacterScenePlan(duration_s, speaking, side, enters, card),
                art_index=mystery.number - 1,
                backdrop=backdrop,
            )
        )
        return bool(said_s)

    def moments(beat: str) -> None:
        """Each moment of `beat` is one segment, and its lines are said over it."""
        for item in spec.moments:
            if item.beat != beat:
                continue
            said_s = speak(tuple(spec.lines[key] for key in item.lines))
            if said_s > item.seconds:
                raise PlanError(
                    f"moment {item.moment_id}: its lines last {said_s:.1f} s, "
                    f"longer than its {item.seconds:g} s of shots"
                )
            segments.append(
                SegmentSpec(
                    len(segments),
                    "moment",
                    whole_frames(item.seconds, fps),
                    "Scene",
                    art_index=mystery.number - 1,
                    backdrop=backdrop,
                    moment=item,
                )
            )

    def odd_one_out(item: BreakChoice, puzzle_index: int) -> None:
        """Four words, a clock, then the odd one. The prompt must end before the clock does."""
        puzzle = puzzles[puzzle_index]
        grid = next(g for g in puzzle.grids if g.grid_id == spec.rounds[puzzle_index].grid_id)
        odd = odd_one_out_index(book, puzzle, grid, item.options, "odd one out")
        chapter(ODD_TITLE)
        begin = now()
        answer_at = screens.odd_one_out_build_s + screens.odd_one_out_answer_s
        effect(PAGE, begin)
        prompt_s = speak((item.lines.get("prompt", ""),), 0.0)
        if prompt_s > answer_at:
            raise PlanError(f"puzzle {puzzle.position}: the odd one out prompt is too long")
        reveal_s = speak((item.lines.get("reveal", ""),), answer_at)
        duration_s = answer_at + max(screens.odd_one_out_reveal_s, reveal_s)
        add(
            "case_screen",
            CaseScreenPlan(
                "odd_one_out",
                ODD_TITLE,
                ODD_SUBTITLE,
                duration_s,
                build_s=screens.odd_one_out_build_s,
                appear_s=screens.odd_one_out_build_s / len(item.options),
                options=item.options,
                odd_index=odd,
                answer_at_s=answer_at,
            ),
        )
        effect(CHIME, begin + answer_at, tuple(cues))

    def coordinate(item: BreakChoice, puzzle_index: int) -> None:
        """A word is named, the viewer says its row and direction, the pack's answer shows."""
        puzzle = puzzles[puzzle_index]
        grid = next(g for g in puzzle.grids if g.grid_id == spec.rounds[puzzle_index].grid_id)
        plan_c = plan_coordinate_round(
            grid, item.word, COORDINATE_TITLE, f"{port} · {puzzle.subtheme}", timings
        )
        chapter(COORDINATE_TITLE)
        begin = now()
        effect(PAGE, begin)
        prompt_s = speak((item.lines.get("prompt", ""),), 0.0)
        if prompt_s > plan_c.found_s:
            raise PlanError(f"puzzle {puzzle.position}: the coordinate prompt is too long")
        reveal_s = speak((item.lines.get("reveal", ""),), plan_c.found_s)
        plan_c = with_reveal(plan_c, max(plan_c.reveal_s, reveal_s))
        add("coordinate_round", plan_c)
        for i in range(1, int(timings.spotlight_tick_s) + 1):
            effect(CLOCK, begin + plan_c.found_s - i, tuple(cues))
        effect(TICK, begin + plan_c.found_s, tuple(cues))

    def game(item: BreakChoice, puzzle_index: int) -> None:
        """A question, a countdown, then the answer (ADR 0016)."""
        puzzle = puzzles[puzzle_index]
        grid = next(g for g in puzzle.grids if g.grid_id == spec.rounds[puzzle_index].grid_id)
        built = build_game(
            item.type,
            mystery,
            puzzles,
            puzzle_index,
            grid,
            seed=spec.seed,
            clue_puzzle=item.clue,
            word=item.word,
        )
        title = GAME_TITLES[item.type]
        chapter(title)
        begin = now()
        answer_at = screens.game_build_s + screens.game_answer_s
        effect(PAGE, begin)
        prompt_s = speak((item.lines.get("prompt", ""),), 0.0)
        if prompt_s > answer_at:
            raise PlanError(f"puzzle {puzzle.position}: the {title} prompt is too long")
        reveal_s = speak((item.lines.get("reveal", ""),), answer_at)
        duration_s = answer_at + max(screens.game_reveal_s, reveal_s)
        if duration_s > MAX_GAME_S:
            raise PlanError(f"puzzle {puzzle.position}: {title} lasts {duration_s:.0f} s")
        add(
            "case_screen",
            CaseScreenPlan(
                "game",
                title,
                built.question,
                duration_s,
                build_s=screens.game_build_s,
                names=(mystery.suspects,),
                answer_at_s=answer_at,
                game=built,
            ),
        )
        effect(CHIME, begin + answer_at, tuple(cues))
        for i in range(1, int(timings.spotlight_tick_s) + 1):
            effect(CLOCK, begin + answer_at - i, tuple(cues))

    def clue_scene(index: int, note: str, said: Sequence[str], pose, motif: bool) -> None:
        """The case note over the puzzle's backdrop, with what the clue names."""
        puzzle = puzzles[index]
        fact = mystery.clues[index]
        subjects = clue_subjects(fact)
        tags = tuple(
            mystery.item_tags[mystery.items.index(name)] if mystery.item_tags else "plain"
            for slot, name in subjects
            if slot == "item"
        )
        chosen = spec.rounds[index].scene
        if chosen is not None:
            # A gesture needs the smaller crop, or the arm reaches over the case note.
            moved = chosen.pose != "stand"
            pose = dataclasses.replace(
                pose,
                expression=chosen.expression,
                gesture=chosen.pose,
                crop="full" if moved else pose.crop,
            )
        speaking = None
        if voiceover is not None and any(said):
            start_s = voiceover.settings.lead_s
            speaking = (start_s, start_s + sum(voiceover.speech_s(line) for line in said if line))
        # An acts video ends this screen with the evidence line, so no silence follows (ADR 0027).
        said_ends_it = spec.acts is not None and speaking is not None
        read_s = reading(note, timings.note_min_s) + timings.note_extra_s
        screen(
            CaseScreenPlan(
                "clue",
                "Case note",
                f"{port} · {puzzle.subtheme}",
                0.0 if said_ends_it else read_s,
                lead=puzzle.case.clue,
                text=note,
                subjects=subjects,
                item_tags=tags,
                pose=pose,
                motif=motif,
                speaking=speaking,
            ),
            said,
        )

    def reading(text: str, minimum_s: float) -> float:
        return reading_seconds(text, timings.reading_wpm, minimum_s)

    def told(key: str, pack_text: str) -> str:
        """What the narrator says for a pack text. The screen keeps the pack's text."""
        return spec.retold.get(key, pack_text)

    def story_opening(subtitle: str, texts: Sequence[str], sound: str = "") -> None:
        """The story text over the suspect cards, with the hook as its headline."""
        opening_s = reading(f"{spec.hook} {mystery.opening}", screens.opening_min_s)
        screen(
            CaseScreenPlan(
                "opening",
                port,
                subtitle,
                max(opening_s, screens.opening_cards_s) + screens.opening_extra_s,
                build_s=screens.opening_cards_s,
                appear_s=screens.opening_cards_s / max(1, len(mystery.suspects)),
                lead=spec.hook,
                text=mystery.opening,
                names=(mystery.suspects,),
            ),
            texts,
            sound,
        )

    kit = ScreenKit(
        chapter,
        screen,
        board,
        character_scene,
        promo,
        speak,
        lambda sound: effect(sound, now()),
        voiceover.speech_s if voiceover else None,
        voiceover.settings.lead_s if voiceover else 0.0,
        voiceover.settings.tail_s if voiceover else 0.0,
        moments,
    )
    promise_line = spec.lines.get("cold_open", "")
    # With a `discovery` line the video opens on the crime scene. The promise then joins the
    # roadmap speech, as it does after a POV cold open. The parser refuses both together.
    discovery = spec.lines.get("discovery", "")

    def pov_segment(plan: PovColdOpenPlan, duration_s: float, title: str) -> None:
        """One unbroken POV segment: HyperFrames renders it whole, and its pre-mixed audio
        track joins it in the sound mix. Splitting it over workers would re-join its cuts."""
        segments.append(
            SegmentSpec(
                len(segments),
                "pov_cold_open",
                whole_frames(duration_s, fps),
                title,
                pov_cold_open=plan,
                art_index=mystery.number - 1,
                backdrop=backdrop,
            )
        )

    if spec.acts is not None:
        plan_opening(kit, spec, mystery, screens)
    else:
        chapter("Opening")
        if cold is not None:  # the crime as the killer lived it, then the welcome (ADR 0023)
            pov_segment(cold, cold.duration_s, "Cold open")
        elif discovery:  # the crime scene comes first, with the detective's accident (Run E item 3)
            story_opening(
                "The crime scene", (told("opening", mystery.opening or ""), discovery), PAGE
            )
        elif promise_line:  # the question comes first, with every suspect on screen (ADR 0020)
            screen(
                CaseScreenPlan(
                    "opening",
                    port,
                    "The case",
                    screens.opening_cards_s,
                    build_s=screens.opening_cards_s / 2,
                    appear_s=screens.opening_cards_s / 2 / max(1, len(mystery.suspects)),
                    lead=COLD_OPEN_QUESTION,
                    text=promise_line,
                    names=(mystery.suspects,),
                ),
                (promise_line,),
                PAGE,
            )
        intro = spec.lines.get("intro", "")
        intro_said = scenes and character_scene(
            intro, opening_side if themed else "", enters=themed, card=port if themed else ""
        )
        # With a POV cold open the detective's first line heads the roadmap speech, as the brief's
        # sting hands over to him. The promise follows the welcome and his line.
        promise = promise_line if cold is not None or discovery else ""
        detective_line = cold.detective_line if cold is not None else ""
        proof, roadmap = spec.lines.get("proof", ""), spec.lines.get("plan", "")
        if proof or roadmap:  # promise (the cold open), proof and plan come first (ADR 0021)
            strip = _roadmap(spec, screens)
            screen(
                CaseScreenPlan(
                    "roadmap",
                    ROADMAP_TITLE,
                    port,
                    screens.roadmap_s,
                    build_s=screens.roadmap_s / 2,
                    appear_s=screens.roadmap_s / 2 / len(strip),
                    icons=tuple(icon for icon, _ in strip),
                    options=tuple(label for _, label in strip),
                ),
                (detective_line, "" if intro_said else intro, promise, proof, roadmap),
                PAGE,
            )
            intro_said, promise, detective_line = True, "", ""
        if cold is None and not discovery:
            # The hook is a headline over the story and in the description. It is not spoken: it
            # sums up the story that the narrator tells next (ADR 0021).
            story_opening(
                "The case", ("" if intro_said else intro, told("opening", mystery.opening or ""))
            )
            board(port, screens.board_s, screens.board_build_s, 0, 0)
        else:
            # The cold open or the crime scene showed the case, so there is no second story screen
            # (ADR 0023). The empty board pins
            # the beat-7 still as its first card, so the case starts from what the viewer saw.
            # `texts` carries whatever the roadmap did not take (a spec with no proof/plan lines).
            board(
                port,
                screens.board_s,
                screens.board_build_s,
                0,
                0,
                texts=(detective_line, "" if intro_said else intro, promise),
            )
    teaser = spec.lines.get("teaser_book", "")
    poses = pose_sequence(_expressions(spec, mystery, puzzles), spec.seed)
    with_motif = motif_puzzles(len(spec.rounds), spec.seed)
    for index, choice in enumerate(spec.rounds):
        number = index + 1
        backdrop = number
        chapter(f"Puzzle {number}")
        round_timings = timings
        if spec.acts:  # less silence between the last timer and the evidence line (ADR 0027)
            one_by_one = number in screens.acts_full_sweep_puzzles
            round_timings = dataclasses.replace(
                timings,
                spotlight_reveal_s=screens.acts_spotlight_reveal_s,
                reveal_per_word_s=screens.acts_reveal_per_word_s if one_by_one else 0.0,
                missing_s=screens.acts_missing_s,
                clue_s=screens.acts_clue_s,
                clue_build_s=screens.acts_clue_build_s,
            )
        round_plan = plan_case_round(
            book,
            choice.puzzle,
            choice.grid_id,
            round_timings,
            spotlights=[spotlight.word for spotlight in choice.spotlights],
            leftover_guess=choice.leftover_guess,
            countdown_s=choice.timer_s,
        )
        first_line = len(cues)
        note = round_plan.note
        said_note = choice.evidence or (told(f"{BEAT_RETOLD_PREFIX}{number}", note),)
        if themed:  # the note moves out of the round into its own scene
            round_plan = dataclasses.replace(round_plan, note="", note_s=0.0)
        if voiceover is not None:
            round_plan = _voice_round(
                round_plan, choice, number, voiceover, speak, () if themed else said_note
            )
        narration = tuple(cues[first_line:])
        for event in _round_sounds(round_plan, now(), settings.timer.low_time_s, timings):
            effect(event.sound, event.start_s, narration)
        add("case_round", round_plan)
        if themed:
            clue_scene(index, note, said_note, poses[index], number in with_motif)
        after = f"{port} · after puzzle {number} of {len(spec.rounds)}"
        timed = len(choice.spotlights)
        board(
            after,
            screens.acts_update_s if spec.acts else screens.update_s,
            screens.update_build_s,
            number,
            index,
            True,
            aside=ask_line(timed) if themed and timed else "",
        )
        if cold is not None and number == (len(spec.rounds) + 1) // 2:
            # Halfway, the frozen beat-7 moment comes back (ADR 0023). No chapter: it is short.
            pov_segment(cold.as_mode(FLASH), settings.pov_cold_open.flash_s, REMEMBER_TITLE)
        for item in spec.breaks:
            if item.after_puzzle == choice.puzzle:
                runners = {"odd_one_out": odd_one_out, "coordinate": coordinate}
                runners.get(item.type, game)(item, index)
        for check in spec.acts.checks if spec.acts else ():
            if check.after_puzzle == choice.puzzle:
                board(
                    f"{port} · the case so far",
                    screens.update_s,
                    screens.update_build_s,
                    number,
                    index,
                    True,
                    texts=check.lines,
                    recap=True,
                )
        if number == until_puzzle:
            return _assemble(segments, chapters, fps, cues, sounds)
    backdrop = 0
    if spec.acts is not None:
        plan_ending(
            kit,
            spec,
            mystery,
            screens,
            titles={
                "who": WHO_TITLE,
                "reveal": REVEAL_TITLE,
                "mention": MENTION_TITLE,
                "end": END_TITLE,
            },
            promote=promote,
            scenes=scenes,
            facts=facts,
            outro_side=SIDES[(spec.seed + 1) % len(SIDES)] if themed else "",
            mention_s=settings.art.mention_s,
            end_screen_s=settings.art.end_screen_s,
        )
        result = _assemble(segments, chapters, fps, cues, sounds)
        if voiceover is None or not voiceover.dry:
            check_chapters(result.chapters, result.duration_s, settings.chapters)
        return result

    def reveal_steps(choice: RevealChoice) -> None:
        """Explain the found words, clear the herring suspects, then walk the pack's steps in
        its order. A step shows its own clues on the board and nothing it did not use."""
        chapter(REVEAL_TITLE)
        found = " · ".join(mystery.missing_words)
        screen(
            CaseScreenPlan(
                "hint",
                REVEAL_TITLE,
                f"{port} · the words you found",
                reading(f"{found} {choice.words}", screens.update_s),
                text=found,
            ),
            (choice.words,),
            PAGE,
        )
        for line, herring in zip(choice.cleared, mystery.herrings, strict=True):
            board(
                f"{port} · a suspect is cleared",
                screens.update_s,
                screens.update_build_s,
                herring + 1,
                herring,
                True,
                texts=(line,),
                recap=True,
            )
        clue_of_fact = [i for i, clue in enumerate(mystery.clues) for _ in clue.facts()]
        for number, (line, step) in enumerate(zip(choice.steps, mystery.steps, strict=True), 1):
            used = sorted({clue_of_fact[fact] for fact in step.clues})
            board(
                f"{port} · step {number} of {len(mystery.steps)}",
                screens.update_s,
                screens.update_build_s,
                used[-1] + 1,
                used[0],
                True,
                texts=(line,),
                recap=True,
            )

    chapter(BOARD_TITLE)
    every = f"{port} · all clues"
    board(
        every,
        screens.case_board_s,
        screens.case_board_build_s,
        len(clues),
        0,
        texts=(spec.lines.get("board", ""),),
    )
    for number, hint in enumerate(mystery.hints[:SHOWN_HINTS], start=1):
        chapter(f"Hint {number}")
        screen(
            CaseScreenPlan(
                "hint", f"Hint {number}", port, reading(hint, screens.hint_s), text=hint
            ),
            (spec.lines.get(f"hint_{number}", ""), told(f"hint_{number}", hint)),
            PAGE,
        )
    solution_line = spec.lines.get("solution", "")
    solution_said = False
    if screens.who_did_it_s > 0:
        chapter(WHO_TITLE)
        duration_s = screens.who_did_it_s
        asked_s = speak((spec.lines.get("who", ""),))
        # The line before the reveal ends with the countdown, so nothing delays the answer.
        if voiceover is not None and solution_line:
            timing = voiceover.settings
            closing_s = timing.lead_s + voiceover.speech_s(solution_line) + timing.tail_s
            duration_s = max(duration_s, asked_s + closing_s)
            speak((solution_line,), duration_s - closing_s)
            solution_said = True
        screen(
            CaseScreenPlan("hint", WHO_TITLE, port, duration_s, text=" · ".join(mystery.suspects)),
            sound=PAGE,
        )
    if spec.reveal is not None:
        reveal_steps(spec.reveal)
    chapter("Solution")
    if cold is not None:  # the same beats again, unmasked: now the viewer sees whose POV it was
        pov_segment(cold.as_mode(UNMASKED), cold.duration_s, FIGURE_TITLE)
        if cold.caption:  # a fake-out explains itself just after the replay (ADR 0023)
            screen(
                CaseScreenPlan(
                    "pov_caption",
                    FIGURE_TITLE,
                    port,
                    settings.pov_cold_open.caption_s,
                    text=cold.caption,
                    pov_cold_open=cold.as_mode(UNMASKED),
                )
            )
    answer = (
        ("Culprit", mystery.solution.culprit),
        ("Place", mystery.solution.place),
        ("Item", mystery.solution.item),
    )
    solution_s = screens.solution_build_s + reading(mystery.reveal, 0)
    screen(
        CaseScreenPlan(
            "solution",
            "Solution",
            port,
            max(screens.solution_min_s, solution_s),
            screens.solution_build_s,
            lead=mystery.hints[-1],
            text=mystery.reveal,
            answer=answer,
            item_tags=(
                (mystery.item_tags[mystery.items.index(mystery.solution.item)],)
                if themed and mystery.item_tags
                else ()
            ),
        ),
        (
            "" if solution_said else solution_line,
            spec.reveal.rebuild if spec.reveal is not None else "",
            told("answer", mystery.hints[-1]),
            told("reveal", mystery.reveal or ""),
        ),
        CHIME,
    )
    if promote:  # the book is the next step once the case is solved (ADR 0021)
        chapter(MENTION_TITLE)
        promo("book", MENTION_TITLE, settings.art.mention_s, teaser)
    timed = sum(len(choice.spotlights) for choice in spec.rounds)
    if themed and timed:
        score = settings.score
        lines = rank_lines(timed, score.ranks, score.from_shares)
        screen(
            CaseScreenPlan(
                "ranks",
                RANKS_TITLE,
                f"{timed} timed words · count the ones you beat",
                score.card_s,
                build_s=score.card_s / 3,
                appear_s=score.card_s / 3 / len(lines),
                options=lines,
            ),
            (spec.lines.get("ranks", ""),),
            PAGE,
        )
    screen(
        CaseScreenPlan(
            "outro",
            "Case closed",
            port,
            reading(spec.outro_line, screens.outro_s),
            # With a sign-off scene, this screen shows what is said over it: the verdict.
            lead=(scenes and spec.lines.get("verdict")) or spec.outro_line,
            text=facts,
            culprit=mystery.solution.culprit,
        ),
        (
            "" if promote else teaser,
            spec.lines.get("verdict", ""),
            "" if scenes else spec.outro_line,
        ),
        PAGE,
    )
    if scenes:  # the sign-off is the last thing said, by the detective on screen
        character_scene(spec.outro_line, SIDES[(spec.seed + 1) % len(SIDES)] if themed else "")
    if promote:
        promo("end", END_TITLE, settings.art.end_screen_s)
    result = _assemble(segments, chapters, fps, cues, sounds)
    if voiceover is None or not voiceover.dry:
        check_chapters(result.chapters, result.duration_s, settings.chapters)
    return result


def _pov_cold_open_plan(
    spec: CaseEpisodeSpec,
    mystery,
    facts: ColdOpenFacts | None,
    settings: VideoSettings,
) -> PovColdOpenPlan | None:
    """The killer's POV cold open of a spec with a `pov_cold_open` block, or None (ADR 0023).
    It cannot be planned without the fact sheet: the sheet alone says whose POV it is and what
    the masked frames may show, and `check_mask` refuses a sheet that would single the figure
    out. The plan carries the figure's name only for the render's unmasked mode and the notes."""
    choice = spec.pov_cold_open
    if choice is None:
        if facts is not None:
            raise PlanError(
                "a cold open fact sheet was given, but the spec has no pov_cold_open block"
            )
        return None
    if facts is None:
        raise PlanError(
            "the spec has a pov_cold_open block, but no fact sheet was given: read "
            "case-003-cold-open.md (the `case-<nnn>-cold-open.md` beside the pack) and pass it in"
        )
    check_mask(facts)
    pov = settings.pov_cold_open
    placed = place_lines(choice.lines, pov)
    card_text = f"{facts.location.text} · {facts.time.text}"
    card = location_card_line(card_text, pov)
    silhouettes = dict(facts.silhouettes)
    own = dict(zip(SILHOUETTE_PARTS, silhouettes[facts.pov_figure], strict=True))
    shown = shown_parts()
    fits = sum(
        1
        for suspect in mystery.suspects
        if all(
            part_value == own[part]
            for part, part_value in zip(SILHOUETTE_PARTS, silhouettes[suspect], strict=True)
            if part in shown
        )
    )
    return PovColdOpenPlan(
        mode=MASKED,
        kind=facts.kind,
        pov_figure=facts.pov_figure,
        frame_target=facts.frame_target,
        location=facts.location.text,
        time=facts.time.text,
        lines=placed,
        card=card,
        cues=sound_cues(pov, placed, card_text),
        duration_s=pov_length_s(pov),
        detective_line=choice.detective_line,
        # A fake-out replay ends on why its figure looked guilty; a culprit replay needs none.
        caption=facts.motive_moment.text if facts.kind == FAKE_OUT else "",
        shared_traits=facts.shared_traits,
        fits=fits,
    )


def _roadmap(spec: CaseEpisodeSpec, screens: CaseEpisodeSettings) -> list[tuple[str, str]]:
    """(icon, label) per part of the video, counted from the spec, so the strip cannot name a
    part that the video lacks."""
    puzzles, games = len(spec.rounds), len(spec.breaks)
    strip = [("grid", f"{puzzles} word search{'es' if puzzles != 1 else ''}")]
    if games:
        strip.append(("game", f"{games} quick game{'s' if games != 1 else ''}"))
    strip.append(("board", "Case board"))
    if screens.who_did_it_s > 0:
        strip.append(("vote", "Name your suspect"))
    return [*strip, ("reveal", "The reveal")]


def _expressions(spec: CaseEpisodeSpec, mystery, puzzles) -> list[str]:
    """The detective's face per clue scene: side-eye right after the hunch, a gasp when a clue
    clears the suspect of the hunch, smug at the last one."""
    faces = []
    for index, puzzle in enumerate(puzzles):
        fact = mystery.clues[index]
        hunch = spec.hunch
        if hunch and fact.kind == "not_culprit" and hunch.suspect in fact.names:
            faces.append("gasp")
        elif hunch and puzzle.position == hunch.after_puzzle + 1:
            faces.append("side-eye")
        elif index == len(puzzles) - 1:
            faces.append("smug")
        else:
            faces.append("neutral")
    return faces


def _assemble(
    segments: list[SegmentSpec],
    chapters: list[Chapter],
    fps: int,
    cues: list[Cue],
    sounds: list[SoundEvent],
) -> EpisodePlan:
    return EpisodePlan(
        tuple(segments),
        tuple(chapters),
        fps,
        tuple(sorted(cues, key=lambda cue: cue.start_s)),
        tuple(sorted(sounds, key=lambda event: event.start_s)),
    )


def _voice_round(
    plan: CaseRoundPlan,
    choice: CaseRoundChoice,
    number: int,
    voiceover: Voiceover,
    speak: Callable[[Sequence[str], float], float],
    note: Sequence[str],
) -> CaseRoundPlan:
    """Place the round's lines and stretch the steps that hold text. A free solve window never
    stretches, so a line that does not fit in it is an error that names the line."""
    if plan.spotlights:
        plan = _voice_spotlights(plan, choice, number, voiceover, speak)
    else:
        _voice_solve(plan, choice.lines, number, voiceover, speak)
    missing_s = max(plan.missing_s, speak((choice.lines.get("reveal", ""),), plan.missing_start_s))
    plan = dataclasses.replace(plan, missing_s=missing_s)
    guess = choice.lines.get("guess", "")
    # `speak` counts the tail, so the line and its tail must end before the sentence shows.
    if (
        guess
        and plan.guess_s
        and (plan.guess_start_s + speak((guess,), plan.guess_start_s) > plan.clue_start_s + 1e-9)
    ):
        raise PlanError(f"puzzle {number}: the guess line does not fit in the guess window")
    note_s = max(plan.note_s, speak(note, plan.note_start_s))
    return dataclasses.replace(plan, note_s=note_s)


def _voice_solve(
    plan: CaseRoundPlan,
    lines: dict[str, str],
    number: int,
    voiceover: Voiceover,
    speak: Callable[[Sequence[str], float], float],
) -> None:
    timing = voiceover.settings
    solve_end = plan.reveal_start_s - timing.tail_s
    intro = lines.get("intro", "")
    nudge = lines.get("nudge", "")
    hint = lines.get("hint", "")  # said during the timer, right after the nudge
    nudge_s = plan.establish_s + plan.solve_s * timing.nudge_at
    intro_end = speak((intro,), 0.0)
    if intro and intro_end - timing.tail_s > (
        nudge_s - timing.gap_s if nudge or hint else solve_end
    ):
        raise PlanError(f"puzzle {number}: the intro line is too long to say before the solve ends")
    if nudge or hint:
        nudge_end = nudge_s + speak((nudge, hint), nudge_s - timing.lead_s) - timing.lead_s
        if nudge_end - timing.tail_s > solve_end:
            raise PlanError(f"puzzle {number}: the nudge line does not fit in the solve window")


def _voice_spotlights(
    plan: CaseRoundPlan,
    choice: CaseRoundChoice,
    number: int,
    voiceover: Voiceover,
    speak: Callable[[Sequence[str], float], float],
) -> CaseRoundPlan:
    """The intro stretches the establish step. Each prompt line must end before its countdown
    does. Each reveal comment stretches its reveal. The next spotlight starts after the stretch."""
    timing = voiceover.settings
    establish_s = max(plan.establish_s, speak((choice.lines.get("intro", ""),), 0.0))
    plan = dataclasses.replace(plan, establish_s=establish_s)
    at, reveals = establish_s, []
    for position, (spotlight, chosen) in enumerate(
        zip(plan.spotlights, choice.spotlights, strict=True), start=1
    ):
        # A hint follows the prompt and is said while the clock runs.
        prompt_end = speak((chosen.lines.get("prompt", ""), chosen.lines.get("hint", "")), at)
        found_at = at + spotlight.prompt_s + spotlight.countdown_s
        if prompt_end and at + prompt_end - timing.tail_s > found_at:
            raise PlanError(
                f"puzzle {number} spotlight {position}: the prompt line is too long to say "
                "before the countdown ends"
            )
        reveal_s = max(spotlight.reveal_s, speak((chosen.lines.get("reveal", ""),), found_at))
        reveals.append(reveal_s)
        at = found_at + reveal_s
    return with_spotlight_reveals(plan, reveals)


def _round_sounds(
    plan: CaseRoundPlan, start_s: float, low_time_s: float, timings: CaseRoundSettings
) -> list[SoundEvent]:
    """A clock tick each second of the low-time warning, a tick per found word, a chime as the
    clue builds. A spotlight round ticks at the end of each countdown instead."""
    events = []
    if plan.spotlights:
        for begin, spotlight in zip(plan.spotlight_starts_s, plan.spotlights, strict=True):
            found_at = begin + spotlight.prompt_s + spotlight.countdown_s
            events += [
                SoundEvent(start_s + found_at - i, CLOCK)
                for i in range(1, int(timings.spotlight_tick_s) + 1)
            ]
    else:
        clock_from = max(plan.establish_s, plan.reveal_start_s - low_time_s)
        ticks = int(plan.reveal_start_s - clock_from)
        events = [
            SoundEvent(start_s + plan.reveal_start_s - ticks + i, CLOCK) for i in range(ticks)
        ]
    if plan.guess_s:
        end = start_s + plan.clue_start_s
        events += [SoundEvent(end - i, CLOCK) for i in range(1, int(timings.spotlight_tick_s) + 1)]
    # Words that light together make one tick, not a stack of them.
    found = dict.fromkeys(plan.found_times_s)
    events += [SoundEvent(start_s + found_at, TICK) for found_at in found]
    events.append(SoundEvent(start_s + plan.clue_start_s, CHIME))
    return events
