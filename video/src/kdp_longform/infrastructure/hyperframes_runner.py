"""Runs the pinned HyperFrames command line for one character scene (ADR 0011, ADR 0007).

The app makes no network call (CLAUDE.md). Every opt-out is set, and Chrome comes from a folder
that a setup step filled. A missing tool is an error that names the setup step. Nothing is
downloaded during a render.
"""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Every switch the ADR 0007 trial found that stops telemetry, update checks and installs.
OPT_OUTS = {
    "HYPERFRAMES_NO_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
    "HYPERFRAMES_NO_UPDATE_CHECK": "1",
    "HYPERFRAMES_NO_AUTO_INSTALL": "1",
    "HYPERFRAMES_SKIP_SKILLS": "1",
    "HYPERFRAMES_NO_OPTIONAL_INSTALL": "1",
}


class HyperFramesError(RuntimeError):
    pass


@dataclass(frozen=True)
class HyperFramesRunner:
    """`home` holds `node/` (the pinned npm install), `cache/`, `config/` and `tmp/`."""

    home: Path
    workers: int
    node: str = "node"

    @property
    def cli(self) -> Path:
        return self.home / "node" / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"

    @property
    def gsap(self) -> Path:
        """`gsap.min.js` of the pinned install (ADR 0024). Pages load the copy in their folder."""
        return self.home / "node" / "node_modules" / "gsap" / "dist" / "gsap.min.js"

    def environment(self) -> dict[str, str]:
        env = dict(os.environ)
        env.update(OPT_OUTS)
        env["HYPERFRAMES_CONFIG_DIR"] = str(self.home / "config")
        env["HYPERFRAMES_CACHE_DIR"] = str(self.home / "cache")
        env["TEMP"] = env["TMP"] = str(self.home / "tmp")
        return env

    def command(
        self,
        project: Path,
        output: Path,
        variables: Path | None = None,
        fps: int | None = None,
    ) -> list[str]:
        """The character scenes pass neither option. The cold open (ADR 0023) passes both, and
        forces software drawing in Chrome, so a GPU on the machine cannot change a frame."""
        command = [
            self.node,
            str(self.cli),
            "render",
            str(project),
            "--workers",
            str(self.workers),
            "--output",
            str(output),
        ]
        if variables is not None:
            command += ["--variables-file", str(variables), "--strict-variables"]
        if fps is not None:
            command += ["--fps", str(fps), "--no-browser-gpu", "--quiet"]
        return command

    def has_chrome(self) -> bool:
        """The setup step's Chrome (a Windows .exe), or the browser that HyperFrames itself reads
        from PUPPETEER_EXECUTABLE_PATH. A cloud container has one preinstalled, and the render
        still downloads nothing."""
        if any((self.home / "cache" / "chrome").glob("chrome-headless-shell/*/*/*.exe")):
            return True
        configured = os.environ.get("PUPPETEER_EXECUTABLE_PATH")
        return bool(configured) and Path(configured).is_file()

    def check(self) -> None:
        """Fail with the setup step named, before any worker starts."""
        if not self.cli.is_file():
            raise HyperFramesError(
                f"HyperFrames is not installed: {self.cli} is missing. Run the setup step in "
                "docs/ARCHITECTURE.md (HyperFrames)."
            )
        if not self.has_chrome():
            raise HyperFramesError(
                f"no Chrome in {self.home / 'cache' / 'chrome'}: run the setup step in "
                "docs/ARCHITECTURE.md (HyperFrames). The render never downloads one."
            )
        if not self.gsap.is_file():
            raise HyperFramesError(
                f"GSAP is not installed: {self.gsap} is missing. Run the setup step in "
                "docs/ARCHITECTURE.md section 2.5 (HyperFrames setup)."
            )

    def render(
        self,
        project: Path,
        output: Path,
        variables: Path | None = None,
        fps: int | None = None,
    ) -> None:
        self.check()
        (self.home / "tmp").mkdir(parents=True, exist_ok=True)
        done = subprocess.run(
            self.command(project, output, variables, fps),
            env=self.environment(),
            capture_output=True,
            text=True,
            creationflags=NO_WINDOW,
            check=False,
        )
        if done.returncode != 0 or not output.is_file():
            raise HyperFramesError(f"HyperFrames failed: {(done.stdout + done.stderr)[-600:]}")
