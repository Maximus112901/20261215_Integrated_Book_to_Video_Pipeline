"""Book pipeline for the interior: plan pages, generate seeded puzzles, render the PDF."""

from collections.abc import Mapping
from pathlib import Path
from random import Random

from puzzlebook.config import Config
from puzzlebook.core.layout import effective_solutions_per_page, plan_pages
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.core.pdf import render_interior
from puzzlebook.core.scene import Prop
from puzzlebook.core.scene.svg_art import VectorArt
from puzzlebook.core.seeds import puzzle_seed
from puzzlebook.puzzles.base import REGISTRY, Puzzle


def plugin_input(plugin, content: PuzzleContent):
    """What the plugin's `generate` gets for one puzzle. One rule, shared with `video-pack`
    (ADR 0027), so the extra grids are made from the same content as the printed ones."""
    # A case file plugin needs the missing word and the clue too (ADR 0019, item 1).
    if plugin.content_spec.kind == "case":
        return content.model_dump(exclude={"subtheme"})
    return content.words


def generate_puzzles(book: BookSpec, config: Config) -> list[Puzzle]:
    plugin = REGISTRY[book.type_id]
    params_data = dict(book.params)
    # KDP's minimum font size is a rule value, so it comes from config and goes in as a parameter.
    fields = plugin.params_model.model_fields
    layout = config.layout
    if "min_font_pt" in fields:
        # A large print book raises the minimum to its own floor, so small grid letters are refused.
        floor = layout.type_floor.reading_pt if layout.type_floor else 0.0
        params_data["min_font_pt"] = max(config.kdp.fonts.min_pt, floor)
    # The book's type scale sets the plugins' own text sizes (ADR 0035).
    scale = layout.type_scale
    for name, size in (("list_font_pt", scale.list_pt), ("caption_pt", scale.caption_pt)):
        if name in fields:
            params_data[name] = size
    if "framed" in fields and layout.type_floor:  # the large print page design
        params_data["framed"] = True
    params = plugin.params_model(**params_data)
    puzzles = []
    for index, content in enumerate(book.puzzles):
        seed = puzzle_seed(book.seed, 0, index)  # section 0: one section until Phase 6
        puzzle = plugin.generate(params, plugin_input(plugin, content), Random(seed))
        puzzles.append(puzzle.model_copy(update={"seed": seed}))
    return puzzles


def build_interior(
    book: BookSpec,
    config: Config,
    out_path: Path,
    tag_art: Mapping[str, Prop] | None = None,
    case_art: Mapping[int, VectorArt] | None = None,
    scene_art: Mapping[int, VectorArt] | None = None,
) -> Path:
    plugin = REGISTRY[book.type_id]
    per_page = effective_solutions_per_page(config, plugin.solutions_per_page)
    plan = plan_pages(len(book.puzzles), per_page, book.page_count, book.story)
    puzzles = generate_puzzles(book, config)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    render_interior(book, puzzles, plugin, plan, config, out_path, tag_art, case_art, scene_art)
    return out_path
