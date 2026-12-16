"""Tunable values as typed data. They are read from `config/video.toml`, never set in code."""

from dataclasses import dataclass, field

from kdp_longform.domain.connector import Connector


@dataclass(frozen=True)
class Rect:
    x: float
    y: float
    w: float
    h: float

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def inside(self, outer: "Rect") -> bool:
        return (
            self.x >= outer.x
            and self.y >= outer.y
            and self.right <= outer.right
            and self.bottom <= outer.bottom
        )

    def intersects(self, other: "Rect") -> bool:
        return (
            self.x < other.right
            and other.x < self.right
            and self.y < other.bottom
            and other.y < self.bottom
        )


@dataclass(frozen=True)
class StageSettings:
    width: int
    height: int
    fps: int


@dataclass(frozen=True)
class SafeZone:
    margin: int
    bottom_band: int
    bottom_right_box: tuple[int, int]
    top_right_box: tuple[int, int]

    def area(self, stage: StageSettings) -> Rect:
        return Rect(
            self.margin,
            self.margin,
            stage.width - 2 * self.margin,
            stage.height - self.margin - max(self.margin, self.bottom_band),
        )

    def keep_clear(self, stage: StageSettings) -> tuple[Rect, Rect]:
        bottom_w, bottom_h = self.bottom_right_box
        top_w, top_h = self.top_right_box
        return (
            Rect(stage.width - bottom_w, stage.height - bottom_h, bottom_w, bottom_h),
            Rect(stage.width - top_w, 0, top_w, top_h),
        )


@dataclass(frozen=True)
class LayoutSettings:
    board_size: int
    panel_gap: int
    grid_fill: float


@dataclass(frozen=True)
class CameraSettings:
    resample: str
    supersample: int
    establish_zoom_end: float
    max_zoom: float
    drift_amplitude_px: float
    drift_period_s: float
    move_s: float


@dataclass(frozen=True)
class PacingSettings:
    bumper_s: float
    establish_s: float
    reveal_per_word_s: float
    sweep_s: float
    recap_s: float


@dataclass(frozen=True)
class TimerSettings:
    base_s: float
    min_s: float
    max_s: float
    per_target_s: dict[str, float]
    low_time_s: float


@dataclass(frozen=True)
class RenderSettings:
    max_slots: int
    hyperframes_workers: int
    x264_preset: str
    x264_crf: int
    max_segment_s: float


@dataclass(frozen=True)
class ChapterSettings:
    min_count: int
    min_length_s: float


@dataclass(frozen=True)
class ArtSettings:
    """How book art is drawn (ADR 0010). Every size is in stage pixels, every time in seconds."""

    enabled: bool
    raster_scale: float  # a scene is rasterised at stage width x this, so a push-in stays sharp
    cover_raster_width: int  # the whole cover PDF is rasterised at this width
    cover_front_aspect: float  # front panel width / height, bleed included
    fade_s: float
    hook_zoom_end: float  # push-in of the hook screen art
    hook_scrim: float  # 0..1: how much of the dark screen covers the hook art
    hook_focus: tuple[float, float]  # where the push-in aims, as shares of the scene
    vignette_w: int  # side panel of a round
    vignette_h: int
    vignette_radius: int
    vignette_frame_px: int
    vignette_zoom_end: float
    vignette_focus: tuple[float, float]
    drift_period_s: float  # one slow push and pull of the vignette, one drift of the strip
    strip_w: int  # act bumper strip
    strip_h: int
    strip_slide_s: float
    strip_zoom: float
    strip_drift_px: float
    badge_height: int  # the cover thumbnail in the attribution badge
    badge_opacity: float
    badge_bob_px: float
    badge_bob_period_s: float
    mention_s: float  # book mention screen, mid-video
    end_screen_s: float
    cover_height: int  # the large cover of the mention and the end screen
    cover_tilt_deg: float
    cover_tilt_period_s: float
    slot_w: int  # the two empty video slots of the end screen
    slot_h: int
    pulse_s: float  # the round's art window pulses this long at each found word
    pulse_zoom: float  # extra zoom at the top of a pulse
    pulse_frame_px: int  # extra frame width at the top of a pulse
    outro_zoom_start: float  # the closing screen pulls out from this zoom to 1
    card_sharpen_s: float  # a missing-word item card sharpens over this time
    card_locked_block_px: int  # pixel block size of a locked card, in stage pixels
    card_locked_dim: float  # 0..1: how dark a locked card is


