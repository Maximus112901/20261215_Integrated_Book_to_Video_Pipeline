"""Composition root: the one place that knows every layer and wires concrete classes together."""

import argparse
import datetime
import json
import re
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from pack_contract.book import Book, attribution_badge, is_valid_slug, puzzles_of
from pack_contract.book_files import CASE_FOLDER, PACK_FILE_NAME, parse_book_files
from pack_contract.errors import PackError
from pack_contract.pack_parser import STALENESS_NOTICE
from PIL import Image

from kdp_longform import __version__
from kdp_longform.adapters.ffmpeg_commands import first_frame_png_args
from kdp_longform.adapters.filesystem_book import (
    FilesystemBookStore,
    FilesystemPackSource,
    read_pack_files,
)
from kdp_longform.adapters.filesystem_episode import (
    next_episode_id,
    read_approval,
    read_book_specs,
    read_spec,
    write_approval,
    write_new_spec,
)
from kdp_longform.application.acts_draft import acts_draft
from kdp_longform.application.approval import approval_record, require_approval
from kdp_longform.application.approval_content import content_digest
from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import (
    Voiceover,
    plan_case_episode,
    spoken_texts,
    voice_lines,
)
from kdp_longform.application.case_round import find_mystery, plan_case_round
from kdp_longform.application.case_spec import MODE as CASE_MODE
from kdp_longform.application.case_spec import PROFILE as CASE_PROFILE
from kdp_longform.application.case_spec import parse_case_spec, retold_sources
from kdp_longform.application.case_theme import parse_theme, theme_for_book
from kdp_longform.application.case_variety import book_checks
from kdp_longform.application.cold_open_facts import parse_cold_open_facts, sheet_name
from kdp_longform.application.cold_open_notes import cold_open_text, fair_play_lines
from kdp_longform.application.episode_outputs import cold_open_scene, round_list, script_text
from kdp_longform.application.episode_spec import (
    AUDIENCES,
    count_placeholders,
    parse_episode_spec,
    spoken_line,
)
from kdp_longform.application.fair_play_report import fair_play_checks, fair_play_text
from kdp_longform.application.import_book import decode_packs, import_book
from kdp_longform.application.packaging import earlier_rows
from kdp_longform.application.pov_cold_open_block import read_cold_open_only
from kdp_longform.application.printed_grid_cap import check_printed_cap
from kdp_longform.application.quiz_drafter import draft_episode
from kdp_longform.application.quiz_planner import act_title, plan_episode
from kdp_longform.application.release_qa import FAIL, Check, with_runtime_band
from kdp_longform.application.render_scheduler import RenderError
from kdp_longform.application.repetition_guard import repetition_findings, spec_lines
from kdp_longform.application.retold_review import review_text
from kdp_longform.application.scene_sheet import sheet_text
from kdp_longform.application.scenes import scenes_of
from kdp_longform.application.script_lint import script_checks
from kdp_longform.application.shape_card import card_text, shape_card
from kdp_longform.application.spec_header import read_spec_header
from kdp_longform.application.speech import estimated_speech_s
from kdp_longform.application.still_round import find_puzzle, plan_still_round
from kdp_longform.application.style_lint import style_findings
from kdp_longform.application.upload_text import Listing
from kdp_longform.application.voice_stems import StemSpeechSynth, stem_report, unused_stems
from kdp_longform.domain.art import ArtSet
from kdp_longform.domain.case_episode import CaseEpisodeSpec
from kdp_longform.domain.case_look import CaseLook
from kdp_longform.domain.case_round import CaseRoundPlan
from kdp_longform.domain.cold_open_facts import ColdOpenFacts
from kdp_longform.domain.cold_open_mask import check_mask
from kdp_longform.domain.cold_open_timeline import (
    drone_gap,
    location_card_line,
    place_lines,
    pov_beats,
    pov_length_s,
    sound_cues,
)
from kdp_longform.domain.deduction import reveal_order
from kdp_longform.domain.episode_plan import EpisodePlan, round_parts
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import (
    Layout,
    ScreenLayout,
    build_layout,
    build_screen_layout,
    safe_zone_violations,
)
from kdp_longform.domain.settings import (
    AudioSettings,
    CaseEpisodeSettings,
    CaseRoundSettings,
    StemSettings,
    ThemeSkin,
    VideoSettings,
)
from kdp_longform.infrastructure.art_library import ArtBuild, build_art
from kdp_longform.infrastructure.art_licences import load_art_approvals
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.audio_import import SourcesError, import_audio
from kdp_longform.infrastructure.audio_mixer import shaped_breath
from kdp_longform.infrastructure.audio_pipeline import SoundJob, SoundResult, sound_files
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.case_files import (
    RigFace,
    case_folder,
    has_theme,
    load_case_look,
    load_theme_config,
    release_rows,
    write_notes_templates,
    write_theme,
)
from kdp_longform.infrastructure.case_release import load_themed_case
from kdp_longform.infrastructure.case_scenery import CaseScenery, scene_look
from kdp_longform.infrastructure.chatterbox_synth import ChatterboxSpeechSynth, VoiceError
from kdp_longform.infrastructure.clue_page import write_clue_project
from kdp_longform.infrastructure.cold_open_page import ColdOpenArt, write_cold_open_project
from kdp_longform.infrastructure.cold_open_render import (
    contact_sheet,
    frame_hashes,
    grab_frame,
    mix_cold_open,
    mux_args,
)
from kdp_longform.infrastructure.cold_open_render import run as run_tool
from kdp_longform.infrastructure.config import (
    ConfigError,
    load_audio_settings,
    load_case_episode,
    load_case_profile,
    load_custom_voice,
    load_max_printed_grids,
    load_profile,
    load_qwen_settings,
    load_stem_settings,
    load_theme,
    load_video_grid_sizes,
    load_video_settings,
)
from kdp_longform.infrastructure.coordinate_composer import CoordinateRoundComposer
from kdp_longform.infrastructure.delivery_synth import DeliveryError, DeliverySpeechSynth
from kdp_longform.infrastructure.episode_runner import render_episode, render_video
from kdp_longform.infrastructure.fonts import FontLicenceError, FontRegistry
from kdp_longform.infrastructure.hyperframes_runner import HyperFramesRunner
from kdp_longform.infrastructure.kokoro_synth import KokoroSpeechSynth, file_sha256
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.moment_files import load_moment_rules
from kdp_longform.infrastructure.moment_stage import MomentStage
from kdp_longform.infrastructure.motion_check import (
    changed_shares,
    motion_pairs,
    sample_frames,
    still_pairs,
)
from kdp_longform.infrastructure.pillow_composer import RoundComposer
from kdp_longform.infrastructure.pymupdf_rasteriser import PyMuPdfRasteriser
from kdp_longform.infrastructure.qwen_synth import local_qwen_synth
from kdp_longform.infrastructure.release_config import load_release_settings
from kdp_longform.infrastructure.release_runner import ReleaseInputs, release_episode
from kdp_longform.infrastructure.repetition_files import load_repetition_rules, read_earlier
from kdp_longform.infrastructure.scene_files import SCENE_FOLDER, SHEET_NAME, scene_report
from kdp_longform.infrastructure.scene_still import render_scene_still
from kdp_longform.infrastructure.script_files import load_script_rules
from kdp_longform.infrastructure.segment_renderer import (
    frame_source,
    is_clue_segment,
    uses_hyperframes,
)
from kdp_longform.infrastructure.shared_assets import audio_dir, fonts_dir, project_root
from kdp_longform.infrastructure.sound_maker import make_sounds
from kdp_longform.infrastructure.stem_decoder import decode_stem
from kdp_longform.infrastructure.style_files import load_style_rules
from kdp_longform.infrastructure.upload_config import load_upload_settings
from kdp_longform.infrastructure.voice_audition import audition, humanized, read_lines
from kdp_longform.infrastructure.voice_design import design_voice
from kdp_longform.infrastructure.voice_narrate import narrate
from kdp_longform.infrastructure.wav_files import AudioFileError, read_wav, wav_seconds, write_wav

