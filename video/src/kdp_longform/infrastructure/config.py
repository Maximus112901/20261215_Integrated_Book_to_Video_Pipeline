"""Read tunable values from `config/video.toml`."""

import dataclasses
import math
import os
import re
import tomllib
from pathlib import Path

from pack_contract.pack_parser import SHA256_PATTERN

from kdp_longform.domain.cold_open_timeline import SOUNDS as COLD_OPEN_SOUNDS
from kdp_longform.domain.connector import Connector
from kdp_longform.domain.layout import BADGE_BOX_HEIGHT
from kdp_longform.domain.narration import FOLEY_SOUNDS
from kdp_longform.domain.round_plan import LEVELS
from kdp_longform.domain.settings import (
    ArtSettings,
    AudioOutputSettings,
    AudioSettings,
    CameraSettings,
    CaseEpisodeSettings,
    CaseLookSettings,
    CaseRoundSettings,
    ChapterSettings,
    CharacterSettings,
    ColdOpenMixSettings,
    CustomVoiceSettings,
    DeliverySettings,
    ImportSettings,
    LayoutSettings,
    LoudnessSettings,
    MixSettings,
    NarrationSettings,
    PacingSettings,
    PhoneSettings,
    PovColdOpenSettings,
    ProfileSettings,
    QwenDesignSettings,
    QwenVoiceSettings,
    RenderSettings,
    SafeZone,
    ScoreSettings,
    StageSettings,
    StemSettings,
    ThemeSkin,
    TimerSettings,
    VideoSettings,
    VoiceSettings,
)


class ConfigError(ValueError):
    pass


# The names the drawing code asks a theme for.
THEME_COLORS = frozenset(
    {
        "background_top",
        "background_bottom",
        "board_paper",
        "grid_line",
        "letter",
        "panel",
        "text",
        "text_dim",
        "accent",
        "highlight",
        "clue_highlight",
        "bar_back",
        "bar_fill",
        "bar_low",
    }
)
THEME_ALPHAS = frozenset({"highlight_alpha", "clue_highlight_alpha"})
THEME_FONTS = frozenset({"letter", "body", "heading"})


def load_video_grid_sizes(path: Path) -> frozenset[int]:
    try:
        with path.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error
    sizes = data.get("grids", {}).get("video_sizes")
    valid = isinstance(sizes, list) and sizes
    if not valid or not all(isinstance(item, int) and item > 0 for item in sizes):
        raise ConfigError(f"{path}: [grids] video_sizes must be a list of positive integers")
    return frozenset(sizes)


def load_max_printed_grids(path: Path) -> int:
    value = _read_toml(path).get("grids", {}).get("max_printed_per_book")
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ConfigError(f"{path}: [grids] max_printed_per_book must be a whole number, 0 or more")
    return value


def _read_toml(path: Path) -> dict:
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error


def _section(data: dict, name: str, cls: type, path: Path):
    """Build a settings dataclass from one TOML table. Missing or extra keys are errors."""
    table = data.get(name)
    if not isinstance(table, dict):
        raise ConfigError(f"{path}: table [{name}] is missing")
    wanted = {field.name for field in dataclasses.fields(cls)}
    if set(table) != wanted:
        missing = sorted(wanted - set(table))
        extra = sorted(set(table) - wanted)
        raise ConfigError(f"{path}: [{name}] missing {missing}, unknown {extra}")
    return cls(
        **{
            key: (tuple(value) if isinstance(value, list) else value)
            for key, value in table.items()
        }
    )


def _check_delivery(delivery: DeliverySettings, path: Path) -> None:
    if not isinstance(delivery.variation, bool):
        raise ConfigError(f"{path}: [delivery] variation must be true or false")
    bounds = {
        "pace": (0.8, 1.3),
        "exclaim_tempo": (0.8, 1.2),
        "ellipsis_tempo": (0.8, 1.2),
        "speed_jitter": (0.0, 0.2),
        "pitch_jitter_semitones": (0.0, 2.0),
        "pause_jitter": (0.0, 0.5),
        "slow_rate": (0.5, 1.0),
        "fast_rate": (1.0, 1.5),
        "trim_silence_db": (-90.0, -20.0),
        "min_silence_ms": (20, 500),
        "search_share": (0.05, 0.5),
    }
    for name, (low, high) in bounds.items():
        value = getattr(delivery, name)
        if not isinstance(value, int | float) or not low <= value <= high:
            raise ConfigError(f"{path}: [delivery] {name} must be from {low} to {high}")