@dataclass(frozen=True)
class CharacterSettings:
    """How the rigged character moves in a character scene (ADR 0011). Angles are degrees."""

    scene_s: float  # length of one scene
    sway_deg: float  # head turn, swings between plus and minus this
    sway_period_s: float
    breathe_px: float  # torso bob in viewbox units
    breathe_period_s: float
    arm_deg: float  # upper arm swing
    forearm_deg: float
    arm_period_s: float
    blink_every_s: float
    blink_s: float  # eyes closed this long
    mouth_step_s: float  # one mouth shape lasts this long while speaking
    safe_area_share: float  # the character fills this share of the safe area (0 to 1)
    camera_zoom: float  # the GSAP push over one scene ends at this scale (ADR 0024)
    seed: int  # seeds the dust motes, so two renders of a scene match (ADR 0024)
    hyperframes_home: str  # folder with node/, cache/ and config/, relative to the project root
    hyperframes_workers: int  # capture workers for one scene, also its cost in render slots


@dataclass(frozen=True)
class PhoneSettings:
    """The phone check: a still is scaled to this width, and a grid letter must stay tall enough."""

    width_px: int  # CSS pixels across the video: a phone held sideways, full screen
    min_letter_px: float  # shortest height of a capital letter of the grid, after the scale


@dataclass(frozen=True)
class CaseLookSettings:
    """How a themed case draws over its backdrops (ADR 0016)."""

    round_dim: float  # brightness left in a backdrop behind a puzzle
    round_blur_px: float
    panel_alpha: int  # the panel behind text, 0 to 255
    text_contrast: float  # WCAG ratio for text
    puzzle_contrast: float  # WCAG ratio for the word list and the timer
    screen_dim: float  # brightness left behind a case board, solution or game
    story_dim: float  # brightness left behind the story of the opening: the scene shows through
    scene_zoom: float  # a clue scene zooms in by this share over its length
    # The detective stands in the foreground and the bottom edge cuts her legs (ADR 0020).
    # Height of the figure and where its top is, as shares of the stage height.
    figure_height: float
    figure_top: float
    close_height: float  # the larger crop of a clue scene
    close_top: float
    figure_outward_px: int  # a clue scene's figure stands this far off its column
    gesture_s: float  # how long the detective takes to reach a gesture
    motion_steps: int  # a gesture and a tail wag are drawn in this many steps
    wag_period_s: float  # one swing of the dog's tail there and back
    card_stagger_s: float  # each suspect card moves this much later than the one before
    busy_edge_share: float  # `release` flags a text panel's backdrop with more edges than this
    lookalike_distance: int  # `release` warns at or below this many differing hash bits of 64
    # The part of a suspect figure that its card shows, as shares of the rig's viewbox height.
    # One window for all suspects, so no card frames one of them differently (ADR 0018).
    portrait_top: float
    portrait_height: float
    room_behind_puzzles: bool  # a pack's case room also stands behind the puzzles
    dog_pose: str  # the pose of the pack's dog where a themed case shows it
    culprit_expression: str  # the face of the culprit on the closing screen


