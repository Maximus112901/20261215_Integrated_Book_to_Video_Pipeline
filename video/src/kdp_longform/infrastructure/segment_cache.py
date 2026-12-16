"""Keeps rendered segment clips in `cache/segments/`, so an unchanged clip is not rendered again
(ADR 0026).

The rule is one-sided: a stale clip is worse than a slow render. The key therefore covers all
that a worker is given and all that it reads, and a value that cannot be described is an error
that makes the caller render.
"""

import dataclasses
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections.abc import Sequence
from enum import Enum
from importlib import metadata
from pathlib import Path, PurePath

import pack_contract

import kdp_longform
from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.episode_plan import SegmentSpec

KEY_VERSION = 1
# Fields of the renderer that cannot change a pixel: where temp files go, and how ffmpeg and
# HyperFrames are started. The tools themselves are in the toolchain part of the key.
NOT_IN_KEY = frozenset({"work_folder", "ffmpeg", "hyperframes", "font_folder"})
PACKAGES = ("pillow", "numpy", "pymupdf")


class Uncacheable(ValueError):
    pass


def file_digest(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def folder_digest(folder: Path) -> str:
    """Names and bytes of every file under `folder`, without Python's own caches."""
    total = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            total.update(f"{path.relative_to(folder).as_posix()}\0{file_digest(path)}\n".encode())
    return total.hexdigest()


class Fingerprint:
    """Turns a value into plain JSON data. Every string that names a file also carries the
    digest of that file, so changed art changes the key even when its path does not."""

    def __init__(self) -> None:
        self._files: dict[Path, str] = {}

    def describe(self, value: object, base: Path | None = None) -> object:
        if value is None or isinstance(value, bool):
            return value
        if isinstance(value, Enum):
            return [type(value).__qualname__, self.describe(value.value, base)]
        if isinstance(value, str):
            return self._text(value, base)
        if isinstance(value, int | float):
            return repr(value)
        if isinstance(value, PurePath):
            return self._text(str(value), base)
        if isinstance(value, bytes):
            return ["bytes", hashlib.sha256(value).hexdigest()]
        if isinstance(value, CharacterRig):
            base = Path(value.book_folder)  # the part paths of a rig start here
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            return [
                type(value).__qualname__,
                {
                    field.name: self.describe(getattr(value, field.name), base)
                    for field in dataclasses.fields(value)
                },
            ]
        if isinstance(value, dict):
            # Pairs in their own order: a composer may draw in that order.
            pairs = value.items()
            return [
                "dict",
                [[self.describe(name, base), self.describe(item, base)] for name, item in pairs],
            ]
        if isinstance(value, list | tuple):
            return [self.describe(item, base) for item in value]
        if isinstance(value, set | frozenset):
            return ["set", sorted(json.dumps(self.describe(item, base)) for item in value)]
        raise Uncacheable(f"cannot describe a {type(value).__name__}")

    def _text(self, value: str, base: Path | None) -> object:
        found = []
        if value and len(value) < 1024 and "\n" not in value:
            for path in (Path(value), base / value if base else None):
                digest = self._file(path) if path else None
                if digest:
                    found.append(digest)
        # A `Line` is a string with a speed and markers of its own (domain/narration.py).
        extra = getattr(value, "__dict__", None)
        if not found and not extra:
            return str(value)
        return ["str", str(value), found, self.describe(dict(extra), base) if extra else None]

    def _file(self, path: Path) -> str | None:
        try:
            if not path.is_file():
                return None
        except (OSError, ValueError):
            return None
        if path not in self._files:
            self._files[path] = file_digest(path)
        return self._files[path]


def _tool_output(command: list[str]) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=False)
    except OSError as error:
        raise Uncacheable(f"cannot run {command[0]}") from error
    if done.returncode != 0:
        raise Uncacheable(f"{command[0]} gave no version")
    return done.stdout


def _listing(folder: Path) -> str:
    """Name, size and time of every file: enough to see a changed install, without reading it."""
    total = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            state = path.stat()
            name = path.relative_to(folder).as_posix()
            total.update(f"{name}\0{state.st_size}\0{state.st_mtime_ns}\n".encode())
    return total.hexdigest()


def toolchain(
    hyperframes_homes: Sequence[Path], ffmpeg: str = "ffmpeg", node: str = "node"
) -> dict:
    """The code and the tools that turn a segment into pixels."""
    installs = []
    for home in sorted(set(hyperframes_homes)):
        modules = home / "node"
        installs.append(
            {
                "node_lock": _optional_digest(modules / "package-lock.json"),
                "gsap": _optional_digest(modules / "node_modules/gsap/dist/gsap.min.js"),
                "hyperframes": _listing(modules / "node_modules" / "hyperframes"),
                "chrome": _listing(home / "cache" / "chrome"),
            }
        )
    return {
        "renderer": folder_digest(Path(kdp_longform.__file__).parent),
        "contract": folder_digest(Path(pack_contract.__file__).parent),
        "python": sys.version,
        "packages": {name: metadata.version(name) for name in PACKAGES},
        "ffmpeg": _tool_output([ffmpeg, "-version"]),
        "node": _tool_output([node, "--version"]),
        "installs": installs,
    }


def _optional_digest(path: Path) -> str:
    return file_digest(path) if path.is_file() else ""


class SegmentCache:
    """Make one before a render and a new one after it. A key is stored only when both give the
    same one, so a file or a source line that changed during the render stores nothing."""

    def __init__(self, folder: Path, renderer: object, tools: dict, font_folder: Path) -> None:
        self.folder = folder
        fingerprint = self._fingerprint = Fingerprint()
        given = {
            field.name: getattr(renderer, field.name)
            for field in dataclasses.fields(renderer)
            if field.name not in NOT_IN_KEY
        }
        self._shared = [
            KEY_VERSION,
            tools,
            folder_digest(font_folder),
            type(renderer).__qualname__,
            fingerprint.describe(given),
        ]

    def key(self, segment: SegmentSpec) -> str:
        # The index only names the temp file: a clip that moved in the episode is the same clip.
        parts = [self._shared, self._fingerprint.describe(dataclasses.replace(segment, index=0))]
        return hashlib.sha256(json.dumps(parts).encode("utf-8")).hexdigest()

    def keys(self, segments: Sequence[SegmentSpec]) -> list[str]:
        return [self.key(segment) for segment in segments]

    def fetch(self, key: str, target: Path) -> bool:
        """Copy the clip to `target`. False for a missing, partial or damaged entry."""
        clip, record = self.folder / f"{key}.mp4", self.folder / f"{key}.sha256"
        try:
            expected = record.read_text(encoding="ascii")
            shutil.copyfile(clip, target)
        except (OSError, UnicodeDecodeError):
            return False
        if file_digest(target) != expected:
            target.unlink()
            return False
        return True

    def store(self, key: str, clip: Path) -> None:
        """A cache that cannot be written makes the next render slow, not wrong."""
        temporary = self.folder / f"{key}.{os.getpid()}.tmp"
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            digest = file_digest(clip)
            shutil.copyfile(clip, temporary)
            os.replace(temporary, self.folder / f"{key}.mp4")
            temporary.write_text(digest, encoding="ascii")
            os.replace(temporary, self.folder / f"{key}.sha256")
        except OSError as error:
            temporary.unlink(missing_ok=True)
            print(f"warning: could not keep a clip in the cache: {error}")
