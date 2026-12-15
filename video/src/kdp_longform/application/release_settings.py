"""Settings of the `release` command, loaded from `config/release.toml`."""

from dataclasses import dataclass


@dataclass(frozen=True)
class QaSettings:
    min_runtime_s: float
    max_runtime_s: float
    warn_runtime_s: float  # a longer video passes with a WARN
    target_lufs: float
    lufs_tolerance: float
    max_true_peak_dbfs: float
    max_silence_s: float
    silence_floor_db: float
    timing_tolerance_s: float
    suspect_name_similarity: float
    opening_deadline_s: float  # promise, proof and plan end by here (ADR 0021)
    first_puzzle_deadline_s: float  # with a POV cold open, puzzle 1 starts by here (ADR 0023)
    min_fair_clues: int  # fewest clues that together give the culprit
    min_solution_s: float  # the solution screen stays at least this long


@dataclass(frozen=True)
class TitleSettings:
    hard_max_chars: int
    min_chars: int
    target_min_chars: int
    target_max_chars: int
    hook_chars: int
    opener_window: int
    opener_max: int
    variety_lookback: int
    hook_types: tuple[str, ...]
    tails: tuple[str, ...]
    difficulty_words: tuple[str, ...]  # each title has exactly one
    elite_tags: tuple[str, ...]
    elite_max_options: int  # of the three titles of one video
    elite_window: int  # an elite default title at most once in this many videos
    mystery_nouns: tuple[str, ...]
    variants: tuple[str, ...]
    banned_phrases: tuple[str, ...]
    bare_openers: tuple[str, ...]


# `grid-*` put the grid card first. `evidence-close` fills the frame with the lens over the word.
LAYOUTS = ("grid-left", "grid-right", "grid-low", "grid-close", "evidence-close")
SETTING_CUES = ("curtain", "bookshelf", "fog", "ship_rail")  # drawn at the edge beside the card


@dataclass(frozen=True)
class Hue:
    base: str  # the dark colour at the edges
    glow: str  # the light colour behind the detective


@dataclass(frozen=True)
class LayoutPlan:
    """Where the parts of one layout sit. All values are pixels of the 1280 x 720 picture."""

    mirrored: bool  # flips the card tilt and the setting cue, and anchors the card to the right
    card_scale: float  # 1.0 is the size that `cell_px` and `letter_size_px` give
    card_edge_px: int  # from the card's own side of the picture, may be negative: runs off
    card_top_px: int
    card_in_front: bool  # the card covers the detective, not the other way round
    detective_scale: float  # 1.0 is `detective_figure_height_px`
    detective_centre_x_px: int
    detective_top_px: int
    glow_y_px: int  # the glow and the spotlight sit behind the detective
    text_left: bool  # the words and the "?" badge go to the top-left corner


@dataclass(frozen=True)
class BannerStyle:
    """A bar with the question on it. The longest word takes `keyword_colour`."""

    position: str  # "top" or "bottom"
    fill: str
    edge: str  # a thin line on the side that faces the picture
    text_colour: str
    keyword_colour: str
    outline: str  # round each letter


BANNER_POSITIONS = ("top", "bottom")


@dataclass(frozen=True)
class Expression:
    """How the rig's face parts move. Offsets are in the rig's viewbox units, plus means up."""

    mouth: str  # a mouth part of the rig
    mouth_width_scale: float
    mouth_height_scale: float
    left_brow_lift: float  # left and right as the viewer sees them
    right_brow_lift: float
    pupil_shift: float  # plus moves both pupils to the viewer's right
    # The pack expression that stands for this face on a format 4 rig, which brings its own
    # brows, eyes and mouths. The fields above then do not apply (ADR 0018).
    pack_expression: str = ""


@dataclass(frozen=True)
class ThumbnailSettings:
    width: int
    height: int
    max_bytes: int
    text_max_words: int
    phone_width: int
    phone_height: int
    font: str
    text_size_px: int
    banner_height_px: int
    banner_text_size_px: int
    grid_cols: int
    grid_rows: int
    cell_px: int
    card_padding_px: int
    letter_size_px: int
    card_tilt_deg: float
    lens_radius_cells: float
    lens_radius_cells_diagonal: float
    lens_zoom: float
    detective_figure_height_px: int  # the whole figure, most of it below the picture
    timestamp_width_px: int  # the bottom-right box that YouTube covers
    timestamp_height_px: int
    shadow_opacity: float
    shadow_blur_px: int
    card_colour: str
    outline_colour: str
    ink_colour: str
    faded_colour: str
    marker_colour: str
    text_colour: str
    badge_colour: str
    rim_colour: str
    handle_colour: str
    glow_colour: str
    brow_box: tuple[float, ...]  # left, top, right, bottom of the brows in the rig's viewbox
    pupil_fill: str  # the fill colour of the pupil shapes in the eyes part
    hues: dict[str, Hue]
    expressions: dict[str, Expression]
    layouts: dict[str, LayoutPlan]  # exactly the names in LAYOUTS
    banners: dict[str, BannerStyle]


@dataclass(frozen=True)
class ReviewSettings:
    max_keyframes: int
    keyframe_offset_s: float
    keyframe_width_px: int
    keyframe_quality: int


@dataclass(frozen=True)
class OutlierSettings:
    min_score: float  # views over a channel's usual views that make a swipe row an outlier
    winner_ratio: float  # our views_7d over the average of the videos before
    winner_window: int  # how many videos before make that average
    remix_window: int  # a winner is remixed once in this many videos


@dataclass(frozen=True)
class ReleaseSettings:
    qa: QaSettings
    title: TitleSettings
    thumbnail: ThumbnailSettings
    review: ReviewSettings
    outliers: OutlierSettings
