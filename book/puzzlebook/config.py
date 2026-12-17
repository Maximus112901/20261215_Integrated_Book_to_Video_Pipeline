"""Loads config.toml into frozen models. A missing key fails loudly, never silently defaults."""

import tomllib
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.toml"


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class GutterRule(_Frozen):
    max_pages: int
    margin_in: float


class FontRule(_Frozen):
    min_pt: float


class SpineFactors(_Frozen):
    white: float
    cream: float


class CoverRules(_Frozen):
    text_inside_trim_in: float
    spine_text_clearance_in: float
    spine_text_min_pages: int
    barcode_margin_in: float


class PreflightRules(_Frozen):
    min_line_pt: float = Field(gt=0)
    min_gray_fill: float = Field(gt=0, lt=1)
    max_blank_run: int = Field(gt=0)
    max_blank_run_end: int = Field(gt=0)


class ListingRules(_Frozen):
    title_subtitle_max_chars: int
    keyword_count: int
    description_max_chars: int
    description_allowed_tags: list[str]
    description_banned_words: list[str]
    category_count: int = Field(gt=0)


class QuotaRules(_Frozen):
    per_format_per_week: int = Field(gt=0)
    reset_weekday: int = Field(ge=0, le=6)  # Monday is 0, as in datetime.weekday()
    reset_hour_utc: int = Field(ge=0, le=23)
    formats: list[str] = Field(min_length=1)


class KdpRules(_Frozen):
    bleed_in: float
    min_outside_margin_with_bleed_in: float
    gutter_min_in: list[GutterRule]
    fonts: FontRule
    spine_factor_in_per_page: SpineFactors
    cover: CoverRules
    preflight: PreflightRules
    listing: ListingRules
    quota: QuotaRules

    def gutter_minimum(self, page_count: int) -> float:
        for rule in sorted(self.gutter_min_in, key=lambda entry: entry.max_pages):
            if page_count <= rule.max_pages:
                return rule.margin_in
        raise ValueError(f"No KDP gutter rule covers {page_count} pages; update config.toml")


class TrimChoices(_Frozen):
    """One trim size and its margins (ADR 0035). Values come from KDP's own pages."""

    trim_width_in: float
    trim_height_in: float
    outside_margin_in: float
    top_margin_in: float
    bottom_margin_in: float
    gutter_margin_in: float


class TypeScale(_Frozen):
    """Every point size the interior prints, by role (ADR 0035).

    The defaults are the sizes books used before the scale existed, so a book with no large print
    scale prints the same bytes (NFR-2). A large print book takes its scale from
    `[layout.large_print.scale]`.
    """

    heading_pt: float = 18
    subheading_pt: float = 12
    body_pt: float = 11
    hint_pt: float = 9
    label_pt: float = 8
    note_pt: float = 9  # the "final puzzle: letter k" line above a grid
    small_pt: float = 9  # page number and copyright line: not reading text
    ornament_pt: float = 10
    stamp_pt: float = 10
    list_pt: float = 11  # the word list under a grid
    caption_pt: float = 8
    solution_label_pt: float = 10
    title_pt: float = 30
    author_pt: float = 14
    beat_sizes_pt: tuple[float, ...] = (9, 8, 7)  # tried in order
    beat_lines: int = 3
    hints_per_page: int = 2
    reveals_per_page: int = 2

    def reading_sizes(self) -> dict[str, float]:
        """The sizes of text that a reader must read, for the large print floor.

        Derived from the fields, so a new `*_pt` size is checked without being listed here. Only
        `small_pt` (page number, copyright line) has its own, lower floor."""
        sizes = {
            name: value
            for name, value in self
            if name.endswith("_pt") and name != "small_pt" and not isinstance(value, tuple)
        }
        sizes.update({f"beat_sizes_pt[{i}]": size for i, size in enumerate(self.beat_sizes_pt)})
        return sizes


DEFAULT_SCALE = TypeScale()


class LargePrintRules(_Frozen):
    """Our own choice, not a KDP rule: KDP's pages define no large print (ADR 0035)."""

    trim: str  # a key of layout.trims
    floor_pt: float = Field(gt=0)  # least size of any reading text run
    small_floor_pt: float = Field(gt=0)  # least size of the page number and copyright line
    solutions_per_page: int = Field(gt=0)
    words_per_puzzle: int = Field(gt=0)
    scale: TypeScale

    @model_validator(mode="after")
    def _scale_respects_the_floor(self) -> "LargePrintRules":
        for name, size in self.scale.reading_sizes().items():
            if size < self.floor_pt:
                raise ValueError(f"layout.large_print.scale.{name} {size} is under {self.floor_pt}")
        if self.scale.small_pt < self.small_floor_pt:
            raise ValueError("layout.large_print.scale.small_pt is under small_floor_pt")
        return self


class TypeFloor(_Frozen):
    """The floor a book's build enforces. Only a large print book has one."""

    reading_pt: float
    small_pt: float


class LayoutChoices(_Frozen):
    trim_width_in: float
    trim_height_in: float
    outside_margin_in: float
    top_margin_in: float
    bottom_margin_in: float
    gutter_margin_in: float
    font_regular: str
    font_bold: str
    paper: str
    trims: dict[str, TrimChoices] = {}
    large_print: LargePrintRules | None = None
    # Set by `Config.for_book`, never read from config.toml: the book's own scale and floor.
    type_scale: TypeScale = DEFAULT_SCALE
    type_floor: TypeFloor | None = None
    solutions_per_page: int | None = None  # replaces the plugin's count when set
    words_per_puzzle: int | None = None  # the same, for the plugin's words per puzzle