@dataclass(frozen=True)
class PovColdOpenSettings:
    """The killer's POV cold open (ADR 0023): 8 beats, 0 to 7, then silence and the title sting.

    Lists with one value per beat are indexed by beat number.
    """

    beat_s: tuple[float, ...]  # the length of beats 0 to 7
    silence_s: float  # black and silent after beat 7
    sting_s: float  # the channel's title sting
    flash_s: float  # "Remember this?" beat-7 still at the middle puzzle (Run B)
    caption_s: float  # floor for a fake-out replay caption screen (Run B)
    min_s: float  # the whole cold open, sting included
    max_s: float
    line_lead_s: float  # a line starts typing this long after its beat starts
    type_chars_per_s: float
    read_base_s: float  # a typed line stays at least read_base_s + read_per_char_s x characters
    read_per_char_s: float
    heartbeat_bpm: tuple[float, ...]  # per beat. 0: no heartbeat in that beat
    stillness_s: float  # beat 7 starts with the figure still
    grin_step_s: float  # the mouth takes one step to the grin every grin_step_s
    shock_breath_hz: float  # beat 5: fast, shallow breaths
    calm_breath_hz: float  # beats 6 and 7
    breath_units: float  # how far a breath lifts the head and arms, in rig units
    tremble_deg: float  # beat 5: the hands shake by this many degrees
    tremble_hz: float
    head_turn_deg: float  # beat 6: the head turns away and back
    fist_at: float  # beat 6: the share of the beat when the fist comes up on the hit
    void_top: float  # beats 5 to 7: the rig's top edge, as a share of the stage height
    void_height: float  # beats 5 to 7: the rig's height, as a share of the stage height
    mouth_margin: float  # the darkness ends this many rig units above the mouth's top
    push_in: float  # beat 7: the camera pushes in by this share
    snap_zoom: float  # beat 2: the snap zoom on the sting
    snap_frames: int
    shake_frames: int  # beat 3: the camera shake on the cut to colour
    shake_px: float
    dutch_deg: float  # beat 3: the camera's slow tilt
    rim_px: float  # how far the rim light's copy of the figure is offset
    motion_sample_s: float  # the motion check: one frame every motion_sample_s
    motion_level: int  # a pixel changed when a channel moves more than this (0 to 255)
    motion_min_share: float  # two samples differ when this share of pixels changed
    seed: int  # dust, grain and the walk: the same seed, the same video
    text_box: tuple[float, float, float, float]  # the thought box: x, y, width, height in px
    text_px: int  # the thoughts' letter size
    card_box: tuple[float, float, float, float]  # beat 0's location card
    title_box: tuple[float, float, float, float]  # the title sting's card
    font: str  # a font id of input/fonts/fonts.toml, for the thoughts and the location card
    title_font: str
    title_card: str  # the channel's name on the title sting
    hyperframes_home: str  # the pinned HyperFrames 0.10.30 and GSAP 3.14.2 install
    hyperframes_workers: int
    # Beat 1 generic oblong head (not the rig's real head; no hair/hat/head-size
    # trait leaks). Sized from torso width so no head trait shows. Centre x = posed head
    # pivot x (alignment only).
    head_width_frac: float  # ellipse width = head_width_frac x torso bbox width (stand pose)
    head_aspect: float  # ellipse height = width x head_aspect (vertical oblong, aspect > 1)
    head_overlap_frac: float  # ellipse bottom sits (1 - this) x height below the torso top


@dataclass(frozen=True)
class ScoreSettings:
    """The rank card of a case video (ADR 0020)."""

    ranks: tuple[str, ...]  # lowest first
    from_shares: tuple[float, ...]  # the share of the timed words at which each rank starts
    card_s: float


@dataclass(frozen=True)
class VideoSettings:
    stage: StageSettings
    safe_zone: SafeZone
    layout: LayoutSettings
    camera: CameraSettings
    pacing: PacingSettings
    timer: TimerSettings
    render: RenderSettings
    chapters: ChapterSettings
    art: ArtSettings
    character: CharacterSettings
    phone: PhoneSettings
    score: ScoreSettings
    case_look: CaseLookSettings
    pov_cold_open: PovColdOpenSettings
    # character id -> the filler at its neck
    neck_connectors: dict[str, Connector] = field(default_factory=dict)


@dataclass(frozen=True)
class ThemeSkin:
    name: str
    colors: dict[str, str]
    alphas: dict[str, int]
    fonts: dict[str, str]  # role -> font id


@dataclass(frozen=True)
class CaseRoundSettings:
    """The timings of a case file puzzle round, from `config/profiles/case_file.toml`."""

    establish_s: float
    solve_s: dict[int, float]  # cells per side -> solve timer
    reveal_per_word_s: float
    sweep_s: float
    missing_s: float
    clue_s: float
    clue_build_s: float  # the part of clue_s in which the cells light up
    reading_wpm: float
    note_min_s: float
    note_extra_s: float  # added to every case note after its reading time
    spotlight_prompt_s: float  # a spotlight shows "Find WORD" for this long, then the countdown
    spotlight_countdown_s: float
    spotlight_reveal_s: float  # the word lights up and the host comments, at least this long
    spotlight_tick_s: float  # the clock ticks in the last part of a spotlight countdown
    guess_s: float  # the viewer guesses the sentence from the lit leftover letters for this long


