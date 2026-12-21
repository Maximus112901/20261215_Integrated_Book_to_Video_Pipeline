"""Write `assets/_index.html`: one page to review every shared asset (ADR 0008).

Run from the repository root with `uv run python scripts/assets_index.py`. It reads `assets/` and
writes only that one git-ignored file. For each file it shows a picture where it can, whether a
licence record names it, and who signed the likeness record. It never changes a record.
"""

import html
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
OUTPUT = ASSETS / "_index.html"
RECORD_FILES = ("LICENCES.toml", "fonts.toml")
PICTURES = {".svg", ".png"}
SKIPPED = {"_index.html", *RECORD_FILES, "sources.toml"}


def read_records(folder: Path) -> dict[str, dict]:
    """The licence entries of one folder by file name, from its record files."""
    found: dict[str, dict] = {}
    for record in RECORD_FILES:
        path = folder / record
        if not path.is_file():
            continue
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        for key in ("asset", "file", "font"):
            for entry in data.get(key, []):
                name = entry.get("file") or entry.get("path")
                if name:
                    found[name] = entry
    return found


def status(entry: dict | None) -> tuple[str, str]:
    """A short text and a CSS class for one file's record."""
    if entry is None:
        return "no licence record", "bad"
    parts = [str(entry.get("licence", "recorded"))]
    likeness = entry.get("likeness")
    # A figgen rig is claude-drawn, but its full figure still waits for the owner's record.
    needs_owner = entry.get("licence") == "model-traced" or (
        entry.get("licence") == "claude-drawn" and entry.get("file") == "character_full.svg"
    )
    if likeness:
        parts.append(f"likeness signed by {likeness.get('checked_by', '?')}")
    elif needs_owner:
        parts.append("likeness not signed")
    if entry.get("video_use") is True:
        parts.append("video ok")
    css = "ok" if "not signed" not in " ".join(parts) else "warn"
    return ", ".join(parts), css


def atlas_summary(file: Path) -> str | None:
    """One line about a sprite atlas manifest (scripts/figgen), or None for any other JSON."""
    if file.suffix.lower() != ".json":
        return None
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("format") != "figgen-atlas":
        return None
    animations = ", ".join(
        f"{name} ({len(animation.get('frames', []))})"
        for name, animation in data.get("animations", {}).items()
    )
    frames = len(data.get("frames", {}))
    return f"atlas manifest: {frames} frames" + (
        f"; animations: {animations}" if animations else ""
    )


def section(folder: Path) -> str:
    records = read_records(folder)
    cards = []
    for file in sorted(folder.iterdir()):
        if not file.is_file() or file.name in SKIPPED:
            continue
        # A reference picture is input for the image tool and has no record of its own.
        text, css = (
            ("reference picture", "ref")
            if folder.name == "reference"
            else status(records.get(file.name))
        )
        summary = atlas_summary(file)
        if summary:  # data that sits beside a licensed atlas picture, so it needs no record
            text, css = summary, "data"
        picture = ""
        if file.suffix.lower() in PICTURES:
            picture = f'<img src="{html.escape(file.relative_to(ASSETS).as_posix())}" alt="">'
        cards.append(
            f'<figure class="{css}">{picture}<figcaption>{html.escape(file.name)}'
            f"<br><small>{html.escape(text)}</small></figcaption></figure>"
        )
    if not cards:
        return ""
    title = html.escape(folder.relative_to(ASSETS).as_posix())
    return f"<h2>{title}</h2><div class=grid>{''.join(cards)}</div>"


def build() -> str:
    folders = sorted({path.parent for path in ASSETS.rglob("*") if path.is_file()})
    body = "".join(section(folder) for folder in folders)
    style = (
        "body{font:14px sans-serif;margin:1rem}.grid{display:flex;flex-wrap:wrap;gap:8px}"
        "figure{margin:0;width:150px;border:2px solid #ccc;padding:4px;word-break:break-all}"
        "figure.ok{border-color:#2a8}figure.warn{border-color:#e90}"
        "figure.bad{border-color:#d33}figure.ref{border-color:#bbb}figure.data{border-color:#58c}"
        "img{width:100%;height:110px;object-fit:contain;background:#eee}"
    )
    return (
        f"<!doctype html><meta charset=utf-8><title>Shared assets</title><style>{style}</style>"
        f"<h1>Shared assets</h1><p>Green: licence record found. Orange: likeness "
        f"not signed. Red: no record. Grey: reference picture. Blue: an atlas manifest.</p>{body}"
    )


def main() -> None:
    OUTPUT.write_text(build(), encoding="utf-8")
    print(f"wrote {OUTPUT}")


if __name__ == "__main__":
    main()
