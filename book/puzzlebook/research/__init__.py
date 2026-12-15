"""Niche research from owner-taken screenshots and saved chart pages (ADR 0014, 0022, 0039);
no network call, no model call."""

from puzzlebook.research.charts import Chart, ChartEntry, read_chart
from puzzlebook.research.combinations import (
    Combination,
    ComboScore,
    find_combinations,
    parents_of,
    ranked_combinations,
    score_combination,
)
from puzzlebook.research.pairs import Draw, Theme, collect_themes, draw_pairs
from puzzlebook.research.report import ReportRow, ranked_rows, render_report
from puzzlebook.research.scoring import NicheScore, score_snapshot
from puzzlebook.research.search import SearchDraft, read_search_page
from puzzlebook.research.snapshot import (
    SNAPSHOT_SCHEMA,
    BookSignal,
    Snapshot,
    check_snapshot,
    keyword_key,
)
from puzzlebook.research.store import find_niche, save_snapshot, stored_snapshots
from puzzlebook.research.themes import (
    THEMES_SCHEMA,
    ThemeEntry,
    ThemeFile,
    ThemesReply,
    stored_theme_files,
    write_theme_file,
)

__all__ = [
    "SNAPSHOT_SCHEMA",
    "THEMES_SCHEMA",
    "Draw",
    "Theme",
    "ThemeEntry",
    "ThemeFile",
    "ThemesReply",
    "collect_themes",
    "draw_pairs",
    "stored_theme_files",
    "write_theme_file",
    "BookSignal",
    "Chart",
    "ChartEntry",
    "ComboScore",
    "Combination",
    "NicheScore",
    "ReportRow",
    "SearchDraft",
    "Snapshot",
    "check_snapshot",
    "find_combinations",
    "find_niche",
    "keyword_key",
    "parents_of",
    "ranked_combinations",
    "ranked_rows",
    "read_chart",
    "read_search_page",
    "render_report",
    "save_snapshot",
    "score_combination",
    "score_snapshot",
    "stored_snapshots",
]