@dataclass(frozen=True)
class CaseEpisodeSettings:
    """The parts of a case file video around its rounds, from `config/profiles/case_file.toml`."""

    grid_by_puzzle: tuple[int, ...]  # cells per side for puzzle 1, 2, ... The last value repeats.
    spotlights_per_puzzle: int  # `plan` drafts this many spotlight words for each puzzle
    # `plan` drafts an odd one out after these puzzles, and a leftover letter guess in these.
    odd_one_out_after_puzzles: tuple[int, ...]
    leftover_guess_puzzles: tuple[int, ...]
    coordinate_after_puzzles: tuple[int, ...]  # `plan` drafts a coordinate round after these
    odd_one_out_build_s: float  # the four words appear one after another in this time
    odd_one_out_answer_s: float  # the viewer answers while a clock runs
    odd_one_out_reveal_s: float  # the odd word shows, at least this long
    opening_min_s: float  # the opening text stays for its reading time, at least this long
    opening_extra_s: float
    opening_cards_s: float  # the suspect cards appear one after another in this time
    roadmap_s: float  # the screen of the proof and plan lines, at least this long (ADR 0021)
    who_did_it_s: float  # countdown before the solution. 0 leaves it out
    board_s: float  # the first board, where the names appear
    board_build_s: float
    update_s: float  # the board after each puzzle
    update_build_s: float
    cross_out_s: float  # time to draw one cross-out line
    case_board_s: float  # every clue and cross-out, before the hints
    case_board_build_s: float
    hint_s: float
    solution_min_s: float
    solution_build_s: float  # culprit, place, item and then the reveal text appear in this time
    outro_s: float
    length_min_s: float  # outside this band `plan` warns
    length_max_s: float
    # Mini games of a themed case (ADR 0016). `plan` drafts one after each of these video
    # puzzles, counted from 1 within the mystery.
    game_after_puzzles: tuple[int, ...]
    game_build_s: float  # the question and cards appear
    game_answer_s: float  # the countdown
    game_reveal_s: float  # the answer shows, at least this long
    # The acts structure (ADR 0027).
    acts_vote_s: float  # countdown before the reveal
    acts_update_s: float  # the board after each puzzle
    acts_solution_min_s: float
    # The shorter steps of a puzzle round after a timer, in place of the values of [round].
    acts_spotlight_reveal_s: float
    acts_reveal_per_word_s: float
    acts_missing_s: float
    acts_clue_s: float
    acts_clue_build_s: float
    acts_full_sweep_puzzles: tuple[int, ...]  # video puzzles that light the words one by one
    acts_length_min_s: float
    acts_length_max_s: float


@dataclass(frozen=True)
class ProfileSettings:
    """What the planner needs from a profile in `config/profiles/`."""

    name: str
    min_s: float
    max_s: float
    grid_size: dict[str, int]  # act level -> cells per side
    targets: dict[str, int]  # act level -> words asked for


@dataclass(frozen=True)
class VoiceSettings:
    """The local TTS model and voice (ADR 0003), from `config/audio.toml`."""

    model_file: str  # in input/models/kokoro/
    voices_file: str
    model_sha256: str
    voices_sha256: str
    voice: str
    speed: float
    lang: str
    speech_wpm: float  # estimate for `plan`, before any line is synthesized
    engine: str = "kokoro"  # "kokoro" is the fallback. "custom" reads config/voice_custom.toml


@dataclass(frozen=True)
class CustomVoiceSettings:
    """A voice made from the owner's and a friend's recordings (run 11 slice b, `voice-cloning`
    plan). It runs in an isolated environment, so the main project gains no package."""

    model_folder: str  # in input/models/
    model_sha256: dict[str, str]  # file -> hash, every file the model loads
    python: str  # the isolated environment's interpreter, relative to the project root
    worker: str  # the script that python runs, relative to the project root
    owner_reference: str  # in input/voices/
    friend_reference: str  # in input/voices/
    friend_weight: float  # 0 is the owner's voice, 1 is the friend's
    consent_file: str  # in input/voices/. The friend's written statement
    exaggeration: float
    cfg_weight: float
    temperature: float
    seed: int
    audition_weights: tuple[float, ...]  # blends that `voice-audition` renders


