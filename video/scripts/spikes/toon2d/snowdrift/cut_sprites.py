"""Cut Gemini sprite sheets into named object pictures for the toon2d engine (spike, ADR 0029).

For each sheet in sprites/sheets.toml: remove the green, crop each cell's object, and write
`<name>.png` plus `sprites.json` (size in world units and hand grip) into the output folder.
A sheet with no entry in sprites/LICENCES.toml is refused, and the code drawings stay in use.
make_project.py runs this; alone, from `video/`:
    uv run python scripts/spikes/toon2d/snowdrift/cut_sprites.py /tmp/sprites
"""

import json
import re
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder

SHEETS = Path(__file__).parent / "sprites"
# How much greener than red and blue a pixel is. Below KEEP it is object, above DROP background.
KEEP, DROP = 40, 150
EDGE_PX = 5  # only pixels this close to the background lose their green fringe
NAME = re.compile(r"[a-z][a-z0-9_]*")


def key_green(picture: Image.Image) -> np.ndarray:
    """RGBA pixels with the flat green made transparent, with a soft edge for JPEG sheets."""
    rgb = np.asarray(picture.convert("RGB"), dtype=np.int32)
    other = np.maximum(rgb[..., 0], rgb[..., 2])
    greenness = rgb[..., 1] - other
    alpha = np.clip((DROP - greenness) * 255 / (DROP - KEEP), 0, 255).astype(np.uint8)
    background = Image.fromarray(((alpha < 255) * 255).astype(np.uint8))
    near = np.asarray(background.filter(ImageFilter.MaxFilter(EDGE_PX))) > 0
    out = rgb.copy()
    out[..., 1] = np.where(near, np.minimum(rgb[..., 1], other), rgb[..., 1])
    return np.dstack([out.astype(np.uint8), alpha])


def crop_cell(pixels: np.ndarray, columns: int, rows: int, index: int) -> np.ndarray:
    height, width = pixels.shape[:2]
    row, column = divmod(index, columns)
    cell = pixels[
        row * height // rows : (row + 1) * height // rows,
        column * width // columns : (column + 1) * width // columns,
    ]
    solid = cell[..., 3] > 128
    if not solid.any():
        raise ValueError(f"cell {index + 1} is empty")
    if solid[0].any() or solid[-1].any() or solid[:, 0].any() or solid[:, -1].any():
        raise ValueError(f"cell {index + 1}: the object crosses the edge of its cell")
    ys, xs = np.nonzero(solid)
    top, left = max(0, ys.min() - 2), max(0, xs.min() - 2)
    return cell[top : ys.max() + 3, left : xs.max() + 3]


def cut(out: Path, sheets: Path = SHEETS) -> list[str]:
    """Write the sprites of every licensed sheet into `out`. Returns the refusals, as text."""
    listed = tomllib.loads((sheets / "sheets.toml").read_text(encoding="utf-8"))["sheet"]
    out.mkdir(parents=True, exist_ok=True)
    sprites, refused = {}, []
    for sheet in listed:
        try:
            folder = LicensedFolder(sheets)
            path = folder.path(sheet["file"])
            _require_video_use(sheets, sheet["file"])
        except AssetLicenceError as error:
            refused.append(f"{sheet['file']}: {error}")
            continue
        pixels = key_green(Image.open(path))
        for index, cell in enumerate(sheet["cell"]):
            name = cell.get("name", "")
            if not name:
                continue
            if not NAME.fullmatch(name):
                raise ValueError(f"bad object name {name!r}")
            picture = crop_cell(pixels, sheet["columns"], sheet["rows"], index)
            Image.fromarray(picture, "RGBA").save(out / f"{name}.png")
            sprites[name] = {key: cell[key] for key in ("height", "grip") if key in cell}
    # Rewritten on every run, so a sprite whose licence entry went away is no longer used.
    (out / "sprites.json").write_text(json.dumps(sprites, indent=1), encoding="utf-8")
    return refused


def _require_video_use(folder: Path, name: str) -> None:
    entries = tomllib.loads((folder / "LICENCES.toml").read_text(encoding="utf-8"))["file"]
    if not any(entry["path"] == name and entry.get("video_use") is True for entry in entries):
        raise AssetLicenceError(f"{name} is not cleared for video use")


if __name__ == "__main__":
    for message in cut(Path(sys.argv[1])):
        print(f"REFUSED {message}")