def _check_case_look(look: CaseLookSettings, path: Path) -> None:
    for name in ("round_dim", "screen_dim", "story_dim"):
        if not 0 < getattr(look, name) <= 1:
            raise ConfigError(f"{path}: [case_look] {name} must be above 0 and at most 1")
    if not 0 <= look.panel_alpha <= 255:
        raise ConfigError(f"{path}: [case_look] panel_alpha is out of range")
    for height, top in (("figure_height", "figure_top"), ("close_height", "close_top")):
        # The figure has to reach the bottom edge, or the cut would show.
        if not (0 <= getattr(look, top) < 1 <= getattr(look, top) + getattr(look, height)):
            raise ConfigError(f"{path}: [case_look] {height} must reach the bottom from {top}")
    if not (_positive(look.gesture_s) and _positive(look.wag_period_s)):
        raise ConfigError(f"{path}: [case_look] gesture_s and wag_period_s must be above 0")
    if not 1 <= look.motion_steps <= 12 or look.card_stagger_s < 0:
        raise ConfigError(f"{path}: [case_look] motion_steps or card_stagger_s is out of range")
    if not (0 <= look.portrait_top < 1 and 0 < look.portrait_height <= 1 - look.portrait_top):
        raise ConfigError(f"{path}: [case_look] portrait_top or portrait_height is out of range")