@dataclass(frozen=True)
class NarrationSettings:
    """Where the spoken lines sit on a screen or in a round."""

    lead_s: float  # silence before the first line of a screen
    gap_s: float  # silence between two lines
    tail_s: float  # silence after the last line, before the screen ends
    nudge_at: float  # the nudge starts at this share of the solve window
    gap_jitter: float = 0.0  # each gap between lines varies by up to this share of gap_s
    # Extra silence after a line that ends so. People wait longer after a question or a trailing
    # off than after a plain statement. Added to the gap, never to the last line of a screen.
    pause_question_s: float = 0.0
    pause_exclaim_s: float = 0.0
    pause_ellipsis_s: float = 0.0

    @property
    def punctuation_pauses(self) -> tuple[float, float, float]:
        return (self.pause_question_s, self.pause_exclaim_s, self.pause_ellipsis_s)


@dataclass(frozen=True)
class DeliverySettings:
    """Humanized delivery (ADR 0025, amendment 1). Markers in a line always apply. The seeded
    variation applies only with `variation`."""

    variation: bool = False
    pace: float = 1.0  # the speed of every generated line. 1 is the voice's own
    exclaim_tempo: float = 1.0  # also applies to a line that ends with !
    ellipsis_tempo: float = 1.0  # also applies to a line that ends with ...
    speed_jitter: float = 0.04  # each line is up to this share faster or slower
    pitch_jitter_semitones: float = 0.4
    pause_jitter: float = 0.2  # each marked pause varies by up to this share
    slow_rate: float = 0.88  # the speed after `{slow}`
    fast_rate: float = 1.12
    trim_silence_db: float = -45.0  # audio under this level is silence
    min_silence_ms: int = 120  # a shorter silence is part of a word, not a pause
    search_share: float = 0.2  # how far from its mark a silence may be, as a share of the line


@dataclass(frozen=True)
class MixSettings:
    sample_rate: int
    voice_db: float
    bed_files: tuple[
        str, ...
    ]  # in input/audio/beds/, played in turn, each crossfaded into the next
    bed_db: float
    bed_crossfade_s: float
    duck_db: float  # added to the bed while someone speaks
    attack_s: float
    release_s: float
    foley_files: dict[str, str]  # sound name -> file in input/audio/foley/
    foley_db: dict[str, float]
    foley_start_s: dict[str, float]  # where in the file the effect starts
    foley_max_s: dict[str, float]  # an effect file may be long: only this much of it plays
    foley_fade_s: float  # fade-out at the cut, so a trimmed effect does not click
    stinger_files: dict[
        str, str
    ]  # chapter title -> file in input/audio/beds/, plays from its start
    stinger_db: float
    stinger_fade_s: float  # fade-out where a stinger ends, at the file's end or the chapter's
    breath_files: tuple[str, ...]  # in input/audio/breaths/, the owner's own breaths, in turn
    breath_db: float
    breath_min_line_s: float  # a line at least this long gets a breath before it
    breath_gap_s: float  # the breath ends this long before the line starts
    room_file: str  # in input/audio/room/, the owner's room tone, looped under the whole video
    room_db: float
    # A recorded breath has a long noise floor around a short burst, and it is brighter than the
    # narrator. `shaped_breath` cuts to the burst and rounds off the highs so it sits in the voice.
    breath_trim_db: float = 14.0  # keep the part within this many dB of the breath's peak
    breath_pad_s: float = 0.05  # kept on each side of that part
    breath_fade_s: float = 0.12  # fade in and out of the kept part
    breath_lowpass_hz: float = 4500.0  # 0 is off
    # "recorded": the owner's files in breath_files. "voice": the narrator says each of
    # breath_texts, so the breath has the voice's own sound and room. Played in turn.
    breath_source: str = "recorded"
    breath_texts: tuple[str, ...] = ("Hhh.",)
    breath_voice_db: float = -12.0  # a spoken breath is as loud as speech, so it sits higher up

    @property
    def breath_level_db(self) -> float:
        return self.breath_voice_db if self.breath_source == "voice" else self.breath_db


@dataclass(frozen=True)
class ImportSettings:
    """How `import-audio` turns a downloaded file into the mono WAV that the mix reads."""

    bed_rms: float  # music is scaled to this RMS, so two beds sit at the same level
    effect_peak: float  # an effect is scaled to this peak
    silence_db: float  # leading samples under this level are cut, so an effect starts on its hit


