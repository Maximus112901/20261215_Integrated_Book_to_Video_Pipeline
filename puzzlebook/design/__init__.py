"""HTML/CSS cover templates printed to PDF by Edge (ADR 0015)."""

from puzzlebook.design.character import Character, load_character
from puzzlebook.design.companion import Companion, companion_folder, load_companion
from puzzlebook.design.cover_html import (
    CoverTemplate,
    HtmlCoverBuild,
    check_full_cover,
    cover_fingerprint,
    load_template,
    pop_subtitle,
    render_html_cover,
    require_full_design,
    story_subtitle,
    template_ids,
)
from puzzlebook.design.design_folder import (
    CoverDesign,
    DesignError,
    has_cover_design,
    load_design,
    resolve_design,
)
from puzzlebook.design.edge import EdgeError, find_edge
from puzzlebook.design.interior_art import (
    InteriorArt,
    check_case_art_folder,
    drawn_pictures,
    load_interior_art,
    pack_art_folder,
    unused_pack_art,
    write_opted_in_root,
)
from puzzlebook.design.rig import Rig, load_rig

__all__ = [
    "Character",
    "Companion",
    "CoverDesign",
    "CoverTemplate",
    "DesignError",
    "EdgeError",
    "HtmlCoverBuild",
    "InteriorArt",
    "Rig",
    "check_case_art_folder",
    "check_full_cover",
    "companion_folder",
    "cover_fingerprint",
    "drawn_pictures",
    "find_edge",
    "has_cover_design",
    "load_character",
    "load_companion",
    "load_design",
    "load_interior_art",
    "load_rig",
    "load_template",
    "pack_art_folder",
    "pop_subtitle",
    "render_html_cover",
    "require_full_design",
    "resolve_design",
    "story_subtitle",
    "template_ids",
    "unused_pack_art",
    "write_opted_in_root",
]
