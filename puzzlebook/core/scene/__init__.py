"""Desk-scene art for story-book interiors: table, sheet, anchors and seeded props, in greys."""

from puzzlebook.core.scene.arrange import decor_box, overlaps, place_props
from puzzlebook.core.scene.background import sheet_rect
from puzzlebook.core.scene.clue_props import TAG_PROPS
from puzzlebook.core.scene.measure import text_floor
from puzzlebook.core.scene.page import SceneStyle, begin_page, finish_page
from puzzlebook.core.scene.props import GENERIC_PROPS, Prop, draw_red_underline
from puzzlebook.core.scene.themes import THEME_PROPS, port_motif, props_for, theme_family

__all__ = [
    "GENERIC_PROPS",
    "TAG_PROPS",
    "THEME_PROPS",
    "Prop",
    "SceneStyle",
    "begin_page",
    "decor_box",
    "draw_red_underline",
    "finish_page",
    "overlaps",
    "place_props",
    "port_motif",
    "props_for",
    "sheet_rect",
    "text_floor",
    "theme_family",
]
