"""Where the shared assets are (ADR 0008).

The video folder sits inside the repository and `assets/` sits beside it. The render reads fonts,
audio and book art there, and never writes it. Tests give a scratch video folder, so the assets
of a test live in that folder's parent.
"""

from pathlib import Path


def project_root(root: Path) -> Path:
    """The repository root, which the pack's asset paths are relative to."""
    return root.parent


def assets_dir(root: Path) -> Path:
    return project_root(root) / "assets"


def fonts_dir(root: Path) -> Path:
    return assets_dir(root) / "fonts"


def audio_dir(root: Path) -> Path:
    return assets_dir(root) / "audio"