@dataclass(frozen=True)
class LoudnessSettings:
    """Speech compression, gain to target and a peak limiter (Q5 plan, as built).

    loudnorm's linear mode cannot reach the target here: raw speech peaks sit about 20 dB over
    its loudness, and dynamic mode would lift the ducked bed in the quiet solve windows.
    """

    integrated_lufs: float  # start value, not verified against a YouTube source (ADR 0003)
    true_peak_db: float
    tolerance_lu: float  # `generate` warns when the measured result is further off
    voice_threshold_lu: float  # compressor threshold, relative to the voice's own loudness
    voice_ratio: float
    voice_attack_ms: float
    voice_release_ms: float
    limiter_margin_db: float  # the limiter sits this far under true_peak_db
    limiter_rate: int  # the limiter runs oversampled, so peaks between samples count
    gain_steps: int  # measure-and-correct passes for the gain
    gain_step_lu: float  # stop correcting once this close to the target


@dataclass(frozen=True)
class AudioOutputSettings:
    sample_rate: int
    channels: int
    bitrate: str
    aac_coder: str  # ffmpeg's `-aac_coder`


@dataclass(frozen=True)
class ColdOpenMixSettings:
    """The killer's POV cold open's sound (ADR 0023): one level per sound of `sound_cues`."""

    gains_db: dict[str, float]
    drone_fade_s: float  # the drone fades out and in around beat 6, the drop to near silence
    peak: float  # the mix is scaled so its highest sample is this (0 to 1)


@dataclass(frozen=True)
class AudioSettings:
    voice: VoiceSettings
    narration: NarrationSettings
    mix: MixSettings
    audio_import: ImportSettings
    loudness: LoudnessSettings
    output: AudioOutputSettings
    cold_open_mix: ColdOpenMixSettings | None = None  # None only where a test builds settings
    delivery: DeliverySettings = DeliverySettings()


@dataclass(frozen=True)
class StemSettings:
    """Recorded voice stems (ADR 0025). A stem is untrusted input, so each limit is a refusal."""

    folder: str  # in input/voices/, one sub-folder per book slug
    suffixes: tuple[str, ...]  # file types that are read, such as ".wav" and ".mp3"
    max_bytes: int
    max_seconds: float
    sample_rate: int  # the decoded WAV, the same as the speech cache


# The model's own behaviour: its generation_config.json, and the full reference for a clone. A
# setting that equals its default stays out of the cache key, so older clips stay valid.
QWEN_NARRATION_DEFAULTS = {
    "x_vector_only": False,
    "temperature": 0.9,
    "subtalker_temperature": 0.9,
    "top_p": 1.0,
    "top_k": 50,
}
# The ones that go with each request. x_vector_only is set once, when the reference is read.
QWEN_SAMPLING_NAMES = tuple(name for name in QWEN_NARRATION_DEFAULTS if name != "x_vector_only")


@dataclass(frozen=True)
class QwenVoiceSettings:
    """The designed narrator voice (ADR 0025). It runs in an isolated environment, so the main
    project gains no package. One model is loaded at a time."""

    design_model_folder: str  # in input/models/, the 1.7B VoiceDesign model
    narrate_model_folder: str  # in input/models/, the 0.6B Base model
    design_model_sha256: dict[str, str]  # file -> hash, every file the model loads
    narrate_model_sha256: dict[str, str]
    python: str  # the isolated environment's interpreter, relative to the project root
    worker: str  # the script that python runs, relative to the project root
    profile: str  # the profile id in input/voices/profiles/ that narration uses
    design_dtype: str  # "float16": the GTX 1660 Ti has no native bfloat16
    narrate_dtype: str  # "float32": the 0.6B Base model gives NaN in float16 (ADR 0025, measured)
    attention: str  # "sdpa" or "eager". Never flash-attn
    language: str
    seed: int
    max_new_tokens: int
    # How narration uses the model (ADR 0025, amendment 5). The model takes no style instruction
    # and no speed, so these and the reference are what can change how it sounds.
    x_vector_only: bool  # True copies only the speaker's identity, not the reference's delivery
    temperature: float  # higher is more varied and less stable
    subtalker_temperature: float
    top_p: float
    top_k: int


@dataclass(frozen=True)
class QwenDesignSettings:
    """The style prompt and the sample line. The owner picks both. They are not personal data."""

    profile_id: str
    prompt: str
    sample_line: str
    seed: int
