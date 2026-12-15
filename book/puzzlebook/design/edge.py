"""Prints a local HTML file to PDF, or to a PNG, with Microsoft Edge's command line (ADR 0015).

No official page documents these flags (ADR 0015, "Sources and gaps"), so the behaviour here rests
on a spike and on the tests in tests/test_design_cover.py, which run against a real Edge.
"""

import re
import subprocess
import tempfile
from pathlib import Path

from puzzlebook.config import Config

EDGE_PATHS = (
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
)
PRINT_TIMEOUT_SECONDS = 90
# Every host name resolves to "not found", so a template cannot make a network request.
BLOCK_NETWORK = "--host-resolver-rules=MAP * ~NOTFOUND"


class EdgeError(RuntimeError):
    pass


def find_edge(config: Config) -> Path:
    configured = config.design.browser_path.strip()
    candidates = (Path(configured),) if configured else EDGE_PATHS
    for path in candidates:
        if path.is_file():
            return path
    where = f"[design] browser_path = {configured!r}" if configured else "Edge's usual folders"
    raise EdgeError(
        f"Microsoft Edge was not found at {where}. Install Edge, or set [design] browser_path "
        "in config.toml to the full path of msedge.exe."
    )


def edge_version(executable: Path) -> str:
    """The version, read from the sibling folder Edge installs under (msedge --version prints
    nothing useful on Windows)."""
    versions = [
        folder.name
        for folder in executable.parent.iterdir()
        if folder.is_dir() and re.fullmatch(r"\d+\.\d+\.\d+\.\d+", folder.name)
    ]
    return (
        max(versions, key=lambda name: tuple(map(int, name.split(".")))) if versions else "unknown"
    )


def _run_edge(executable: Path, html_path: Path, flags: list[str], output: Path, what: str) -> None:
    # A fresh profile folder, so a running Edge window cannot take over the call.
    with tempfile.TemporaryDirectory(
        prefix="puzzlebook-edge-", ignore_cleanup_errors=True
    ) as profile:
        command = [
            str(executable),
            "--headless=new",
            # Without this the started process can hand over to a second one and return before
            # the file is written (seen on Edge 158, 2026-11-27).
            "--edge-skip-compat-layer-relaunch",
            "--disable-gpu",
            BLOCK_NETWORK,
            f"--user-data-dir={profile}",
            *flags,
            html_path.as_uri(),
        ]
        try:
            subprocess.run(command, capture_output=True, timeout=PRINT_TIMEOUT_SECONDS, check=False)
        except subprocess.TimeoutExpired as error:
            raise EdgeError(
                f"Edge did not finish within {PRINT_TIMEOUT_SECONDS} seconds"
            ) from error
    if not output.is_file() or output.stat().st_size == 0:
        raise EdgeError(f"Edge wrote no {what}. Close other Edge windows and try again.")


def print_to_pdf(executable: Path, html_path: Path, pdf_path: Path) -> None:
    """Edge writes the page size from the HTML's @page rule; the caller checks and crops it."""
    flags = ["--no-pdf-header-footer", f"--print-to-pdf={pdf_path}"]
    _run_edge(executable, html_path, flags, pdf_path, "PDF")


def screenshot(
    executable: Path, html_path: Path, png_path: Path, width_px: int, height_px: int
) -> None:
    """A PNG of the page's first width_px by height_px pixels (trial in ADR 0028).

    The colour profile and scale are forced, so the pixels do not depend on the screen.
    """
    flags = [
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        "--force-color-profile=srgb",
        f"--window-size={width_px},{height_px}",
        f"--screenshot={png_path}",
    ]
    _run_edge(executable, html_path, flags, png_path, "picture")
