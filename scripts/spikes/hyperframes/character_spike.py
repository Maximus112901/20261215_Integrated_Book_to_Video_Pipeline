"""Write the ART-D spike project: one 8 s scene of the ghost dog detective (ADR 0011).

Run from the repository root:  uv run python scripts/spikes/hyperframes/character_spike.py
Then render with scripts/spikes/hyperframes/character_render.ps1.
"""

from pathlib import Path

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.infrastructure.character_page import write_scene_project
from kdp_longform.infrastructure.config import load_video_settings

BOOK = Path("input/books/ghost_dog_murder_mystery_word_search")
PROJECT = Path("work/hf_char/project")

settings = load_video_settings(Path("config/video.toml"))
sizes = frozenset(range(1, 40))
book = parse_pack((BOOK / "video_pack.json").read_text(encoding="utf-8"), video_grid_sizes=sizes)
write_scene_project(
    PROJECT,
    book.characters[0],
    BOOK,
    settings.character,
    settings.stage,
    "linear-gradient(#2b2118, #18120d)",
    speaking=(1.0, 6.0),
)
print("wrote", PROJECT / "index.html")