class SimilarityRules(_Frozen):
    """Our own heuristic, not a KDP rule (ADR 0018), so it has no REQUIREMENTS section 6 row."""

    word_overlap: float = Field(gt=0, le=1)


class ResearchRules(_Frozen):
    """Our own heuristic, not a KDP rule (ADR 0014). No source ties any weight or edge to sales."""

    max_snapshot_chars: int = Field(gt=0)
    # Saved chart pages (ADR 0022).
    chart_top: int = Field(gt=0, le=100)
    max_chart_page_bytes: int = Field(gt=0)
    max_books: int = Field(gt=0)
    max_autocomplete: int = Field(gt=0)
    # Chart themes and pairs (ADR 0039).
    max_theme_entries: int = Field(gt=0)
    pair_draw_count: int = Field(gt=0)
    # Result counts below each edge score 1.0, 2/3, 1/3, then 0.0 for a count past the last edge.
    result_count_edges: list[int] = Field(min_length=3, max_length=3)
    weight_demand: float = Field(ge=0)
    weight_competition: float = Field(ge=0)
    weight_recency: float = Field(ge=0)
    weight_cover_gap: float = Field(ge=0)
    weight_opening: float = Field(ge=0)
    # Competition = share x result-count score + (1 - share) x review depth (ADR 0014 amendment).
    result_count_share: float = Field(ge=0, le=1)
    # The combination score (parent proof, combo gap, combo traction); see research/combinations.py.
    weight_parent_proof: float = Field(ge=0)
    weight_combo_gap: float = Field(ge=0)
    weight_combo_traction: float = Field(ge=0)

    @model_validator(mode="after")
    def _edges_rise_and_a_weight_is_set(self) -> "ResearchRules":
        if self.result_count_edges != sorted(set(self.result_count_edges)):
            raise ValueError("research.result_count_edges must rise strictly")
        weights = (
            self.weight_demand,
            self.weight_competition,
            self.weight_recency,
            self.weight_cover_gap,
            self.weight_opening,
        )
        if sum(weights) <= 0:
            raise ValueError("research weights cannot all be zero")
        combo_weights = (
            self.weight_parent_proof,
            self.weight_combo_gap,
            self.weight_combo_traction,
        )
        if sum(combo_weights) <= 0:
            raise ValueError("research combination weights cannot all be zero")
        return self


class ContentRules(_Frozen):
    """Our own list-quality choices (not KDP rules), so they carry no REQUIREMENTS section 6 row."""

    max_word_repeats: int
    spare_words: int
    max_names_per_prompt: int
    max_lists_per_prompt: int
    max_subtheme_chars: int
    max_notes_pages: int
    max_reply_chars: int
    # The research brief (ADR 0016): our own limits, not KDP rules.
    research_min_sources: int
    research_max_queries: int
    research_max_query_chars: int
    research_min_vocabulary: int
    research_max_vocabulary: int
    research_forbidden_terms: list[str]
    # Listing wording the pre-flight panel warns about (FR-52).
    bundle_words: list[str]
    claim_words: list[str]
    # Both relative to the folder holding config.toml.
    trademark_file: str
    profanity_file: str


class StorageChoices(_Frozen):
    database: str  # relative to the folder holding config.toml


class DesignChoices(_Frozen):
    """Our own choice, not a KDP rule (ADR 0015)."""

    browser_path: str = ""  # empty: look in Edge's usual install folders


class Config(_Frozen):
    kdp: KdpRules
    layout: LayoutChoices
    content: ContentRules
    similarity: SimilarityRules
    research: ResearchRules
    storage: StorageChoices
    design: DesignChoices = DesignChoices()

    @model_validator(mode="after")
    def _choices_respect_kdp_minimums(self) -> "Config":
        minimum = self.kdp.min_outside_margin_with_bleed_in
        layout = self.layout

        def check_margins(label: str, margins: "LayoutChoices | TrimChoices") -> None:
            for name in ("outside_margin_in", "top_margin_in", "bottom_margin_in"):
                if getattr(margins, name) < minimum:
                    raise ValueError(f"{label}.{name} is below KDP's minimum of {minimum} in")

        check_margins("layout", layout)
        if layout.paper not in SpineFactors.model_fields:
            raise ValueError(f"layout.paper {layout.paper!r} has no KDP spine factor")
        for key, trim in layout.trims.items():
            check_margins(f"layout.trims.{key}", trim)
        if layout.large_print and layout.large_print.trim not in layout.trims:
            raise ValueError("layout.large_print.trim is not a key of layout.trims")
        return self

    def for_book(self, trim: str | None, large_print: bool) -> "Config":
        """The config one book builds with: its trim, and for large print its scale and floor.

        A NULL trim and no large print give this config unchanged, so old books build as before.
        """
        layout = self.layout
        if large_print:
            rules = layout.large_print
            if rules is None:
                raise ValueError("config.toml has no [layout.large_print] table")
            trim = trim or rules.trim
        if trim is None:
            return self
        if trim not in layout.trims:
            known = ", ".join(sorted(layout.trims)) or "none"
            raise ValueError(f"Unknown trim {trim!r}; config.toml has: {known}")
        changes: dict = dict(layout.trims[trim])
        if large_print:
            changes.update(
                type_scale=rules.scale,
                type_floor=TypeFloor(reading_pt=rules.floor_pt, small_pt=rules.small_floor_pt),
                solutions_per_page=rules.solutions_per_page,
                words_per_puzzle=rules.words_per_puzzle,
            )
        return self.model_copy(update={"layout": layout.model_copy(update=changes)})


def load_config(path: Path = DEFAULT_CONFIG_PATH) -> Config:
    with path.open("rb") as handle:
        return Config.model_validate(tomllib.load(handle))