DEFAULT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_THEME = "cozy_mystery"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kdp_longform",
        description=(
            "Turn a KDP puzzle book into a 16:9 long-form YouTube video. "
            "Commands: check-pack, import-book, still, clip, plan, approve, generate "
            "(docs/ROADMAP.md)."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT, help="repository root (default: this checkout)"
    )
    commands = parser.add_subparsers(dest="command")

    check = commands.add_parser("check-pack", help="validate a video_pack.json and summarize it")
    check.add_argument("pack", type=Path, help="path to video_pack.json")

    imported = commands.add_parser(
        "import-book", help="copy a validated pack and its assets into input/books/<slug>/"
    )
    imported.add_argument("pack", type=Path, help="path to video_pack.json")
    imported.add_argument(
        "--factory-root",
        type=Path,
        help="factory project root (default: two folders above the pack, in out/<slug>/)",
    )
    imported.add_argument("--force", action="store_true", help="replace an imported book")
    imported.add_argument(
        "--sync",
        action="store_true",
        help="import the book, or replace it only when its files differ (used by `factory sync`)",
    )

    still = commands.add_parser("still", help="write one PNG frame of a puzzle round")
    clip = commands.add_parser("clip", help="render one case file puzzle round to MP4")
    for command in (still, clip):
        command.add_argument("--book", required=True, help="slug of an imported book")
        # A still of a whole screen (--screen) needs no puzzle.
        command.add_argument("--puzzle", type=int, help="puzzle position")
        command.add_argument("--grid-id", help="video grid id (default: the first video grid)")
        command.add_argument("--theme", default="cozy_mystery", help="file in config/themes/")
    still.add_argument("--at", type=float, default=0.0, help="seconds into the round or screen")
    still.add_argument(
        "--screen",
        choices=(
            "opening",
            "board",
            "book",
            "end",
            "outro",
            "scene",
            "round",
            "odd_one_out",
            "coordinate",
            "clue",
            "game",
            "solution",
            "pov_cold_open",
        ),
        help="draw this screen of a case file video instead of a round (needs --spec). "
        "round is the nth puzzle round of the spec, with its spotlights. pov_cold_open 1 is the "
        "masked opening, 2 the flash and 3 the replay (ADR 0023)",
    )
    still.add_argument("--spec", type=Path, help="episode spec, for --screen")
    for command in (still, clip):
        command.add_argument(
            "--nth", type=int, default=1, help="which screen of that kind, for --screen (1)"
        )
    still.add_argument("--level", help="draw a quiz round at this act level (normal)")
    still.add_argument(
        "--targets", type=int, help="draw a quiz round asking for this many words (5)"
    )
    for command in (still, clip):
        command.add_argument("--no-art", action="store_true", help="draw no book art")
    clip.add_argument(
        "--screen",
        choices=(
            "opening",
            "board",
            "book",
            "end",
            "outro",
            "scene",
            "round",
            "odd_one_out",
            "coordinate",
            "clue",
            "game",
            "solution",
            "pov_cold_open",
        ),
        help="render this screen of a case file video instead of a round (needs --spec). "
        "scene is the first character scene, drawn by HyperFrames. "
        "round is the nth puzzle round of the spec, coordinate the nth coordinate round",
    )
    clip.add_argument("--spec", type=Path, help="episode spec, for --screen")
    clip.add_argument("--seconds", type=float, default=10.0, help="length of a --screen clip")
    clip.add_argument("--at", type=float, default=0.0, help="start of a --screen clip, in seconds")
    clip.add_argument("--solve-s", type=float, help="shorter solve timer for a quick check")
    clip.add_argument("--workers", type=int, help="CPU slots (default: render.max_slots)")

    plan = commands.add_parser("plan", help="draft an episode spec from an imported book")
    plan.add_argument("--book", required=True, help="slug of an imported book")
    plan.add_argument("--seed", type=int, help="quiz: required. Same seed, same draft")
    plan.add_argument("--mystery", type=int, help="draft a case file video of this mystery")
    plan.add_argument("--profile", help="quiz profile in config/profiles/ (scanning_standard)")
    plan.add_argument("--audience", choices=AUDIENCES, default="general")
    plan.add_argument("--episode", help="episode id (default: the next free quiz-NNN or case-NNN)")
    plan.add_argument("--theme", default=DEFAULT_THEME, help="file name in config/themes/")
    plan.add_argument(
        "--no-art",
        action="store_true",
        help="case file: plan the length as `generate --no-art` renders it",
    )

    plan.add_argument(
        "--structure",
        choices=("acts",),
        help="case file: draft the acts structure (ADR 0027) with TODO: lines",
    )
    script = commands.add_parser(
        "script",
        help="write the shape card, script and lint results of an acts spec, with no render",
    )
    script.add_argument("spec", type=Path, help="path to the episode spec JSON")

    theme = commands.add_parser(
        "theme", help="choose a case's look and write cases/<case>/theme.json"
    )
    theme.add_argument("--book", required=True, help="slug of an imported book")
    theme.add_argument("--mystery", type=int, help="omit to write only the case notes templates")
    theme.add_argument("--episode", help="episode id of the video, if it is already in the log")
    theme.add_argument("--force", action="store_true", help="replace an existing theme.json")

    approve = commands.add_parser("approve", help="record that you read an episode spec")
    approve.add_argument("spec", type=Path, help="path to the episode spec JSON")

    generate = commands.add_parser("generate", help="render an approved episode spec to MP4")
    generate.add_argument("spec", type=Path, help="path to the episode spec JSON")
    generate.add_argument("--theme", help="file in config/themes/ (default: see ARCHITECTURE)")
    generate.add_argument("--workers", type=int, help="CPU slots (default: render.max_slots)")
    generate.add_argument(
        "--draft",
        action="store_true",
        help="render an unapproved spec into output/<slug>/<episode>/draft/ for your review",
    )
    generate.add_argument("--no-art", action="store_true", help="draw no book art")
    generate.add_argument(
        "--fresh", action="store_true", help="render every clip again, not from cache/segments/"
    )
    generate.add_argument(
        "--placeholder-plates",
        action="store_true",
        help="with --draft, draw code-made plates that name themselves in place of assets/plates/",
    )
    generate.add_argument(
        "--until-puzzle",
        type=int,
        metavar="N",
        help="with --draft, a case file draft that stops after puzzle N of the video (1 is the "
        "first). It goes to draft-until-N/, never over the full draft",
    )
    generate.add_argument(
        "--silent",
        action="store_true",
        help="no narration and no sound (a case file video has sound by default)",
    )
    release = commands.add_parser(
        "release",
        help="check a finished case video and write its release folder (the tool never uploads)",
    )
    release.add_argument("book", help="book slug")
    release.add_argument("episode", help="episode id of an approved, rendered spec")
    release.add_argument(
        "--review-anyway",
        action="store_true",
        help="when a check FAILs, still write the review folder (marked NOT READY), no logs",
    )
    cold = commands.add_parser(
        "cold-open",
        help="render a case's killer's POV cold open alone, masked and unmasked (ADR 0023)",
    )
    cold.add_argument("book", help="book slug")
    cold.add_argument("episode", help="episode id of a case spec with a pov_cold_open block")
    cold.add_argument("--look", choices=("both", "masked", "unmasked"), default="both")
    cold.add_argument(
        "--contact-sheet", action="store_true", help="write a sheet of the 7 beats' mid frames"
    )
    cold.add_argument(
        "--qa",
        action="store_true",
        help="also run the motion check and a second masked render to compare frames",
    )
    commands.add_parser(
        "make-sounds",
        help="write the original foley and bed into input/audio/ with their licence entries",
    )
    commands.add_parser(
        "voice-audition",
        help="render the audition lines in af_heart and in the custom voice blends, into "
        "work/voice_audition/",
    )
    stems = commands.add_parser(
        "voice-stems", help="list the lines of a case episode with their line IDs and stems"
    )
    stems.add_argument("action", choices=["list"])
    stems.add_argument("spec", type=Path, help="path to the episode spec JSON")
    stems.add_argument("--promote", action="store_true", help="count the book mention lines")
    lint = commands.add_parser(
        "style-lint", help="list the lines of an episode spec that break docs/voice-style.md"
    )
    lint.add_argument("spec", type=Path, help="path to the episode spec JSON")
    commands.add_parser(
        "voice-design",
        help="design the narrator voice from the style prompt in config/voice_qwen.toml and "
        "write a profile into input/voices/profiles/",
    )
    narrate_parser = commands.add_parser(
        "voice-narrate",
        help="speak lines in the designed voice: numbered WAVs, a merged track and "
        "timestamps.json in work/voice_narrate/<profile>/",
    )
    narrate_parser.add_argument("--profile", help="profile id (default: [voice] profile)")
    narrate_parser.add_argument(
        "--lines", type=Path, help="text file, one line each (default: config/voice_audition.txt)"
    )
    narrate_parser.add_argument(
        "--variation", action="store_true", help="add the seeded change of speed and pitch"
    )
    commands.add_parser(
        "import-audio",
        help="convert the library files listed in input/audio/*/sources.toml and write their "
        "licence entries",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0
    try:
        grid_sizes = load_video_grid_sizes(args.root / "config" / "video.toml")
        if args.command == "plan":
            return _plan(args, grid_sizes)
        if args.command == "theme":
            return _theme(args, grid_sizes)
        if args.command == "approve":
            return _approve(args.spec, args.root, grid_sizes)
        if args.command == "generate":
            return _generate(args, grid_sizes)
        if args.command == "still":
            return _still(args, grid_sizes)
        if args.command == "clip":
            return _clip(args, grid_sizes)
        if args.command == "release":
            return _release(args, grid_sizes)
        if args.command == "cold-open":
            return _cold_open(args, grid_sizes)
        if args.command == "make-sounds":
            return _make_sounds(args.root)
        if args.command == "voice-audition":
            return _voice_audition(args.root)
        if args.command == "voice-stems":
            return _voice_stems_list(args, grid_sizes)
        if args.command == "script":
            return _script(args, grid_sizes)
        if args.command == "style-lint":
            return _style_lint(args)
        if args.command == "voice-design":
            return _voice_design(args.root)
        if args.command == "voice-narrate":
            return _voice_narrate(args)
        if args.command == "import-audio":
            return _import_audio(args.root)
        if args.command == "check-pack":
            return _check_pack(args.pack, grid_sizes)
        return _import_book(
            args.pack,
            args.root,
            grid_sizes,
            args.factory_root,
            replace=args.force,
            only_if_changed=args.sync,
        )
    except (
        PackError,
        PlanError,
        ConfigError,
        FontLicenceError,
        AssetLicenceError,
        AudioFileError,
        SourcesError,
        VoiceError,
        DeliveryError,
        RenderError,
        OSError,
    ) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


def _check_pack(pack_path: Path, grid_sizes: frozenset[int]) -> int:
    packs = decode_packs(read_pack_files(pack_path))
    book = parse_book_files(packs, video_grid_sizes=grid_sizes)
    _print_warnings(book.warnings)
    print(f"{book.title} ({book.slug}): {len(book.puzzles)} puzzles, {len(book.assets)} assets")
    for puzzle in book.puzzles:
        counts = {source: 0 for source in ("print", "video")}
        for grid in puzzle.grids:
            counts[grid.source] += 1
        print(
            f"  puzzle {puzzle.position} ({puzzle.type}): {len(puzzle.words)} words, "
            f"{counts['print']} print grid, {counts['video']} video grids"
        )
    if book.filmed:
        print(
            f"  {len(book.filmed)} mysteries in the packs, "
            f"{book.book_only_remaining} only in the book"
        )
    if book.held_cases:
        print(f"  held cases (no new pack): {', '.join(map(str, book.held_cases))}")
    # Only what is safe to see before watching: no solution, hint or clue.
    for mystery in book.story.mysteries if book.story else ():
        own = puzzles_of(book.puzzles, mystery.number)
        narrative = "" if mystery.has_narrative else ", no narrative text (no case file video)"
        print(
            f"  mystery {mystery.number} ({mystery.port}): "
            f"puzzles {own[0].position} to {own[-1].position}{narrative}"
        )
    return 0


def _import_book(
    pack_path: Path,
    root: Path,
    grid_sizes: frozenset[int],
    factory_root: Path | None,
    *,
    replace: bool,
    only_if_changed: bool = False,
) -> int:
    result = import_book(
        FilesystemPackSource(pack_path, factory_root),
        FilesystemBookStore(root / "input" / "books"),
        video_grid_sizes=grid_sizes,
        replace=replace,
        only_if_changed=only_if_changed,
    )
    _print_warnings((*result.book.warnings, *result.warnings))
    if not result.changed:
        print(f"unchanged {result.book.slug}: the stored book already has these files")
        return 0
    print(f"imported {result.book.slug}: {len(result.files)} files into input/books/")
    return 0


def _plan(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    if args.mystery is not None:
        return _plan_case(args, grid_sizes)
    if args.seed is None:
        raise PlanError("a quiz draft needs --seed (for a case file video, pass --mystery)")
    root: Path = args.root
    settings = load_video_settings(root / "config" / "video.toml")
    profile_name = args.profile or "scanning_standard"
    profile = load_profile(root / "config" / "profiles" / f"{profile_name}.toml")
    book = load_imported_book(root, args.book, grid_sizes)
    episode_id = args.episode or next_episode_id(root, book.slug)
    draft = draft_episode(
        book,
        profile,
        settings,
        episode_id=episode_id,
        seed=args.seed,
        audience=args.audience,
        style_id=args.theme,
    )
    path = write_new_spec(root, book.slug, episode_id, draft.text)
    for act_index, act in enumerate(draft.spec.acts):
        targets = sum(len(round_.targets) for round_ in act.rounds)
        print(f"  {act_title(act_index, act.level)}: {len(act.rounds)} round(s), {targets} words")
    minutes = draft.plan.duration_s / 60
    print(
        f"{minutes:.1f} min ({profile.min_s / 60:.0f} to {profile.max_s / 60:.0f} min allowed), "
        f"{len(draft.plan.chapters)} chapters"
    )
    _print_drafted(path, draft.placeholder_count)
    return 0


def _plan_case(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    if args.profile not in (None, CASE_PROFILE):
        raise PlanError(f"a case file video uses the profile {CASE_PROFILE}")
    settings = load_video_settings(root / "config" / "video.toml")
    timings, screens = _case_profile(root)
    load_theme(root / "config" / "themes" / f"{args.theme}.toml")
    book = load_imported_book(root, args.book, grid_sizes)
    # The same art decides the screens here and in `generate`, so the length band is the real one.
    art = _art(root, book, settings, args.no_art).art
    episode_id = args.episode or next_episode_id(root, book.slug, "case")
    config = load_theme_config(root)
    themed = has_theme(root, config, book, args.mystery)
    book_theme = theme_for_book(config.themes.books.get(book.slug), book)
    history = earlier_rows(release_rows(root), book.slug, episode_id)
    draft = draft_case_episode(
        book,
        args.mystery,
        timings,
        screens,
        settings,
        episode_id=episode_id,
        seed=args.seed or 0,
        audience=args.audience,
        style_id=args.theme,
        voiceover=_estimated_voiceover(_audio_settings(root)),
        promote=bool(art and art.cover),
        scenes=bool(art and art.rig),
        themed=themed,
        filmed=book_theme.video_mysteries if book_theme else (),
        game_history=[row["mini_games"].split(";") for row in history if row["mini_games"]],
    )
    text = draft.text
    if args.structure == "acts":
        if not themed:
            raise PlanError("the acts structure needs a themed case: run `theme` first")
        text = acts_draft(text, find_mystery(book, args.mystery)[0])
        spec = parse_case_spec(text, book, allow_placeholders=True)
        path = write_new_spec(root, book.slug, episode_id, text)
        _print_drafted(path, count_placeholders((spec.title, *spec.all_lines())))
        return 0
    path = write_new_spec(root, book.slug, episode_id, text)
    for choice in draft.spec.rounds:
        print(f"  puzzle {choice.puzzle}: {choice.grid_id}")
    seconds = draft.plan.duration_s
    print(f"{seconds / 60:.1f} min, {len(draft.plan.chapters)} chapters")
    if not draft.within_length:
        band = f"{screens.length_min_s / 60:.0f} to {screens.length_max_s / 60:.0f} min"
        print(f"warning: the video is outside {band}", file=sys.stderr)
    _print_drafted(path, draft.placeholder_count)
    return 0


def _print_drafted(path: Path, placeholders: int) -> None:
    print(f"wrote {path}")
    print(
        f"next: replace the {placeholders} lines that start with TODO:, "
        "read the spec, then run approve"
    )


def _audio_settings(root: Path) -> AudioSettings:
    return load_audio_settings(root / "config" / "audio.toml")


def _estimated_voiceover(audio: AudioSettings) -> Voiceover:
    wpm, speed = audio.voice.speech_wpm, audio.voice.speed
    return Voiceover(audio.narration, lambda text: estimated_speech_s(text, wpm, speed))


def _case_dressing(
    root: Path, book: Book, spec: CaseEpisodeSpec, settings: VideoSettings, art: ArtSet | None
) -> tuple[CaseLook, ThemeSkin] | None:
    """The case's own look and colours, or None when it has no `theme.json` (ADR 0016)."""
    thumbnail = load_release_settings(root / "config" / "release.toml").thumbnail
    room = art.background(spec.mystery) if art else None
    return load_case_look(
        root,
        load_theme_config(root),
        book,
        spec.mystery,
        episode=spec.episode_id,
        seed=spec.seed,
        stage_size=(settings.stage.width, settings.stage.height),
        rig=art.rig if art else None,
        face=RigFace(thumbnail.expressions, thumbnail.brow_box, thumbnail.pupil_fill),
        date=datetime.date.today().isoformat(),
        suspects=art.suspects if art else (),
        portrait_window=(settings.case_look.portrait_top, settings.case_look.portrait_height),
        room=room.path if room else "",
        room_behind_puzzles=settings.case_look.room_behind_puzzles,
        companion=art.companion if art else None,
        dog_pose=settings.case_look.dog_pose,
        motion_steps=settings.case_look.motion_steps,
        breathe_px=settings.character.breathe_px,
        culprit_expression=settings.case_look.culprit_expression,
    )


def _warn_repetition(
    root: Path, book: Book, spec: CaseEpisodeSpec, plan: EpisodePlan, spec_text: str
) -> None:
    """Warn about lines, break order and still time that copy the last videos (Run E item 6a).
    It never blocks: a draft and a final render both go on."""
    rules = load_repetition_rules(root / "config" / "repetition.toml")
    history = earlier_rows(release_rows(root), book.slug, spec.episode_id)
    findings = repetition_findings(
        json.loads(spec_text), round_list(plan), read_earlier(root, history), rules
    )
    for finding in findings:
        print(f"warning: repetition: {finding}", file=sys.stderr)


def _style_findings(root: Path, spec_text: str) -> list[str]:
    """What in the spec's own lines sounds written and not spoken (docs/voice-style.md)."""
    rules = load_style_rules(root / "config" / "style.toml")
    return style_findings(spec_lines(json.loads(spec_text)), rules)


def _script_report(
    root: Path,
    book: Book,
    spec: CaseEpisodeSpec,
    spec_text: str,
    settings: VideoSettings,
) -> tuple[EpisodePlan, list[Check]]:
    """An acts spec as planned with estimated speech, and its script checks (ADR 0027)."""
    art = _art(root, book, settings, False).art
    themed = has_theme(root, load_theme_config(root), book, spec.mystery)
    plan = plan_case_episode(
        spec,
        book,
        *_case_profile(root),
        settings,
        _estimated_voiceover(_audio_settings(root)),
        promote=bool(art and art.cover),
        scenes=bool(art and art.rig),
        themed=themed,
    )
    history = earlier_rows(release_rows(root), book.slug, spec.episode_id)
    # An earlier video of this same case is the one being replaced, not a neighbour of it.
    earlier = [
        (item.label, item.spec)
        for item in read_earlier(root, history)
        if (item.spec.get("book_slug"), item.spec.get("mystery")) != (book.slug, spec.mystery)
    ]
    checks = script_checks(
        spec,
        json.loads(spec_text),
        find_mystery(book, spec.mystery)[0],
        plan,
        earlier,
        load_script_rules(root / "config" / "script_lint.toml"),
    )
    if themed:
        book_theme = theme_for_book(load_theme_config(root).themes.books[book.slug], book)
        said = [spec.hook, *(cue.text for cue in plan.cues)]
        checks += book_checks(book, spec, book_theme, history, said)
    return plan, checks


def _require_script(checks: list[Check]) -> None:
    failed = [check for check in checks if check.status == FAIL]
    for check in failed:
        print(f"FAIL {check.name}: {check.detail}", file=sys.stderr)
    if failed:
        raise PlanError("fix the script rules above first (`script <spec>` lists them all)")


def _script(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    spec_text, mode, slug = read_spec_header(read_spec(args.spec))
    if mode != CASE_MODE:
        raise PackError("spec", "only a case file video has a script")
    book = load_imported_book(root, slug, grid_sizes)
    spec = parse_case_spec(
        spec_text, book, moment_rules=load_moment_rules(root / "config" / "moments.toml")
    )
    if spec.acts is None:
        raise PackError("spec", "`script` reads an acts spec (structure: acts)")
    settings = load_video_settings(root / "config" / "video.toml")
    plan, checks = _script_report(root, book, spec, spec_text, settings)
    mystery = find_mystery(book, spec.mystery)[0]
    out = root / "output" / slug / spec.episode_id / "script"
    out.mkdir(parents=True, exist_ok=True)
    order = [" ".join(step.deduction) for step in reveal_order(mystery)]
    card = card_text(
        shape_card(json.loads(spec_text)), spec.episode_id, plan.duration_s / 60, order
    )
    rows = [f"- **{check.status}** {check.name}: {check.detail}" for check in checks]
    files = {
        "shape-card.md": card,
        "script.txt": script_text(plan),
        "lint.md": "\n".join([f"# Script checks: {spec.episode_id}", "", *rows]) + "\n",
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out / name}")
    screens = _case_profile(root)[1]
    minutes = plan.duration_s / 60
    print(f"about {minutes:.1f} min (estimated speech)")
    if not screens.acts_length_min_s <= plan.duration_s <= screens.acts_length_max_s:
        print("warning: the video is outside the acts length band", file=sys.stderr)
    for check in checks:
        if check.status != "PASS":
            print(f"{check.status} {check.name}: {check.detail}")
    return 1 if any(check.status == FAIL for check in checks) else 0


def _style_lint(args: argparse.Namespace) -> int:
    """Report only, so it also reads a spec that still has placeholders."""
    spec_text, mode, _slug = read_spec_header(read_spec(args.spec))
    if mode != CASE_MODE:
        raise PackError("spec", "only a case file video has narration lines")
    findings = _style_findings(args.root, spec_text)
    for finding in findings:
        print(f"style: {finding}")
    print(f"{len(findings)} style findings in {args.spec.name}")
    return 0


def _check_book_rules(
    root: Path,
    book: Book,
    spec: CaseEpisodeSpec,
    settings: VideoSettings,
    promote: bool,
    draft: bool,
    pov_facts: ColdOpenFacts | None,
) -> str:
    """The cap, the book-only cases and the teaser of a themed case. A draft only warns.
    Returns the teaser line for the description."""
    config = load_theme_config(root)
    said = spoken_texts(
        spec,
        book,
        *_case_profile(root),
        settings,
        _audio_settings(root).narration,
        promote=promote,
        themed=True,
        pov_facts=pov_facts,
    )
    history = earlier_rows(release_rows(root), book.slug, spec.episode_id)
    book_theme = theme_for_book(config.themes.books[book.slug], book)
    failed = [
        check
        for check in book_checks(book, spec, book_theme, history, [spec.hook, *said])
        if check.status == FAIL
    ]
    for check in failed:
        print(f"warning: {check.name}: {check.detail}", file=sys.stderr)
    if failed and not draft:
        raise PlanError("fix the book rules above before the final render")
    return spec.lines.get("teaser_close") or spec.lines.get("teaser_book", "")


def _theme(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    config = load_theme_config(root)
    book = load_imported_book(root, args.book, grid_sizes)
    for path in write_notes_templates(root, config, book):
        print(f"wrote {path}")
    if args.mystery is None:
        return 0
    folder, theme, guesses = write_theme(
        root, config, book, args.mystery, episode=args.episode or "", force=args.force
    )
    print(f"wrote {folder / 'theme.json'}: {theme.setting_type}, palette {theme.palette}")
    print(f"wrote {folder / 'missing-inputs.md'} ({len(guesses)} guesses to check)")
    return 0


def _sound_job(
    root: Path,
    spec: CaseEpisodeSpec,
    book: Book,
    settings: VideoSettings,
    until_puzzle: int | None = None,
    promote: bool = False,
    themed: bool = False,
    pov_facts: ColdOpenFacts | None = None,
) -> tuple[SoundJob, Voiceover]:
    """Check the sound files, then synthesize every line, so the plan can use real lengths."""
    audio = _audio_settings(root)
    files = sound_files(audio, audio_dir(root))
    synth = _speech_synth(root, audio, book.slug)
    profile = _case_profile(root)
    try:
        clips, voiceover = voice_lines(
            spec,
            book,
            *profile,
            settings,
            audio.narration,
            synth,
            until_puzzle,
            promote,
            themed,
            pov_facts,
        )
        breaths = _spoken_breaths(audio, synth) or files.breaths
    finally:
        getattr(synth, "close", lambda: None)()  # the custom voice runs a child process
    print(f"narration: {len(clips)} lines, {synth.new_clips} new clips")
    _report_stems(root, audio, book.slug, list(clips))
    job = SoundJob(
        audio,
        {text: clip.path for text, clip in clips.items()},
        files.foley,
        files.beds,
        files.stingers,
        breaths,
        files.room,
        _pov_track(root, spec, pov_facts, settings, audio) if pov_facts is not None else None,
    )
    return job, voiceover


def _spoken_breaths(audio: AudioSettings, synth) -> tuple[Path, ...]:
    """The narrator's own breath clips, if `breath_source` is "voice". Empty otherwise."""
    if audio.mix.breath_source != "voice":
        return ()
    return tuple(synth.clip(text).path for text in audio.mix.breath_texts)


def _print_loudness(result: SoundResult, audio: AudioSettings) -> None:
    target = audio.loudness
    print(
        f"wrote {result.report}: {result.integrated_lufs:.1f} LUFS, "
        f"true peak {result.true_peak_db:.1f} dBFS, gain {result.gain_db:.1f} dB"
    )
    if abs(result.integrated_lufs - target.integrated_lufs) > target.tolerance_lu:
        print(
            f"warning: loudness is more than {target.tolerance_lu} LU off target", file=sys.stderr
        )
    if result.true_peak_db > target.true_peak_db:
        print("warning: the true peak is above the target", file=sys.stderr)


def _pov_facts(root: Path, book: Book, spec: CaseEpisodeSpec) -> ColdOpenFacts | None:
    """The fact sheet of a spec's POV cold open, read beside the pack (ADR 0023), or None."""
    if spec.pov_cold_open is None:
        return None
    mystery, _puzzles = find_mystery(book, spec.mystery)
    sheet = root / "input" / "books" / book.slug / CASE_FOLDER / sheet_name(mystery.number)
    if not sheet.is_file():
        raise PlanError(
            f"no cold open fact sheet: {sheet} is missing. In the factory, run its `cold-open` "
            "command, approve the sheet, then run `video-pack`. Then run import-book again."
        )
    return parse_cold_open_facts(sheet.read_text(encoding="utf-8"), mystery, sheet.name)


def _cold_open_art(
    root: Path, book: Book, mystery, facts: ColdOpenFacts, settings: VideoSettings, art
) -> ColdOpenArt:
    """The rigs, room, fonts and accent a POV cold open renders with. Shared by the standalone
    `cold-open` command (Run A) and a full video's POV segments (Run B)."""
    pov = settings.pov_cold_open
    rigs = {
        rig.character.name: rig
        for rig in (art.suspects if art else ())
        if rig.character.mystery == mystery.number
    }
    room = art.background(mystery.number) if art else None
    for needed, name in ((facts.pov_figure, "POV_FIGURE"), (facts.frame_target, "FRAME_TARGET")):
        if needed not in rigs:
            raise PlanError(f"{name} {needed!r} has no cleared rig in the pack")
    if room is None:
        raise PlanError(f"mystery {mystery.number} has no cleared case background")
    config = load_theme_config(root)
    folder = case_folder(root, config, book, mystery.number)
    if folder is None or not (folder / "theme.json").is_file():
        raise PlanError("the case has no theme.json: run `theme` first")
    theme = parse_theme(
        (folder / "theme.json").read_text(encoding="utf-8"), config.library, config.themes
    )
    fonts = FontRegistry(fonts_dir(root))
    home = root / pov.hyperframes_home
    gsap = home / "node" / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    if not gsap.is_file():
        raise PlanError(f"GSAP is not installed: {gsap} is missing. See ARCHITECTURE (cold open)")
    return ColdOpenArt(
        rigs[facts.pov_figure],
        rigs[facts.frame_target],
        Path(room.path),
        fonts.path(pov.font),
        fonts.path(pov.title_font),
        gsap,
        config.library.palettes[theme.palette].accent,
    )


def _pov_still(
    root: Path,
    book: Book,
    spec: CaseEpisodeSpec,
    facts: ColdOpenFacts,
    settings: VideoSettings,
    art,
) -> Path:
    """The beat-7 still PNG of the masked cold open: rendered once from the same HyperFrames
    project the opening segment uses, at beat 7's middle. The flash, the fake-out caption and
    every case board draw this one picture (ADR 0023)."""
    pov = settings.pov_cold_open
    mystery, _puzzles = find_mystery(book, spec.mystery)
    lines = place_lines(spec.pov_cold_open.lines, pov)
    card = location_card_line(f"{facts.location.text} · {facts.time.text}", pov)
    folder = root / "cache" / "cold_open" / book.slug
    folder.mkdir(parents=True, exist_ok=True)
    project = folder / f"{spec.episode_id}-page"
    write_cold_open_project(
        project,
        _cold_open_art(root, book, mystery, facts, settings, art),
        lines,
        card,
        pov,
        settings.stage,
    )
    raw = folder / f"{spec.episode_id}-masked.mp4"
    runner = HyperFramesRunner(root / pov.hyperframes_home, pov.hyperframes_workers)
    runner.render(project, raw, project / "variables-masked.json", settings.stage.fps)
    still = folder / f"{spec.episode_id}-beat7.png"
    grab_frame(raw, pov_beats(pov)[7].middle_s, still)
    return still


def _pov_track(
    root: Path,
    spec: CaseEpisodeSpec,
    facts: ColdOpenFacts,
    settings: VideoSettings,
    audio: AudioSettings,
) -> Path:
    """The cold open's pre-mixed sound track. The sound mix places this one file at the masked
    opening and again at the unmasked replay, muting the bed beneath it (ADR 0023)."""
    pov = settings.pov_cold_open
    assert spec.pov_cold_open is not None
    lines = place_lines(spec.pov_cold_open.lines, pov)
    folder = root / "cache" / "cold_open" / spec.book_slug
    folder.mkdir(parents=True, exist_ok=True)
    wav = folder / f"{spec.episode_id}.wav"
    mix_cold_open(
        sound_cues(pov, lines, f"{facts.location.text} · {facts.time.text}"),
        LicensedFolder(audio_dir(root) / "cold_open"),
        audio.cold_open_mix,
        pov_length_s(pov),
        drone_gap(pov),
        pov_beats(pov)[7].end_s,
        audio.mix.sample_rate,
        wav,
    )
    return wav


def _cold_open(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    """Render the cold open alone (ADR 0023, Run A). It changes no full video."""
    root: Path = args.root
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.episode):
        raise PackError("episode", f"invalid episode id {args.episode!r}")
    book = load_imported_book(root, args.book, grid_sizes)
    spec_text, mode, _slug = read_spec_header(
        read_spec(root / "input" / "episodes" / book.slug / f"{args.episode}.json")
    )
    if mode != CASE_MODE:
        raise PlanError("cold-open works on a case file spec")
    found = read_cold_open_only(spec_text, book)
    mystery = found.mystery
    sheet = root / "input" / "books" / book.slug / CASE_FOLDER / sheet_name(mystery.number)
    if not sheet.is_file():
        raise PlanError(
            f"no cold open fact sheet: {sheet} is missing. In the factory, run its `cold-open` "
            "command, approve the sheet, then run `video-pack`. Then run import-book again."
        )
    facts = parse_cold_open_facts(sheet.read_text(encoding="utf-8"), mystery, sheet.name)
    check_mask(facts)
    settings = load_video_settings(root / "config" / "video.toml")
    pov = settings.pov_cold_open
    lines = place_lines(found.choice.lines, pov)
    card = location_card_line(f"{facts.location.text} · {facts.time.text}", pov)
    art = _art(root, book, settings, off=False).art
    fonts = FontRegistry(fonts_dir(root))
    home = root / pov.hyperframes_home
    work = root / "work" / "cold_open" / book.slug / found.episode_id
    project = work / "page"
    write_cold_open_project(
        project,
        _cold_open_art(root, book, mystery, facts, settings, art),
        lines,
        card,
        pov,
        settings.stage,
    )
    audio = _audio_settings(root)
    wav = work / "cold-open.wav"
    mix_cold_open(
        sound_cues(pov, lines, card.text),
        LicensedFolder(audio_dir(root) / "cold_open"),
        audio.cold_open_mix,
        pov_length_s(pov),
        drone_gap(pov),
        pov_beats(pov)[7].end_s,
        audio.mix.sample_rate,
        wav,
    )
    runner = HyperFramesRunner(home, pov.hyperframes_workers)
    out = root / "output" / book.slug / found.episode_id / "cold-open"
    out.mkdir(parents=True, exist_ok=True)
    looks = ("masked", "unmasked") if args.look == "both" else (args.look,)
    raws = {}
    for look in looks:
        raws[look] = work / f"{look}.mp4"
        runner.render(project, raws[look], project / f"variables-{look}.json", settings.stage.fps)
        final = out / f"cold-open-{look}.mp4"
        run_tool(mux_args(raws[look], wav, final))
        print(f"wrote {final}")
    if args.contact_sheet:
        _cold_open_sheet(pov, raws, work, fonts, out / "contact-sheet.png")
    if args.qa:
        _cold_open_qa(pov, settings.stage.fps, runner, project, work, raws, out)
    return 0


def _cold_open_sheet(pov, raws: dict[str, Path], work: Path, fonts, out: Path) -> None:
    beats = pov_beats(pov)[1:]
    rows = []
    for look, raw in raws.items():
        frames = []
        for beat in beats:
            frame = work / f"sheet-{look}-{beat.number}.png"
            grab_frame(raw, beat.middle_s, frame)
            frames.append(frame)
        rows.append((look, frames))
    labels = [f"beat {beat.number}, {beat.middle_s:.2f} s" for beat in beats]
    contact_sheet(rows, labels, fonts, pov.font, out)
    print(f"wrote {out}")


def _cold_open_qa(pov, fps: int, runner, project: Path, work: Path, raws, out: Path) -> None:
    """The motion check on a render with no camera move and no grain, then a second masked
    render whose frames must match the first. The numbers go to `cold-open-qa.md`."""
    still_render = work / "qa.mp4"
    runner.render(project, still_render, project / "variables-qa.json", fps)
    shares = changed_shares(sample_frames(still_render, pov.motion_sample_s), pov.motion_level)
    beat7 = pov_beats(pov)[7].start_s
    pairs = motion_pairs(shares, pov.motion_sample_s, (beat7, beat7 + pov.stillness_s))
    failing = still_pairs(pairs, pov.motion_min_share)
    first = raws.get("masked") or work / "masked.mp4"
    if not first.is_file():
        runner.render(project, first, project / "variables-masked.json", fps)
    second = work / "masked-repeat.mp4"
    runner.render(project, second, project / "variables-masked.json", fps)
    one, two = frame_hashes(first), frame_hashes(second)
    differing = [i for i, (a, b) in enumerate(zip(one, two, strict=False)) if a != b]
    rows = [
        f"| {pair.start_s:.1f} | {pair.changed_share:.4f} | "
        f"{'exempt' if pair.exempt else ('FAIL' if pair in failing else 'ok')} |"
        for pair in pairs
    ]
    report = "\n".join(
        [
            "# Cold open QA (generated by `cold-open --qa`)",
            "",
            f"Motion check: a frame every {pov.motion_sample_s:g} s of the `qa` render (no camera "
            f"move, no grain). A pair passes when over {pov.motion_min_share:.2%} of pixels "
            f"change by more than {pov.motion_level}. Failing pairs: {len(failing)}.",
            "",
            "| from s | changed share | result |",
            "|---|---|---|",
            *rows,
            "",
            f"Repeat render: {len(one)} and {len(two)} frames, {len(differing)} differ "
            f"(first: {differing[:5]}).",
            "",
        ]
    )
    (out / "cold-open-qa.md").write_text(report, encoding="utf-8")
    print(
        f"motion check: {len(failing)} still pairs of {len(pairs)}; repeat: "
        f"{len(differing)} of {len(one)} frames differ"
    )
    print(f"wrote {out / 'cold-open-qa.md'}")


def _make_sounds(root: Path) -> int:
    for path in make_sounds(audio_dir(root), _audio_settings(root).mix):
        print(f"wrote {path}")
    return 0


def _delivered(root: Path, audio: AudioSettings, voice, *, native_speed: bool = False):
    """A voice that also reads a line's markers and speed (ADR 0025, amendment 1)."""
    return DeliverySpeechSynth(
        voice,
        root / "cache" / "tts_delivery",
        audio.delivery,
        audio.mix.sample_rate,
        native_speed=native_speed,
    )


def _generated_voice(root: Path, audio: AudioSettings):
    """The narrator voice that `config/audio.toml` names. Kokoro `af_heart` is the fallback."""
    native_speed = False
    if audio.voice.engine == "custom":
        custom = load_custom_voice(root / "config" / "voice_custom.toml")
        voice = ChatterboxSpeechSynth(
            root, root / "cache" / "tts_custom", custom, root / "work" / "voice"
        )
    elif audio.voice.engine == "qwen":
        qwen, _design = load_qwen_settings(root / "config" / "voice_qwen.toml")
        voice = local_qwen_synth(root, qwen)
    else:
        voice = KokoroSpeechSynth(
            root / "input" / "models" / "kokoro", root / "cache" / "tts", audio.voice
        )
        native_speed = True  # Kokoro reads a line's own speed itself
    return _delivered(root, audio, voice, native_speed=native_speed)


def _stem_folder(root: Path, stems: StemSettings, slug: str) -> Path:
    return root / "input" / "voices" / stems.folder / slug


def _speech_synth(root: Path, audio: AudioSettings, slug: str | None = None):
    """The generated voice, wrapped to read the owner's recorded stems when the book has a stem
    folder (ADR 0025). A line with no stem is still generated."""
    generated = _generated_voice(root, audio)
    if slug is None:
        return generated
    stems = load_stem_settings(root / "config" / "voice_stems.toml")
    folder = _stem_folder(root, stems, slug)
    if not folder.is_dir():
        return generated
    return StemSpeechSynth(
        folder,
        root / "cache" / "tts_stems",
        stems,
        generated,
        lambda source, out: decode_stem(source, out, stems),
        file_sha256,
        wav_seconds,
    )


def _report_stems(root: Path, audio: AudioSettings, slug: str, texts: list[str]) -> None:
    stems = load_stem_settings(root / "config" / "voice_stems.toml")
    folder = _stem_folder(root, stems, slug)
    if not folder.is_dir():
        return
    report = stem_report(folder, texts, stems.suffixes)
    used = sum(status.file is not None for status in report)
    print(f"stems: {used} of {len(texts)} lines use a recorded stem")
    for path in unused_stems(folder, texts, stems.suffixes):
        print(
            f"warning: stem {path.name} matches no line (the line may have changed)",
            file=sys.stderr,
        )


def _voice_stems_list(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    """Print each line of a case episode with its line ID and its stem. The owner records a line
    and names the file `<line ID>.wav` or `.mp3` in input/voices/stems/<book slug>/."""
    root: Path = args.root
    raw = read_spec(args.spec)
    spec_text, mode, slug = read_spec_header(raw)
    if mode != CASE_MODE:
        raise PackError("spec", "only a case file video has narration lines")
    book = load_imported_book(root, slug, grid_sizes)
    settings = load_video_settings(root / "config" / "video.toml")
    spec = parse_case_spec(
        spec_text, book, moment_rules=load_moment_rules(root / "config" / "moments.toml")
    )
    texts = spoken_texts(
        spec,
        book,
        *_case_profile(root),
        settings,
        _audio_settings(root).narration,
        promote=args.promote,
        themed=True,
        pov_facts=_pov_facts(root, book, spec),
    )
    stems = load_stem_settings(root / "config" / "voice_stems.toml")
    folder = _stem_folder(root, stems, slug)
    print(f"stem folder: {folder} (not in git)")
    for status in stem_report(folder, texts, stems.suffixes):
        mark = status.file.name if status.file else "-"
        print(f"{status.line}  {mark:<20}  {status.text}")
    return 0


def _voice_design(root: Path) -> int:
    audio = _audio_settings(root)
    qwen, design = load_qwen_settings(root / "config" / "voice_qwen.toml")
    folder = design_voice(root, qwen, design, audio.audio_import, root / "work" / "voice")
    print(
        f"wrote {folder}: listen to reference.wav, then set [voice] profile "
        "in config/voice_qwen.toml"
    )
    return 0


def _voice_narrate(args: argparse.Namespace) -> int:
    root: Path = args.root
    audio = _audio_settings(root)
    qwen, _design = load_qwen_settings(root / "config" / "voice_qwen.toml")
    if args.profile:
        qwen = replace(qwen, profile=args.profile)
    lines = read_lines(
        (args.lines or root / "config" / "voice_audition.txt").read_text(encoding="utf-8")
    )
    if args.variation:
        audio = replace(audio, delivery=replace(audio.delivery, variation=True))
    lines = [spoken_line(line, f"line {number}") for number, line in enumerate(lines, start=1)]
    synth = _delivered(root, audio, local_qwen_synth(root, qwen))
    try:
        files = narrate(
            synth,
            lines,
            root / "work" / "voice_narrate" / qwen.profile,
            audio.mix.sample_rate,
            audio.narration,
        )
    finally:
        synth.close()
    for path in files:
        print(f"wrote {path}")
    return 0


def _voice_audition(root: Path) -> int:
    audio = _audio_settings(root)
    custom = load_custom_voice(root / "config" / "voice_custom.toml")
    lines = read_lines((root / "config" / "voice_audition.txt").read_text(encoding="utf-8"))
    base = ChatterboxSpeechSynth(
        root, root / "cache" / "tts_custom", custom, root / "work" / "voice"
    )
    voices = {
        "af_heart": KokoroSpeechSynth(
            root / "input" / "models" / "kokoro", root / "cache" / "tts", audio.voice
        ),
        **{
            f"blend_{round(weight * 100):03d}": base.with_friend_weight(weight)
            for weight in custom.audition_weights
        },
    }
    try:
        files = audition(voices, lines, root / "work" / "voice_audition", audio.mix.sample_rate)
    finally:
        for synth in voices.values():
            getattr(synth, "close", lambda: None)()
    for path in files:
        print(f"wrote {path}")
    for path in _humanized_audition(root, audio, lines):
        print(f"wrote {path}")
    return 0


def _humanized_audition(root: Path, audio: AudioSettings, lines: list[str]) -> list[Path]:
    """`af_heart` again, with the gap jitter, pauses and room tone that a video has. One file has
    the owner's recorded breaths and one has breaths that `af_heart` says, to compare by ear."""
    rate = audio.mix.sample_rate
    folder = root / "work" / "voice_audition"
    spoken = [
        (text, read_wav(folder / "af_heart" / f"{number:02d}.wav", rate))
        for number, text in enumerate(lines, start=1)
    ]
    synth = KokoroSpeechSynth(
        root / "input" / "models" / "kokoro", root / "cache" / "tts", audio.voice
    )
    written = []
    for source, name in (("recorded", "af_heart_human"), ("voice", "af_heart_human_voice")):
        settings = replace(audio, mix=replace(audio.mix, breath_source=source))
        paths = (
            _spoken_breaths(settings, synth)
            if source == "voice"
            else sound_files(settings, audio_dir(root)).breaths
        )
        files = sound_files(settings, audio_dir(root))
        track = humanized(
            spoken,
            [shaped_breath(read_wav(path, rate), settings.mix) for path in paths],
            read_wav(files.room, rate) if files.room else None,
            settings.mix,
            settings.narration,
        )
        write_wav(folder / f"{name}.wav", track, rate)
        written.append(folder / f"{name}.wav")
    return written


def _import_audio(root: Path) -> int:
    audio = _audio_settings(root)
    for folder, level in (
        ("beds", "bed"),
        ("foley", "effect"),
        ("breaths", "effect"),
        ("room", "bed"),
    ):
        folder_path = audio_dir(root) / folder
        if folder in ("breaths", "room") and not (folder_path / "sources.toml").is_file():
            continue  # the owner's own recordings are optional
        for path in import_audio(folder_path, audio.mix, audio.audio_import, level):
            print(f"wrote {path}")
    return 0


def _case_profile(root: Path) -> tuple[CaseRoundSettings, CaseEpisodeSettings]:
    path = root / "config" / "profiles" / f"{CASE_PROFILE}.toml"
    return load_case_profile(path), load_case_episode(path)


def _approve(spec_path: Path, root: Path, grid_sizes: frozenset[int]) -> int:
    # Approval records that the owner read these exact bytes, and the book content they use.
    # `generate` parses and validates.
    raw = read_spec(spec_path)
    spec_text, mode, slug = read_spec_header(raw)
    book = load_imported_book(root, slug, grid_sizes)
    if mode == CASE_MODE and json.loads(spec_text).get("structure") == "acts":
        settings = load_video_settings(root / "config" / "video.toml")
        spec = parse_case_spec(
            spec_text, book, moment_rules=load_moment_rules(root / "config" / "moments.toml")
        )
        _require_script(_script_report(root, book, spec, spec_text, settings)[1])
    digest = content_digest(spec_text, book)
    record = approval_record(raw, datetime.date.today().isoformat(), digest)
    print(f"approved {spec_path.name}: wrote {write_approval(spec_path, record).name}")
    return 0


def _generate(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    until: int | None = args.until_puzzle
    if until is not None and not args.draft:
        raise PackError("--until-puzzle", "a short video is only a draft: add --draft")
    if args.placeholder_plates and not args.draft:
        raise PackError("--placeholder-plates", "placeholder plates are only for a draft")
    raw = read_spec(args.spec)
    spec_text, mode, slug = read_spec_header(raw)
    book = load_imported_book(root, slug, grid_sizes)
    if not args.draft:
        require_approval(raw, read_approval(args.spec), content_digest(spec_text, book))
    settings = load_video_settings(root / "config" / "video.toml")
    # Parse the spec first, so a spec fault shows before any art is read.
    if until is not None and mode != CASE_MODE:
        raise PackError("--until-puzzle", "only a case file video can stop after a puzzle")
    if mode == CASE_MODE:
        spec = parse_case_spec(
            spec_text, book, moment_rules=load_moment_rules(root / "config" / "moments.toml")
        )
    else:
        spec = parse_episode_spec(spec_text, book)
    check_printed_cap(
        [spec_text, *read_book_specs(root, slug)],
        book,
        load_max_printed_grids(root / "config" / "video.toml"),
    )
    draft_folder = "draft" if until is None else f"draft-until-{until}"
    art_build = _art(root, book, settings, args.no_art)
    art = art_build.art
    _safe(build_layout(settings, bool(art and art.scenes)), settings)
    dressing, teaser = None, ""
    facts: ColdOpenFacts | None = None
    if mode == CASE_MODE:
        _safe(build_screen_layout(settings, bool(art and art.cover)), settings)
        promote = bool(art and art.cover)
        dressing = _case_dressing(root, book, spec, settings, art)
        facts = _pov_facts(root, book, spec)
        if dressing:
            teaser = _check_book_rules(root, book, spec, settings, promote, args.draft, facts)
        if spec.acts is not None and not args.draft:
            _require_script(_script_report(root, book, spec, spec_text, settings)[1])
        sound, voiceover = (
            (None, None)
            if args.silent
            else _sound_job(root, spec, book, settings, until, promote, dressing is not None, facts)
        )
        plan = plan_case_episode(
            spec,
            book,
            *_case_profile(root),
            settings,
            voiceover,
            promote=promote,
            scenes=bool(art and art.rig),
            until_puzzle=until,
            themed=dressing is not None,
            pov_facts=facts,
        )
        theme_name = args.theme or spec.style_id
    else:
        plan = plan_episode(spec, book, settings)
        sound = None  # quiz narration is not built (Q5 plan: case file only)
        theme_name = args.theme or DEFAULT_THEME
    if mode == CASE_MODE and until is None:
        folder = draft_folder if args.draft else ""
        _write_fair_play(root, book, spec, plan, folder, args.draft)
    if mode == CASE_MODE:
        _warn_repetition(root, book, spec, plan, spec_text)
        for finding in _style_findings(root, spec_text):
            print(f"warning: style: {finding}", file=sys.stderr)
    look, theme = dressing or (None, load_theme(root / "config" / "themes" / f"{theme_name}.toml"))
    pov_art, pov_still = None, None
    if facts is not None:
        mystery_for_pov, _puzzles = find_mystery(book, spec.mystery)
        pov_art = _cold_open_art(root, book, mystery_for_pov, facts, settings, art)
        pov_still = _pov_still(root, book, spec, facts, settings, art)
    moments = _moment_stage(root, spec, args.placeholder_plates) if mode == CASE_MODE else None
    _check_segments(
        plan, attribution_badge(book), settings, theme, root, art, look, pov_still, moments
    )
    # Quiz videos get no description or tags (no new work for that mode).
    listing, upload = None, None
    if mode == CASE_MODE:
        upload = load_upload_settings(root / "config" / "upload.toml")
        listing = Listing(
            spec.hook,
            book.title,
            spec.audience,
            narrated=sound is not None,
            amazon_link=upload.link_for(book.slug, book.amazon_url),
            teaser=teaser,
            cold_open=spec.pov_cold_open is not None,
        )
    if mode == CASE_MODE and spec.retold:
        _write_story_review(root, book, spec, draft_folder if args.draft else "")
    slots = args.workers or settings.render.max_slots
    note = " [DRAFT: spec not approved]" if args.draft else ""
    print(
        f"{len(plan.segments)} segments, {plan.total_frames} frames, "
        f"{plan.duration_s:.1f} s, {slots} slot(s){note}"
    )
    result = render_episode(
        plan,
        settings=settings,
        theme=theme,
        root=root,
        book_slug=book.slug,
        episode_id=spec.episode_id,
        badge_text=attribution_badge(book),
        slots=slots,
        draft=args.draft,
        draft_folder=draft_folder,
        sound=sound,
        art=art,
        listing=listing,
        upload=upload,
        look=look,
        pov_art=pov_art,
        pov_still=pov_still,
        fresh=args.fresh,
        moments=moments,
    )
    print(f"wrote {result.video} ({result.clips.seconds:.1f} s of clip render)")
    if result.sound is not None and sound is not None:
        _print_loudness(result.sound, sound.settings)
    print(f"wrote {result.chapters}")
    print(f"wrote {result.script}")
    print(f"wrote {result.rounds}")
    for extra in (result.description, result.tags):
        if extra:
            print(f"wrote {extra}")
    scene_folder = result.video.parent / SCENE_FOLDER
    print(f"wrote {len(plan.chapters)} scene files in {scene_folder}")
    if mode == CASE_MODE:
        mystery_of_sheet, puzzles = find_mystery(book, spec.mystery)
        sheet = scene_folder / SHEET_NAME
        sheet.write_text(
            sheet_text(spec_text, plan, scenes_of(plan), retold_sources(mystery_of_sheet, puzzles)),
            encoding="utf-8",
        )
        print(f"wrote {sheet}")
    for line in scene_report(scene_folder, plan, result.clips.keys, result.clips.rendered, sound):
        print(line)
    _print_art_report(art_build)
    return 0


def _release(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.episode):
        raise PackError("episode", f"invalid episode id {args.episode!r}")
    book = load_imported_book(root, args.book, grid_sizes)
    spec_path = root / "input" / "episodes" / book.slug / f"{args.episode}.json"
    raw = read_spec(spec_path)
    spec_text, mode, _slug = read_spec_header(raw)
    # The release is of an approved spec, and of the book content that it was approved with.
    require_approval(raw, read_approval(spec_path), content_digest(spec_text, book))
    if mode != CASE_MODE:
        raise PlanError("release works on a case file episode")
    settings = load_video_settings(root / "config" / "video.toml")
    spec = parse_case_spec(
        spec_text, book, moment_rules=load_moment_rules(root / "config" / "moments.toml")
    )
    rules = load_release_settings(root / "config" / "release.toml")
    if spec.acts is not None:
        screens = _case_profile(root)[1]
        band = (screens.acts_length_min_s, screens.acts_length_max_s)
        rules = replace(rules, qa=with_runtime_band(rules.qa, *band))
    result = release_episode(
        ReleaseInputs(
            root,
            book,
            spec,
            rules,
            settings.chapters,
            load_upload_settings(root / "config" / "upload.toml"),
            _art(root, book, settings, False).art,
            datetime.date.today().isoformat(),
            args.review_anyway,
            load_themed_case(root, book, spec, settings),
            settings.pov_cold_open,
            load_audio_settings(root / "config" / "audio.toml").voice.engine,
        )
    )
    for check in result.checks:
        print(f"{check.status:4} {check.name}: {check.detail}")
    if not result.passed:
        print(f"FAIL: fix the lines above. The report is {result.folder / 'qa-report.md'}")
        if args.review_anyway and (result.folder / "review").is_dir():
            print(f"the review folder {result.folder / 'review'} is marked NOT READY")
        return 1
    print(f"wrote {result.folder}")
    print(f"give the folder {result.folder / 'review'} to a reviewer. It has no video")
    return 0


def _write_story_review(root: Path, book: Book, spec: CaseEpisodeSpec, subfolder: str) -> None:
    """The owner reads this file next to the script before approving a retelling (ADR 0014)."""
    mystery, puzzles = find_mystery(book, spec.mystery)
    folder = root / "output" / book.slug / spec.episode_id / subfolder
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "story-review.md"
    path.write_text(review_text(spec, mystery, puzzles), encoding="utf-8")
    print(f"wrote {path}")


def _write_fair_play(
    root: Path,
    book: Book,
    spec: CaseEpisodeSpec,
    plan: EpisodePlan,
    subfolder: str,
    draft: bool,
) -> None:
    """Written before the render: a case that the viewer cannot solve is not filmed (ADR 0021)."""
    mystery, puzzles = find_mystery(book, spec.mystery)
    rounds = round_list(plan)
    rules = load_release_settings(root / "config" / "release.toml").qa
    checks = fair_play_checks(mystery, rounds, rules)
    folder = root / "output" / book.slug / spec.episode_id / subfolder
    folder.mkdir(parents=True, exist_ok=True)
    sentences = [puzzle.case.clue for puzzle in puzzles]
    scene = cold_open_scene(plan)
    cold_lines = fair_play_lines(scene[1], sentences) if scene else []
    path = folder / "fair-play.md"
    path.write_text(
        fair_play_text(mystery, sentences, rounds, checks, cold_lines), encoding="utf-8"
    )
    print(f"wrote {path}")
    if scene and spec.pov_cold_open is not None:
        case = case_folder(root, load_theme_config(root), book, spec.mystery)
        if case is not None:  # a cold open needs a themed case, so this folder exists
            notes = case / "cold-open-notes.md"  # the factory owns the name cold-open.md
            notes.write_text(
                cold_open_text(
                    scene[1],
                    scene[0],
                    spec.pov_cold_open,
                    load_video_settings(root / "config" / "video.toml").pov_cold_open,
                ),
                encoding="utf-8",
            )
            print(f"wrote {notes}")
    failed = [check for check in checks if check.status == FAIL]
    for check in failed:
        print(f"warning: {check.name}: {check.detail}", file=sys.stderr)
    if failed and not draft:
        raise PlanError("fix the fair-play checks above before the final render")


def _moment_stage(root: Path, spec: CaseEpisodeSpec, placeholders: bool) -> MomentStage | None:
    """None for a spec with no moments, so such a render keeps its clip cache keys."""
    if not spec.moments:
        return None
    return MomentStage(
        project_root(root),
        load_moment_rules(root / "config" / "moments.toml"),
        load_art_approvals(root / "config" / "art-approvals.toml"),
        placeholders,
    )


def _art(root: Path, book: Book, settings: VideoSettings, off: bool) -> ArtBuild:
    """Clear and rasterise the book's art. `--no-art` and a config switch both turn it off."""
    if off:
        return ArtBuild(None, ())
    rasteriser = PyMuPdfRasteriser(root / "cache" / "raster")
    approvals = load_art_approvals(root / "config" / "art-approvals.toml")
    # The pack's asset paths are relative to the repository root, and the files are read in place.
    build = build_art(book, project_root(root), settings, rasteriser, approvals)
    for note in build.notes:
        print(f"warning: {note}", file=sys.stderr)
    return build


def _print_art_report(build: ArtBuild) -> None:
    files = build.art.files() if build.art else ()
    print(f"art files used: {len(files)}")
    for name in files:
        print(f"  {name}")
    if files:
        print(
            "note: the art is AI-generated and flat. YouTube's AI-use disclosure may not apply "
            "to non-realistic content. You decide at upload."
        )


def _check_segments(
    plan: EpisodePlan,
    badge: str,
    settings: VideoSettings,
    theme: ThemeSkin,
    root: Path,
    art: ArtSet | None = None,
    look: CaseLook | None = None,
    pov_still: Path | None = None,
    moments: MomentStage | None = None,
) -> None:
    """Build each composer once, so a missing font or long text fails before any worker starts."""
    fonts = FontRegistry(fonts_dir(root))
    if any(
        uses_hyperframes(segment, look is not None) and segment.kind != "pov_cold_open"
        for segment in plan.segments
    ):
        HyperFramesRunner(
            root / settings.character.hyperframes_home, settings.character.hyperframes_workers
        ).check()
    if any(
        segment.kind == "pov_cold_open"
        and segment.pov_cold_open is not None
        and segment.pov_cold_open.mode != "flash"
        for segment in plan.segments
    ):
        HyperFramesRunner(
            root / settings.pov_cold_open.hyperframes_home,
            settings.pov_cold_open.hyperframes_workers,
        ).check()
    for segment in plan.segments:
        if segment.kind != "character_scene" and segment.start_frame == 0:
            frame_source(
                segment,
                badge,
                settings,
                theme,
                fonts,
                art,
                look,
                pov_still=pov_still,
                moments=moments,
            )


def _print_warnings(warnings: Sequence[str]) -> None:
    for warning in (*warnings, STALENESS_NOTICE):
        print(f"warning: {warning}", file=sys.stderr)


def load_imported_book(root: Path, slug: str, grid_sizes: frozenset[int]) -> Book:
    if not is_valid_slug(slug):
        raise PackError("book", f"invalid slug {slug!r}")
    folder = root / "input" / "books" / slug
    cases = folder / CASE_FOLDER
    packs = read_pack_files(cases if cases.is_dir() else folder / PACK_FILE_NAME)
    return parse_book_files(decode_packs(packs), video_grid_sizes=grid_sizes)


def _safe(layout: Layout | ScreenLayout, settings: VideoSettings):
    problems = safe_zone_violations(layout.boxes(), settings)
    if problems:
        raise ConfigError("layout breaks the safe zone: " + "; ".join(problems))
    return layout


def _case_plan(args: argparse.Namespace, book: Book, solve_s: float | None = None) -> CaseRoundPlan:
    timings = _case_profile(args.root)[0]
    return plan_case_round(book, args.puzzle, args.grid_id, timings, solve_s=solve_s)


def _still(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    settings = load_video_settings(root / "config" / "video.toml")
    theme = load_theme(root / "config" / "themes" / f"{args.theme}.toml")
    book = load_imported_book(root, args.book, grid_sizes)
    art = _art(root, book, settings, args.no_art).art
    if args.screen:
        return _still_screen(args, book, settings, theme, art)
    if args.puzzle is None:
        raise PlanError("a still of a round needs --puzzle")
    painter = ArtPainter(art, settings, _scene_of(book, args.puzzle)) if art else None
    quiz_asked = args.level is not None or args.targets is not None
    if quiz_asked or find_puzzle(book, args.puzzle).case is None:
        level = args.level or "normal"
        targets = 5 if args.targets is None else args.targets
        plan = plan_still_round(book, args.puzzle, args.grid_id, level, targets, settings)
        composer_kind = RoundComposer
    else:
        plan = _case_plan(args, book)
        composer_kind = CaseRoundComposer
    composer = composer_kind(
        plan,
        attribution_badge(book),
        settings,
        theme,
        FontRegistry(fonts_dir(root)),
        _safe(build_layout(settings, bool(art and art.scenes)), settings),
        painter,
    )
    frame = composer.frame(args.at)
    out = (
        root
        / "output"
        / book.slug
        / "still"
        / f"puzzle{args.puzzle}_{plan.grid.grid_id}_{args.at:g}s.png"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.save(out)
    print(
        f"wrote {out} ({plan.grid.grid_id}, {len(plan.targets)} targets, "
        f"round {plan.duration_s:.1f} s)"
    )
    return 0


def _scene_of(book: Book, puzzle: int) -> int:
    """The scene of a puzzle's mystery. A quiz puzzle has none, so it draws the first."""
    case = next((item.case for item in book.puzzles if item.position == puzzle), None)
    return case.mystery - 1 if case else 0


def _still_screen(
    args: argparse.Namespace, book: Book, settings: VideoSettings, theme: ThemeSkin, art
) -> int:
    """One frame of a case file screen, for checking the opening, the book mention or the end."""
    root: Path = args.root
    plan, look, theme, spec, facts = _screen_plan(args, book, settings, theme, art)
    fps = settings.stage.fps
    frame_number = round(args.at * fps)
    parts = _screen_parts(plan, args.screen, args.nth)
    part = next(
        (
            item
            for item in parts
            if item.start_frame <= frame_number < item.start_frame + item.frames
        ),
        parts[-1],
    )
    if part.kind == "character_scene":
        return _still_scene(args, book, settings, theme, art, part, frame_number, look)
    if is_clue_segment(part) and look is not None:
        return _still_clue(args, book, settings, theme, art, part, frame_number, look)
    needs_still = facts is not None and (
        part.kind == "pov_cold_open"
        or (
            part.round_plan is not None
            and part.round_plan.pov_cold_open is not None
            and part.round_plan.kind in ("board", "pov_caption")
        )
    )
    make_frame = frame_source(
        part,
        attribution_badge(book),
        settings,
        theme,
        FontRegistry(fonts_dir(root)),
        art,
        look,
        pov_still=_pov_still_for(args, book, spec, facts, settings, art) if needs_still else None,
    )
    index = min(max(0, frame_number - part.start_frame), part.frames - 1)
    which = f"_{args.nth}" if args.nth > 1 else ""
    out = root / "output" / book.slug / "still" / f"{args.screen}{which}_{args.at:g}s.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame = make_frame(index)
    frame.save(out)
    print(f"wrote {out} ({args.screen} screen)")
    if args.screen in ("round", "coordinate"):
        _phone_check(args, book, settings, theme, art, part, frame, out)
    return 0


def _phone_check(args, book: Book, settings, theme, art, part, frame, out: Path) -> None:
    """Save the still scaled to a phone, and say how tall a grid letter is there. The owner sets
    the minimum in config after looking at the scaled still."""
    root: Path = args.root
    kind = CoordinateRoundComposer if part.kind == "coordinate_round" else CaseRoundComposer
    composer = kind(
        part.round_plan,
        attribution_badge(book),
        settings,
        theme,
        FontRegistry(fonts_dir(root)),
        build_layout(settings, bool(art and art.scenes)),
        ArtPainter(art, settings, part.art_index) if art else None,
    )
    width = settings.phone.width_px
    height = round(frame.height * width / frame.width)
    phone_out = out.with_name(f"{out.stem}_phone.png")
    frame.resize((width, height), Image.Resampling.LANCZOS).save(phone_out)
    letter = composer.phone_letter_px()
    verdict = "ok" if letter >= settings.phone.min_letter_px else "TOO SMALL"
    print(
        f"wrote {phone_out}. A grid letter is {letter:.1f} px tall on a {width} px wide phone, "
        f"the minimum is {settings.phone.min_letter_px:g} px: {verdict}"
    )


def _still_scene(
    args: argparse.Namespace,
    book: Book,
    settings: VideoSettings,
    theme: ThemeSkin,
    art,
    part,
    frame_number: int,
    look: CaseLook | None = None,
) -> int:
    """One frame of a character scene. HyperFrames draws one page frame, not the 8 s clip."""
    root: Path = args.root
    index = min(max(0, frame_number - part.start_frame), part.frames - 1)
    which = f"_{args.nth}" if args.nth > 1 else ""
    out = root / "output" / book.slug / "still" / f"scene{which}_{args.at:g}s.png"
    runner = HyperFramesRunner(
        root / settings.character.hyperframes_home, settings.character.hyperframes_workers
    )
    render_scene_still(
        part,
        index,
        art,
        settings,
        theme,
        runner,
        root / "work" / book.slug / "still_scene",
        out,
        look=scene_look(
            look,
            part.backdrop,
            part.scene.card,
            theme,
            FontRegistry(fonts_dir(root)),
            settings.case_look,
        ),
    )
    print(f"wrote {out} (scene screen)")
    return 0


def _still_clue(
    args: argparse.Namespace,
    book: Book,
    settings: VideoSettings,
    theme: ThemeSkin,
    art,
    part,
    frame_number: int,
    look: CaseLook | None = None,
) -> int:
    """One frame of a clue scene. HyperFrames draws a one-frame page, as for a character scene."""
    root: Path = args.root
    index = min(max(0, frame_number - part.start_frame), part.frames - 1)
    which = f"_{args.nth}" if args.nth > 1 else ""
    out = root / "output" / book.slug / "still" / f"clue{which}_{args.at:g}s.png"
    runner = HyperFramesRunner(
        root / settings.character.hyperframes_home, settings.character.hyperframes_workers
    )
    work = root / "work" / book.slug / "still_clue"
    work.mkdir(parents=True, exist_ok=True)
    project = work / "page"
    raw = work / "one_frame.mp4"
    write_clue_project(
        project,
        part.round_plan,
        frames=1,
        first_frame=part.start_frame + index,
        settings=settings,
        theme=theme,
        fonts=FontRegistry(fonts_dir(root)),
        scenery=CaseScenery(look, part.backdrop, settings.case_look),
        layout=build_screen_layout(settings, bool(art and art.cover)),
        badge_text=attribution_badge(book),
        gsap=runner.gsap,
        cover=Path(art.cover.source) if art and art.cover else None,
    )
    runner.render(project, raw)
    out.parent.mkdir(parents=True, exist_ok=True)
    run_tool(first_frame_png_args(raw, out))
    print(f"wrote {out} (clue screen)")
    return 0


def _screen_plan(
    args: argparse.Namespace, book: Book, settings: VideoSettings, theme: ThemeSkin, art
) -> tuple[EpisodePlan, CaseLook | None, ThemeSkin, CaseEpisodeSpec, ColdOpenFacts | None]:
    """The silent plan of a case file spec, with the screens that the art allows, and the case's
    look when it has one."""
    if args.spec is None:
        raise PlanError("--screen needs --spec, the episode spec to take the screen from")
    spec_text, mode, _slug = read_spec_header(read_spec(args.spec))
    if mode != CASE_MODE:
        raise PlanError("--screen works on a case file spec")
    spec = parse_case_spec(
        spec_text, book, moment_rules=load_moment_rules(args.root / "config" / "moments.toml")
    )
    dressing = _case_dressing(args.root, book, spec, settings, art)
    facts = _pov_facts(args.root, book, spec)
    plan = plan_case_episode(
        spec,
        book,
        *_case_profile(args.root),
        settings,
        None,
        promote=bool(art and art.cover),
        scenes=bool(art and art.rig),
        themed=dressing is not None,
        pov_facts=facts,
    )
    look, skin = dressing or (None, theme)
    return plan, look, skin, spec, facts


def _pov_still_for(
    args: argparse.Namespace,
    book: Book,
    spec: CaseEpisodeSpec,
    facts: ColdOpenFacts | None,
    settings: VideoSettings,
    art,
) -> Path | None:
    """The beat-7 still a still/clip command draws with, rendered on demand (ADR 0023)."""
    if facts is None:
        return None
    return _pov_still(args.root, book, spec, facts, settings, art)


def _screen_parts(plan: EpisodePlan, kind: str, nth: int) -> list:
    """The segments of the `nth` screen of a kind. A long screen is cut into several segments
    that share one plan object."""
    screens: list = []
    if kind in ("round", "coordinate"):
        segment_kind = "case_round" if kind == "round" else "coordinate_round"
        for segment in plan.segments:
            if segment.kind == segment_kind:
                if not screens or screens[-1][0] is not segment.round_plan:
                    screens.append((segment.round_plan, []))
                screens[-1][1].append(segment)
        if not 1 <= nth <= len(screens):
            raise PlanError(f"the video has {len(screens)} {kind} rounds, not {nth}")
        return screens[nth - 1][1]
    if kind == "scene":
        scenes = [segment for segment in plan.segments if segment.kind == "character_scene"]
        if not 1 <= nth <= len(scenes):
            raise PlanError(
                f"the video has {len(scenes)} character scenes, not {nth} "
                "(a scene needs a cleared character rig)"
            )
        return [scenes[nth - 1]]
    if kind == "pov_cold_open":
        # Each POV segment stands alone: 1 is the masked opening, the flash and the unmasked
        # replay follow in video order (ADR 0023).
        povs = [segment for segment in plan.segments if segment.kind == "pov_cold_open"]
        if not 1 <= nth <= len(povs):
            raise PlanError(
                f"the video has {len(povs)} pov_cold_open segments, not {nth} "
                "(a POV cold open needs a pov_cold_open block and its fact sheet)"
            )
        return [povs[nth - 1]]
    for segment in plan.segments:
        if segment.kind == "case_screen" and segment.round_plan.kind == kind:
            if not screens or screens[-1][0] is not segment.round_plan:
                screens.append((segment.round_plan, []))
            screens[-1][1].append(segment)
    if not 1 <= nth <= len(screens):
        raise PlanError(
            f"the video has {len(screens)} {kind} screens, not {nth} (a book mention needs a cover)"
        )
    return screens[nth - 1][1]


def _clip_screen(
    args: argparse.Namespace, book: Book, settings: VideoSettings, theme: ThemeSkin, art
) -> int:
    """The first seconds of one case file screen as an MP4, for checking its motion."""
    root: Path = args.root
    plan, look, theme, spec, facts = _screen_plan(args, book, settings, theme, art)
    first = _screen_parts(plan, args.screen, args.nth)[0]
    fps = settings.stage.fps
    own_frames = first.frames if first.kind in ("character_scene", "pov_cold_open") else None
    start = 0 if own_frames else round(args.at * fps)
    total = own_frames or round(first.round_plan.duration_s * fps)
    if not 0 <= start < total:
        raise PlanError(f"--at {args.at:g} is outside the {total / fps:.1f} s screen")
    frames = min(round(args.seconds * fps), total - start)
    # One segment: a plan is a pure function of time, so the clip is what the video shows there.
    segment = replace(first, index=0, frames=frames, start_frame=start)
    video = root / "output" / book.slug / "clip" / f"{args.screen}.mp4"
    pov_art = pov_still = None
    if facts is not None:
        mystery_for_clip, _puzzles = find_mystery(book, spec.mystery)
        pov_art = _cold_open_art(root, book, mystery_for_clip, facts, settings, art)
        pov_still = _pov_still_for(args, book, spec, facts, settings, art)
    if segment.kind != "character_scene":
        frame_source(
            segment,
            attribution_badge(book),
            settings,
            theme,
            FontRegistry(fonts_dir(root)),
            art,
            look,
            pov_still=pov_still,
        )
    stats = render_video(
        [segment],
        video,
        settings=settings,
        theme=theme,
        root=root,
        work=root / "work" / book.slug / "clip" / args.screen,
        badge_text=attribution_badge(book),
        slots=1,
        art=art,
        look=look,
        pov_art=pov_art,
        pov_still=pov_still,
    )
    print(f"wrote {video} ({frames} frames, {stats.seconds:.1f} s of render)")
    return 0


def _clip(args: argparse.Namespace, grid_sizes: frozenset[int]) -> int:
    root: Path = args.root
    settings = load_video_settings(root / "config" / "video.toml")
    theme = load_theme(root / "config" / "themes" / f"{args.theme}.toml")
    book = load_imported_book(root, args.book, grid_sizes)
    if args.screen:
        art = _art(root, book, settings, args.no_art).art
        return _clip_screen(args, book, settings, theme, art)
    if args.puzzle is None:
        raise PlanError("a clip of a round needs --puzzle")
    plan = _case_plan(args, book, args.solve_s)
    badge = attribution_badge(book)
    art = _art(root, book, settings, args.no_art).art
    # Built once here so that a missing font or text that cannot fit fails before any worker.
    CaseRoundComposer(
        plan,
        badge,
        settings,
        theme,
        FontRegistry(fonts_dir(root)),
        _safe(build_layout(settings, bool(art and art.scenes)), settings),
        ArtPainter(art, settings, _scene_of(book, args.puzzle)) if art else None,
    )
    fps = settings.stage.fps
    segments = round_parts(0, "case_round", plan.title, plan, fps, settings.render.max_segment_s)
    segments = [replace(part, art_index=_scene_of(book, args.puzzle)) for part in segments]
    frames = sum(segment.frames for segment in segments)
    slots = args.workers or settings.render.max_slots
    name = f"puzzle{args.puzzle}_{plan.grid.grid_id}"
    video = root / "output" / book.slug / "clip" / f"{name}.mp4"
    print(f"{len(segments)} segments, {frames} frames, {frames / fps:.1f} s, {slots} slot(s)")
    stats = render_video(
        segments,
        video,
        settings=settings,
        theme=theme,
        root=root,
        work=root / "work" / book.slug / "clip" / name,
        badge_text=badge,
        slots=slots,
        art=art,
    )
    print(f"wrote {video} ({stats.seconds:.1f} s of parallel render)")
    return 0