def _neck_connectors(data: dict, path: Path) -> dict[str, Connector]:
    """One optional table per character id: `[neck_connectors.<id>]`."""
    tables = data.get("neck_connectors", {})
    if not isinstance(tables, dict):
        raise ConfigError(f"{path}: [neck_connectors] must hold one table per character id")
    found = {}
    for character_id, table in tables.items():
        where = f"{path}: [neck_connectors.{character_id}]"
        if not isinstance(table, dict) or set(table) != {"under", "box", "radius", "fill"}:
            raise ConfigError(f"{where} needs exactly under, box, radius and fill")
        under, box, radius, fill = (table[key] for key in ("under", "box", "radius", "fill"))
        if not isinstance(under, str) or not under:
            raise ConfigError(f"{where} under must name a part")
        numbers = isinstance(box, list) and len(box) == 4
        if not numbers or not all(type(n) in (int, float) and math.isfinite(n) for n in box):
            raise ConfigError(f"{where} box must be x, y, width and height")
        if not (_positive(radius) and 2 * radius <= min(box[2], box[3])):
            raise ConfigError(f"{where} radius must be above 0 and at most half the shorter side")
        if not (isinstance(fill, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", fill)):
            raise ConfigError(f"{where} fill must look like #rrggbb")
        found[character_id] = Connector(under, tuple(box), radius, fill.upper())
    return found


def _check_score(score: ScoreSettings, path: Path) -> None:
    shares = score.from_shares
    ordered = list(shares) == sorted(set(shares))
    if not shares or len(shares) != len(score.ranks) or shares[0] != 0 or not ordered:
        raise ConfigError(f"{path}: [score] from_shares must rise from 0, one for each rank")
    if shares[-1] > 1 or not _positive(score.card_s):
        raise ConfigError(f"{path}: [score] a share is above 1, or card_s is not above 0")


def _check_pov_cold_open(pov: PovColdOpenSettings, path: Path) -> None:
    if len(pov.beat_s) != 8 or len(pov.heartbeat_bpm) != 8:
        raise ConfigError(f"{path}: [pov_cold_open] beat_s and heartbeat_bpm need 8 values")
    if min(pov.beat_s) <= 0 or min(pov.heartbeat_bpm) < 0:
        raise ConfigError(f"{path}: [pov_cold_open] beat lengths above 0, heartbeats 0 or more")
    total = sum(pov.beat_s) + pov.silence_s + pov.sting_s
    if not pov.min_s <= total <= pov.max_s:
        raise ConfigError(
            f"{path}: [pov_cold_open] the beats add up to {total:g} s, not {pov.min_s:g} to "
            f"{pov.max_s:g} s"
        )
    if not 0 < pov.stillness_s < pov.beat_s[7] or not 0 < pov.fist_at < 1:
        raise ConfigError(f"{path}: [pov_cold_open] stillness_s or fist_at is out of range")
    if not 0 <= pov.motion_level <= 255 or not 0 < pov.motion_min_share < 1:
        raise ConfigError(
            f"{path}: [pov_cold_open] motion_level or motion_min_share is out of range"
        )
    if not _positive(pov.flash_s) or not _positive(pov.caption_s):
        raise ConfigError(f"{path}: [pov_cold_open] flash_s and caption_s must be above 0")
    if not _positive(pov.head_width_frac) or pov.head_width_frac > 1:
        raise ConfigError(f"{path}: [pov_cold_open] head_width_frac must be above 0 and at most 1")
    if not _positive(pov.head_aspect):
        raise ConfigError(f"{path}: [pov_cold_open] head_aspect must be above 0")
    if not _positive(pov.head_overlap_frac) or pov.head_overlap_frac >= 1:
        raise ConfigError(
            f"{path}: [pov_cold_open] head_overlap_frac must be above 0 and less than 1"
        )


def load_video_settings(path: Path) -> VideoSettings:
    data = _read_toml(path)
    settings = VideoSettings(
        stage=_section(data, "stage", StageSettings, path),
        safe_zone=_section(data, "safe_zone", SafeZone, path),
        layout=_section(data, "layout", LayoutSettings, path),
        camera=_section(data, "camera", CameraSettings, path),
        pacing=_section(data, "pacing", PacingSettings, path),
        timer=_section(data, "timer", TimerSettings, path),
        render=_section(data, "render", RenderSettings, path),
        chapters=_section(data, "chapters", ChapterSettings, path),
        art=_section(data, "art", ArtSettings, path),
        character=_section(data, "character", CharacterSettings, path),
        phone=_section(data, "phone", PhoneSettings, path),
        score=_section(data, "score", ScoreSettings, path),
        case_look=_section(data, "case_look", CaseLookSettings, path),
        pov_cold_open=_section(data, "pov_cold_open", PovColdOpenSettings, path),
        neck_connectors=_neck_connectors(data, path),
    )
    if not _positive(settings.phone.width_px) or not _positive(settings.phone.min_letter_px):
        raise ConfigError(f"{path}: [phone] width_px and min_letter_px must be above 0")
    _check_case_look(settings.case_look, path)
    _check_score(settings.score, path)
    _check_pov_cold_open(settings.pov_cold_open, path)
    _check_art(settings.art, path)
    _check_character(settings.character, path)
    if settings.camera.resample not in ("bicubic", "lanczos"):
        raise ConfigError(f"{path}: [camera] resample must be bicubic or lanczos")
    if settings.pacing.sweep_s + settings.camera.move_s > settings.pacing.reveal_per_word_s:
        raise ConfigError(f"{path}: camera.move_s + pacing.sweep_s must fit in reveal_per_word_s")
    if not 0.5 < settings.layout.grid_fill * settings.camera.establish_zoom_end <= 1.0:
        raise ConfigError(
            f"{path}: layout.grid_fill x camera.establish_zoom_end must be in (0.5, 1]"
        )
    if settings.render.max_slots < 1 or settings.stage.fps < 1:
        raise ConfigError(f"{path}: render.max_slots and stage.fps must be at least 1")
    return settings


def _check_character(character: CharacterSettings, path: Path) -> None:
    for name, value in vars(character).items():
        if name == "hyperframes_home":
            if not isinstance(value, str) or not value:
                raise ConfigError(f"{path}: [character] {name} must be a folder name")
        elif isinstance(value, bool) or not isinstance(value, int | float):
            raise ConfigError(f"{path}: [character] {name} must be a number")
        elif value <= 0:
            raise ConfigError(f"{path}: [character] {name} must be above 0")
    if character.safe_area_share > 1:
        raise ConfigError(f"{path}: [character] safe_area_share must be 1 or less")
    if not isinstance(character.hyperframes_workers, int):
        raise ConfigError(f"{path}: [character] hyperframes_workers must be a whole number")


def _check_art(art: ArtSettings, path: Path) -> None:
    """Art values come from a file the owner edits, so each is checked before a render."""
    if not isinstance(art.enabled, bool):
        raise ConfigError(f"{path}: [art] enabled must be true or false")
    for name, value in vars(art).items():
        if name == "enabled":
            continue
        pair = value if isinstance(value, tuple) else (value,)
        numbers = all(isinstance(item, int | float) and not isinstance(item, bool) for item in pair)
        if not numbers or not all(math.isfinite(item) for item in pair):
            raise ConfigError(f"{path}: [art] {name} must be a number")
    # A zero is a real choice for these: no scrim, no bob, no drift, no tilt.
    may_be_zero = ("hook_scrim", "badge_bob_px", "strip_drift_px", "cover_tilt_deg")
    for name, value in vars(art).items():
        if name == "enabled" or name in may_be_zero or isinstance(value, tuple):
            continue
        if value <= 0:
            raise ConfigError(f"{path}: [art] {name} must be above 0")
    for name in may_be_zero:
        if getattr(art, name) < 0:
            raise ConfigError(f"{path}: [art] {name} must be 0 or above")
    for name in ("hook_scrim", "badge_opacity", "card_locked_dim"):
        if not 0 <= getattr(art, name) <= 1:
            raise ConfigError(f"{path}: [art] {name} must be from 0 to 1")
    for name in ("hook_focus", "vignette_focus"):
        focus = getattr(art, name)
        if len(focus) != 2 or not all(0 <= item <= 1 for item in focus):
            raise ConfigError(f"{path}: [art] {name} must be two shares from 0 to 1")
    zooms = (
        art.hook_zoom_end,
        art.vignette_zoom_end + art.pulse_zoom,
        art.strip_zoom,
        art.outro_zoom_start,
    )
    if min(zooms) < 1 or art.raster_scale < max(zooms):
        raise ConfigError(
            f"{path}: [art] zoom values must be 1 or more, and raster_scale at least as large "
            "as the largest zoom"
        )
    if art.badge_height + 2 * art.badge_bob_px > BADGE_BOX_HEIGHT:
        raise ConfigError(f"{path}: [art] badge_height + 2 x badge_bob_px must fit in the badge")


def load_theme(path: Path) -> ThemeSkin:
    data = _read_toml(path)
    colors, fonts = data.get("colors"), data.get("fonts")
    if not isinstance(colors, dict) or not isinstance(fonts, dict):
        raise ConfigError(f"{path}: tables [colors] and [fonts] are required")
    alphas = {key: value for key, value in colors.items() if key.endswith("_alpha")}
    plain = {key: value for key, value in colors.items() if key not in alphas}
    # A new theme that lacks a name would otherwise fail in the middle of a render.
    missing = sorted((THEME_COLORS - set(plain)) | (THEME_ALPHAS - set(alphas)))
    missing += sorted(THEME_FONTS - set(fonts))
    if missing:
        raise ConfigError(f"{path}: the theme lacks {', '.join(missing)}")
    for key, value in alphas.items():
        if type(value) is not int or not 0 <= value <= 255:
            raise ConfigError(f"{path}: {key} must be a whole number from 0 to 255")
    for key, value in plain.items():
        if not (isinstance(value, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", value)):
            raise ConfigError(f"{path}: colour {key} must look like #rrggbb")
    return ThemeSkin(path.stem, plain, alphas, dict(fonts))


def _positive(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and 0 < value < math.inf


def load_case_profile(path: Path) -> CaseRoundSettings:
    settings = _section(_read_toml(path), "round", CaseRoundSettings, path)
    for name, value in vars(settings).items():
        if name not in ("solve_s", "note_extra_s") and not _positive(value):
            raise ConfigError(f"{path}: [round] {name} must be a number above 0")
    extra = settings.note_extra_s
    if not (_positive(extra) or (type(extra) in (int, float) and extra == 0)):
        raise ConfigError(f"{path}: [round] note_extra_s must be a number, 0 or above")
    table = settings.solve_s
    if not isinstance(table, dict) or not table:
        raise ConfigError(f"{path}: [round] solve_s must be a table of cells per side")
    if not all(re.fullmatch(r"[1-9]\d*", key) and _positive(item) for key, item in table.items()):
        raise ConfigError(f"{path}: [round] solve_s needs entries such as 12 = 60.0")
    if settings.sweep_s > settings.reveal_per_word_s:
        raise ConfigError(f"{path}: [round] sweep_s must fit in reveal_per_word_s")
    if settings.clue_build_s > settings.clue_s:
        raise ConfigError(f"{path}: [round] clue_build_s must fit in clue_s")
    if settings.spotlight_tick_s > settings.spotlight_countdown_s:
        raise ConfigError(f"{path}: [round] spotlight_tick_s must fit in spotlight_countdown_s")
    return dataclasses.replace(settings, solve_s={int(key): float(table[key]) for key in table})


PUZZLE_LISTS = (
    "odd_one_out_after_puzzles",
    "leftover_guess_puzzles",
    "coordinate_after_puzzles",
    "game_after_puzzles",
    "acts_full_sweep_puzzles",
)
LIST_KEYS = ("grid_by_puzzle", *PUZZLE_LISTS)
ZERO_OK = ("spotlights_per_puzzle", "who_did_it_s")  # 0 turns the part off


def load_case_episode(path: Path) -> CaseEpisodeSettings:
    settings = _section(_read_toml(path), "episode", CaseEpisodeSettings, path)
    sizes = settings.grid_by_puzzle
    whole = isinstance(sizes, tuple) and sizes and all(type(n) is int and n > 0 for n in sizes)
    # The list may rise and fall: a chapter mixes easy and hard grids instead of ramping up.
    if not whole:
        raise ConfigError(f"{path}: [episode] grid_by_puzzle must be a list of whole sizes above 0")
    for name, value in vars(settings).items():
        if name not in LIST_KEYS and name not in ZERO_OK and not _positive(value):
            raise ConfigError(f"{path}: [episode] {name} must be a number above 0")
    for name in PUZZLE_LISTS:
        listed = getattr(settings, name)
        if not (isinstance(listed, tuple) and all(type(n) is int and n > 0 for n in listed)):
            raise ConfigError(f"{path}: [episode] {name} must be a list of puzzle numbers above 0")
    countdown = settings.who_did_it_s
    if not (_positive(countdown) or (type(countdown) in (int, float) and countdown == 0)):
        raise ConfigError(f"{path}: [episode] who_did_it_s must be a number, 0 or above")
    if type(settings.spotlights_per_puzzle) is not int or settings.spotlights_per_puzzle < 0:
        raise ConfigError(
            f"{path}: [episode] spotlights_per_puzzle must be a whole number, 0 or above"
        )
    for build, total in (
        ("board_build_s", "board_s"),
        ("update_build_s", "update_s"),
        ("case_board_build_s", "case_board_s"),
        ("solution_build_s", "solution_min_s"),
        ("acts_clue_build_s", "acts_clue_s"),
        ("update_build_s", "acts_update_s"),
        ("solution_build_s", "acts_solution_min_s"),
    ):
        if getattr(settings, build) > getattr(settings, total):
            raise ConfigError(f"{path}: [episode] {build} must fit in {total}")
    if settings.length_min_s >= settings.length_max_s:
        raise ConfigError(f"{path}: [episode] length_min_s must be below length_max_s")
    return settings


def load_profile(path: Path) -> ProfileSettings:
    data = _read_toml(path)
    length, acts = data.get("length"), data.get("acts")
    if not isinstance(length, dict) or not isinstance(acts, dict):
        raise ConfigError(f"{path}: tables [length] and [acts] are required")
    min_s, max_s = length.get("min_s"), length.get("max_s")
    if not all(isinstance(item, int | float) for item in (min_s, max_s)) or not 0 < min_s < max_s:
        raise ConfigError(f"{path}: [length] needs numbers with 0 < min_s < max_s")
    for key in ("grid_size", "targets"):
        table = acts.get(key)
        valid = isinstance(table, dict) and set(table) == set(LEVELS)
        if not valid or not all(isinstance(item, int) and item > 0 for item in table.values()):
            raise ConfigError(f"{path}: [acts] {key} needs a positive integer for each of {LEVELS}")
    return ProfileSettings(
        path.stem, float(min_s), float(max_s), acts["grid_size"], acts["targets"]
    )


FILE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def load_custom_voice(path: Path) -> CustomVoiceSettings:
    data = _read_toml(path)
    voice = _section(data, "voice", CustomVoiceSettings, path)
    hashes = voice.model_sha256
    if not isinstance(hashes, dict) or not hashes:
        raise ConfigError(f"{path}: [voice] model_sha256 needs one hash per model file")
    for name, digest in hashes.items():
        if not FILE_NAME.fullmatch(name) or not SHA256_PATTERN.fullmatch(str(digest)):
            raise ConfigError(
                f"{path}: [voice] model_sha256 {name!r} needs a plain name and a hash"
            )
    if not 0 <= voice.friend_weight <= 1:
        raise ConfigError(f"{path}: [voice] friend_weight must be from 0 to 1")
    if not all(
        isinstance(weight, int | float) and 0 <= weight <= 1 for weight in voice.audition_weights
    ):
        raise ConfigError(f"{path}: [voice] audition_weights must be numbers from 0 to 1")
    if not (voice.exaggeration >= 0 and voice.cfg_weight >= 0 and voice.temperature > 0):
        raise ConfigError(
            f"{path}: [voice] exaggeration, cfg_weight and temperature are out of range"
        )
    if type(voice.seed) is not int:
        raise ConfigError(f"{path}: [voice] seed must be a whole number")
    for key in ("model_folder", "owner_reference", "friend_reference", "consent_file"):
        parts = Path(getattr(voice, key)).parts
        if ".." in parts or Path(getattr(voice, key)).is_absolute():
            raise ConfigError(f"{path}: [voice] {key} must stay inside its folder")
    return voice


def _inside(path: Path, section: str, key: str, value: str) -> None:
    parts = Path(value).parts
    if not value or ".." in parts or Path(value).is_absolute():
        raise ConfigError(f"{path}: [{section}] {key} must stay inside its folder")


def load_stem_settings(path: Path) -> StemSettings:
    stems = _section(_read_toml(path), "stems", StemSettings, path)
    _inside(path, "stems", "folder", stems.folder)
    if not stems.suffixes or not all(
        isinstance(item, str) and re.fullmatch(r"\.[a-z0-9]{2,5}", item) for item in stems.suffixes
    ):
        raise ConfigError(f'{path}: [stems] suffixes needs file types such as ".wav"')
    if type(stems.max_bytes) is not int or stems.max_bytes <= 0:
        raise ConfigError(f"{path}: [stems] max_bytes must be a positive whole number")
    if not isinstance(stems.max_seconds, int | float) or stems.max_seconds <= 0:
        raise ConfigError(f"{path}: [stems] max_seconds must be above 0")
    if type(stems.sample_rate) is not int or stems.sample_rate <= 0:
        raise ConfigError(f"{path}: [stems] sample_rate must be a positive whole number")
    return stems


def _model_hashes(path: Path, key: str, hashes: object) -> None:
    if not isinstance(hashes, dict) or not hashes:
        raise ConfigError(f"{path}: [voice] {key} needs one hash per model file")
    for name, digest in hashes.items():
        # A name may sit in a sub-folder, such as speech_tokenizer/model.safetensors.
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", name) or ".." in name.split("/"):
            raise ConfigError(f"{path}: [voice] {key} {name!r} needs a plain file name")
        if not SHA256_PATTERN.fullmatch(str(digest)):
            raise ConfigError(f"{path}: [voice] {key} {name!r} needs a SHA-256 hash")


def load_qwen_settings(path: Path) -> tuple[QwenVoiceSettings, QwenDesignSettings]:
    data = _read_toml(path)
    voice = _section(data, "voice", QwenVoiceSettings, path)
    design = _section(data, "design", QwenDesignSettings, path)
    check_qwen_voice(voice, path)
    if type(design.seed) is not int:
        raise ConfigError(f"{path}: seed must be a whole number")
    if not design.prompt.strip() or not design.sample_line.strip():
        raise ConfigError(f"{path}: [design] prompt and sample_line must not be empty")
    return voice, design


def check_qwen_voice(voice: QwenVoiceSettings, path: Path) -> None:
    """Also used for the variants of `scripts/voice_ab.py`, so a test run obeys the same limits."""
    for key in ("design_model_folder", "narrate_model_folder", "python", "worker"):
        _inside(path, "voice", key, getattr(voice, key))
    _model_hashes(path, "design_model_sha256", voice.design_model_sha256)
    _model_hashes(path, "narrate_model_sha256", voice.narrate_model_sha256)
    # The limits of ADR 0025 for the 6 GB GPU: no bfloat16 on Turing, and no flash-attn. The owner
    # approved float32 for narration only on 2026-12-16, after float16 gave NaN there.
    if voice.design_dtype != "float16" or voice.narrate_dtype not in ("float16", "float32"):
        raise ConfigError(
            f"{path}: [voice] design_dtype must be float16 and narrate_dtype float16 or float32"
        )
    if voice.attention not in ("sdpa", "eager"):
        raise ConfigError(f"{path}: [voice] attention must be sdpa or eager (ADR 0025)")
    if type(voice.seed) is not int:
        raise ConfigError(f"{path}: seed must be a whole number")
    if type(voice.max_new_tokens) is not int or not 0 < voice.max_new_tokens <= 8192:
        raise ConfigError(f"{path}: [voice] max_new_tokens must be from 1 to 8192")
    if voice.profile and not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", voice.profile):
        raise ConfigError(f"{path}: [voice] profile must be a profile id")
    if type(voice.x_vector_only) is not bool:
        raise ConfigError(f"{path}: [voice] x_vector_only must be true or false")
    bounds = {"temperature": (0.1, 1.5), "subtalker_temperature": (0.1, 1.5), "top_p": (0.1, 1.0)}
    for name, (low, high) in bounds.items():
        value = getattr(voice, name)
        if type(value) not in (int, float) or not low <= value <= high:
            raise ConfigError(f"{path}: [voice] {name} must be from {low} to {high}")
    if type(voice.top_k) is not int or not 1 <= voice.top_k <= 200:
        raise ConfigError(f"{path}: [voice] top_k must be a whole number from 1 to 200")


VOICE_ENGINE_ENV = "KDP_VOICE_ENGINE"


def load_audio_settings(path: Path) -> AudioSettings:
    data = _read_toml(path)
    # A cloud container has no GPU for the Qwen narrator. The variable swaps the engine without
    # editing the tracked config, and the same check below still rejects an unknown name.
    engine = os.environ.get(VOICE_ENGINE_ENV)
    if engine and isinstance(data.get("voice"), dict):
        data["voice"] = {**data["voice"], "engine": engine}
    settings = AudioSettings(
        voice=_section(data, "voice", VoiceSettings, path),
        narration=_section(data, "narration", NarrationSettings, path),
        mix=_section(data, "mix", MixSettings, path),
        audio_import=_section(data, "import", ImportSettings, path),
        loudness=_section(data, "loudness", LoudnessSettings, path),
        output=_section(data, "output", AudioOutputSettings, path),
        cold_open_mix=_section(data, "cold_open_mix", ColdOpenMixSettings, path),
        delivery=_section(data, "delivery", DeliverySettings, path),
    )
    _check_delivery(settings.delivery, path)
    gains = settings.cold_open_mix.gains_db
    if not isinstance(gains, dict) or set(gains) != set(COLD_OPEN_SOUNDS):
        raise ConfigError(
            f"{path}: [cold_open_mix] gains_db needs exactly {', '.join(COLD_OPEN_SOUNDS)}"
        )
    if not 0 < settings.cold_open_mix.peak <= 1:
        raise ConfigError(f"{path}: [cold_open_mix] peak must be above 0 and at most 1")
    voice, narration, mix = settings.voice, settings.narration, settings.mix
    loudness, output = settings.loudness, settings.output
    for key in ("foley_files", "foley_db", "foley_start_s", "foley_max_s"):
        table = getattr(mix, key)
        if not isinstance(table, dict) or set(table) != set(FOLEY_SOUNDS):
            raise ConfigError(f"{path}: [mix] {key} needs exactly {', '.join(FOLEY_SOUNDS)}")
    # File names become paths, so nothing may climb out of its folder.
    if not isinstance(mix.bed_files, tuple) or not mix.bed_files:
        raise ConfigError(f"{path}: [mix] bed_files needs a list of at least one file")
    if voice.engine not in ("kokoro", "custom", "qwen"):
        raise ConfigError(f"{path}: [voice] engine must be kokoro, custom or qwen")
    if not isinstance(mix.breath_files, tuple):
        raise ConfigError(f"{path}: [mix] breath_files must be a list")
    shaping = (mix.breath_pad_s, mix.breath_fade_s, mix.breath_lowpass_hz)
    if mix.breath_trim_db <= 0 or any(value < 0 for value in shaping):
        raise ConfigError(
            f"{path}: [mix] breath_trim_db must be above 0, other breath_* shaping 0 or above"
        )
    if mix.breath_source not in ("recorded", "voice"):
        raise ConfigError(f'{path}: [mix] breath_source must be "recorded" or "voice"')
    if mix.breath_source == "voice" and not (
        isinstance(mix.breath_texts, tuple)
        and mix.breath_texts
        and all(isinstance(text, str) and text.strip() for text in mix.breath_texts)
    ):
        raise ConfigError(f"{path}: [mix] breath_texts needs one or more texts for source voice")
    if mix.breath_gap_s < 0:
        raise ConfigError(f"{path}: [mix] breath_gap_s must be 0 or above")
    if not isinstance(mix.stinger_files, dict):
        raise ConfigError(f"{path}: [mix] stinger_files must be a table of chapter title = file")
    names = [
        voice.model_file,
        voice.voices_file,
        *mix.bed_files,
        *mix.foley_files.values(),
        *mix.stinger_files.values(),
        *mix.breath_files,
        *([mix.room_file] if mix.room_file else []),  # an empty room_file is off
    ]
    if not all(isinstance(name, str) and FILE_NAME.fullmatch(name) for name in names):
        raise ConfigError(f"{path}: file names must be plain names such as tick.wav")
    for key in ("model_sha256", "voices_sha256"):
        value = getattr(voice, key)
        if not isinstance(value, str) or not SHA256_PATTERN.fullmatch(value):
            raise ConfigError(f"{path}: [voice] {key} must be 64 lowercase hex digits")
    positive = [
        voice.speed,
        voice.speech_wpm,
        mix.attack_s,
        mix.release_s,
        mix.bed_crossfade_s,
        mix.foley_fade_s,
        mix.stinger_fade_s,
        mix.breath_min_line_s,
        *mix.foley_max_s.values(),
        loudness.tolerance_lu,
        loudness.voice_ratio,
        loudness.voice_attack_ms,
        loudness.voice_release_ms,
        loudness.limiter_margin_db,
        loudness.gain_step_lu,
    ]
    if not all(_positive(value) for value in positive):
        raise ConfigError(f"{path}: speeds, ramps, ratios and tolerances must be numbers above 0")
    gaps = (narration.lead_s, narration.gap_s, narration.tail_s)
    if not all(_positive(value) or value == 0 for value in gaps):
        raise ConfigError(f"{path}: [narration] lead_s, gap_s and tail_s must be 0 or above")
    pauses = (narration.pause_question_s, narration.pause_exclaim_s, narration.pause_ellipsis_s)
    if any(not isinstance(value, int | float) or value < 0 for value in pauses):
        raise ConfigError(f"{path}: [narration] pause_*_s must be 0 or above")
    if not 0 <= narration.gap_jitter < 1:
        raise ConfigError(f"{path}: [narration] gap_jitter must be from 0 up to 1")
    if not 0 < narration.nudge_at < 1:
        raise ConfigError(f"{path}: [narration] nudge_at must be between 0 and 1")
    levels = [
        mix.voice_db,
        mix.bed_db,
        mix.duck_db,
        mix.stinger_db,
        mix.breath_db,
        mix.room_db,
        *mix.foley_db.values(),
    ]
    if not all(isinstance(value, int | float) and value <= 0 for value in levels):
        raise ConfigError(f"{path}: [mix] levels are gains in dB, 0 or below")
    audio_import = settings.audio_import
    if not (0 < audio_import.bed_rms < 1 and 0 < audio_import.effect_peak <= 1):
        raise ConfigError(f"{path}: [import] bed_rms and effect_peak must be above 0 and under 1")
    if not -120 <= audio_import.silence_db < 0:
        raise ConfigError(f"{path}: [import] silence_db must be from -120 to 0")
    whole = (
        mix.sample_rate,
        output.sample_rate,
        output.channels,
        loudness.limiter_rate,
        loudness.gain_steps,
    )
    if not all(type(value) is int and value > 0 for value in whole):
        raise ConfigError(f"{path}: rates, channels and gain_steps must be whole numbers above 0")
    if not isinstance(loudness.voice_threshold_lu, int | float):
        raise ConfigError(f"{path}: [loudness] voice_threshold_lu must be a number")
    if not re.fullmatch(r"\d+k", str(output.bitrate)):
        raise ConfigError(f"{path}: [output] bitrate must look like 384k")
    if not -70 <= loudness.integrated_lufs <= -5:
        raise ConfigError(f"{path}: [loudness] integrated_lufs must be from -70 to -5")
    if not -9 <= loudness.true_peak_db <= 0:
        raise ConfigError(f"{path}: [loudness] true_peak_db must be from -9 to 0")
    return settings
