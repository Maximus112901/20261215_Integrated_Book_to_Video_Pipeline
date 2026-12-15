"""File system implementations of the import ports. Only this module writes under `input/books/`."""

import re
import shutil
from pathlib import Path

from pack_contract.book import is_valid_slug
from pack_contract.book_files import CASE_FOLDER, INDEX_NAME, PACK_FILE_NAME

CASE_PACK_NAME = re.compile(r"case-\d{3}\.json")
COLD_OPEN_SHEET_NAME = re.compile(r"case-\d{3}-cold-open\.md")  # the factory's ADR 0043


def read_pack_files(pack_path: Path) -> dict[str, bytes]:
    """One pack file, or the factory's folder of case packs, as `book_files` names them."""
    if not pack_path.is_dir():
        return {PACK_FILE_NAME: pack_path.read_bytes()}
    return {
        f"{CASE_FOLDER}/{path.name}": path.read_bytes()
        for path in sorted(pack_path.iterdir())
        if CASE_PACK_NAME.fullmatch(path.name) or path.name == INDEX_NAME
    }


class FilesystemPackSource:
    """Reads a pack file or a folder of case packs, and the assets they name. Never writes.

    Asset paths in the pack are relative to the factory project root, not to the pack file.
    The factory writes the pack, or the folder of case packs, into `book/out/<slug>/`, so the root
    is three folders above that (ADR 0008).
    """

    def __init__(self, pack_path: Path, factory_root: Path | None = None) -> None:
        self._pack_path = pack_path
        pack_folder = pack_path.resolve().parent
        if pack_folder.name == CASE_FOLDER and not pack_path.is_dir():
            raise FileNotFoundError(f"pass the folder {CASE_FOLDER}, not one case pack in it")
        if factory_root is None:
            if pack_folder.parent.name != "out":
                raise FileNotFoundError(
                    "cannot find the factory root: the pack is not in book/out/<slug>/. "
                    "Pass --factory-root."
                )
            factory_root = pack_folder.parent.parent.parent
        self._root = factory_root.resolve()

    def read_packs(self) -> dict[str, bytes]:
        return read_pack_files(self._pack_path)

    def read_fact_sheets(self) -> dict[str, bytes]:
        """The cold open fact sheets beside the case packs. A single pack file has none."""
        if not self._pack_path.is_dir():
            return {}
        return {
            f"{CASE_FOLDER}/{path.name}": path.read_bytes()
            for path in sorted(self._pack_path.iterdir())
            if COLD_OPEN_SHEET_NAME.fullmatch(path.name)
        }

    def read_asset(self, relative_path: str) -> bytes:
        target = (self._root / relative_path).resolve()
        # Resolving first also catches a symlink that points out of the factory root.
        if not target.is_relative_to(self._root) or not target.is_file():
            raise FileNotFoundError(relative_path)
        return target.read_bytes()


class FilesystemBookStore:
    def __init__(self, books_root: Path) -> None:
        self._root = books_root.resolve()

    def _folder(self, slug: str) -> Path:
        if not is_valid_slug(slug):
            raise ValueError(f"invalid slug {slug!r}")
        return self._root / slug

    def exists(self, slug: str) -> bool:
        return self._folder(slug).exists()

    def matches(self, slug: str, files: dict[str, bytes]) -> bool:
        """True when the stored book holds exactly these files with these bytes."""
        folder = self._folder(slug)
        if not folder.is_dir():
            return False
        stored = {
            path.relative_to(folder).as_posix(): path
            for path in folder.rglob("*")
            if path.is_file()
        }
        return stored.keys() == files.keys() and all(
            stored[name].read_bytes() == data for name, data in files.items()
        )

    def read_stored(self, slug: str, relative_path: str) -> bytes | None:
        """A file of the stored book, or None. Used to keep the copy of a held case."""
        target = (self._folder(slug) / relative_path).resolve()
        if not target.is_relative_to(self._root) or not target.is_file():
            return None
        return target.read_bytes()

    def commit(self, slug: str, files: dict[str, bytes], *, replace: bool) -> None:
        final = self._folder(slug)
        staging = self._root / f".staging-{slug}"
        shutil.rmtree(staging, ignore_errors=True)
        try:
            for relative_path, data in files.items():
                target = (staging / relative_path).resolve()
                if not target.is_relative_to(staging.resolve()):
                    raise ValueError(f"path leaves the book folder: {relative_path}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            if final.exists():
                if not replace:
                    raise FileExistsError(slug)
                shutil.rmtree(final)
            staging.rename(final)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
