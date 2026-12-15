"""The art licence gate (ADR 0010). It reads the factory's `LICENCES.toml` (`[[asset]]`).

A file is cleared only if the record names it, says `commercial_use = true`, has no likeness
result other than `unlike`, and the file's bytes match the hash in the pack. The existing
`LicensedFolder` is not used: its keys differ from the factory format.
"""

import hashlib
import tomllib
from pathlib import Path, PurePosixPath

from pack_contract.book import AssetRef
from pack_contract.character import Character

from kdp_longform.infrastructure.licensed_files import AssetLicenceError


class ArtLicenceError(AssetLicenceError):
    pass


def _moved(path: str) -> str:
    """The owner's file names a picture by its old path `designs/<slug>/...`. The picture moved
    unchanged to `assets/books/<slug>/...` (ADR 0008), and its hash still has to match."""
    return "assets/books/" + path.removeprefix("designs/") if path.startswith("designs/") else path


def load_art_approvals(path: Path) -> frozenset[tuple[str, str]]:
    """The owner's own approvals of case pictures whose record has no `video_use` field, as
    (pack path, sha256). A changed picture is a new file, and the approval does not cover it."""
    if not path.is_file():
        return frozenset()
    try:
        with path.open("rb") as handle:
            entries = tomllib.load(handle).get("approval", [])
        return frozenset((_moved(entry["path"]), entry["sha256"]) for entry in entries)
    except (OSError, tomllib.TOMLDecodeError, KeyError, TypeError) as error:
        raise ArtLicenceError(f"cannot read {path}: {error}") from error


class ArtLicences:
    """Checks the assets of one imported book. `book_folder` is `input/books/<slug>/`."""

    def __init__(
        self, book_folder: Path, approvals: frozenset[tuple[str, str]] = frozenset()
    ) -> None:
        self._folder = book_folder
        self._approvals = approvals
        self._records: dict[str, list[dict]] = {}

    def check_case_video(self, asset: AssetRef) -> Path:
        """A case picture of a format 4 pack: cleared, and cleared for video by the factory's
        record or by the owner's approval of exactly these bytes (ADR 0018)."""
        path = self.check(asset)
        entry = self._entry(asset) or {}
        # `video_use = false` is a refusal. Only a missing field may be approved by the owner.
        if "video_use" not in entry and (asset.path, asset.sha256) in self._approvals:
            return path
        self._check_video_use(asset)
        return path

    def check_pack_video(self, asset: AssetRef) -> Path:
        """A case picture of a format 5 pack: cleared, and cleared for video by the pack's own
        `video_use` (ADR 0019). A `video_use = false` in the record still refuses."""
        if asset.video_use is not True:
            raise ArtLicenceError(f"{asset.path}: the pack does not clear it for video use")
        path = self.check(asset)
        if (self._entry(asset) or {}).get("video_use", True) is not True:
            raise ArtLicenceError(f"{asset.path} is not cleared for video use")
        return path

    def check_rendered(self, asset: AssetRef) -> Path:
        """The factory's PNG of a picture. It has no licence entry of its own, so the caller must
        clear its source picture first. Only the bytes are checked here (ADR 0019)."""
        return self._file(asset)

    def check(self, asset: AssetRef) -> Path:
        """The path of a cleared file. Raises `ArtLicenceError` and names the reason."""
        if asset.licence_path is None:
            raise ArtLicenceError(f"{asset.path} ({asset.role}) has no licence record in the pack")
        path = self._file(asset)
        entry = self._entry(asset)
        if entry is None:
            raise ArtLicenceError(
                f"{asset.path} has no entry in {asset.licence_path}: the art is not cleared"
            )
        self._check_entry(asset, entry)
        return path

    def check_cover(self, cover: AssetRef, cover_art: AssetRef | None) -> Path:
        """The path of a cleared cover PDF.

        The factory's record for a cover lists the art printed on it, not the PDF. When the
        record has no entry for the PDF, the cover is cleared by a valid entry for `cover_art`
        in the same record. The PDF's own bytes are still checked against the pack hash.
        """
        if cover.licence_path is None:
            raise ArtLicenceError("cover_pdf.licence is null: the cover has no licence record")
        path = self._file(cover)
        own = self._entry(cover)
        if own is not None:
            self._check_entry(cover, own)
            return path
        if cover_art is None or cover_art.licence_path != cover.licence_path:
            raise ArtLicenceError(
                f"{cover.path} has no entry in {cover.licence_path}, and the pack names no "
                "cover art in that record"
            )
        self.check(cover_art)
        return path

    def check_character(self, character: Character) -> dict[str, Path]:
        """Cleared paths of every part of a rig, by part name. The first fault stops the render.

        A rig is drawn in video, so each entry must also say `video_use = true`. The assembled
        `character_full.svg` must carry the owner's likeness record with result `unlike`: an
        agent never writes that record (ADR 0011). A suspect has no file of its own, so each of
        its parts must point at such a record with `likeness_of` (ADR 0018).
        """
        if not character.full_path:
            return self._check_kit_parts(character)
        full = AssetRef(
            f"character:{character.character_id}:full",
            character.full_path,
            character.full_sha256,
            character.full_licence_path,
        )
        self.check(full)
        self._check_video_use(full)
        likeness = (self._entry(full) or {}).get("likeness")
        if not isinstance(likeness, dict):
            raise ArtLicenceError(
                f"{character.full_path} has no likeness record: only the owner adds it"
            )
        cleared: dict[str, Path] = {}
        for part in character.parts:
            asset = AssetRef(
                f"character:{character.character_id}:{part.name}",
                part.path,
                part.sha256,
                part.licence_path,
            )
            cleared[part.name] = self.check(asset)
            self._check_video_use(asset)
        return cleared

    def _check_kit_parts(self, character: Character) -> dict[str, Path]:
        cleared: dict[str, Path] = {}
        for part in character.parts:
            asset = AssetRef(
                f"character:{character.character_id}:{part.name}",
                part.path,
                part.sha256,
                part.licence_path,
            )
            cleared[part.name] = self.check(asset)
            self._check_video_use(asset)
            named = (self._entry(asset) or {}).get("likeness_of")
            likeness = next(
                (
                    entry.get("likeness")
                    for entry in self._load(part.licence_path)
                    if entry.get("file") == named
                ),
                None,
            )
            if (
                not isinstance(likeness, dict)
                or likeness.get("result") != "unlike"
                or likeness.get("checked_by") != "owner"
            ):
                raise ArtLicenceError(
                    f"{part.path} points at no likeness record of the owner with result 'unlike'"
                )
        return cleared

    def _check_video_use(self, asset: AssetRef) -> None:
        entry = self._entry(asset)
        if entry is None or entry.get("video_use") is not True:
            raise ArtLicenceError(f"{asset.path} is not cleared for video use")

    def _file(self, asset: AssetRef) -> Path:
        path = self._folder / asset.path
        if not path.is_file():
            raise ArtLicenceError(f"{path} is listed in the pack but missing")
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != asset.sha256:
            raise ArtLicenceError(
                f"{asset.path} does not match the sha256 in the pack (file {actual[:12]}..., "
                f"pack {asset.sha256[:12]}...)"
            )
        return path

    def _entry(self, asset: AssetRef) -> dict | None:
        assert asset.licence_path is not None
        record_folder = PurePosixPath(asset.licence_path).parent
        asset_path = PurePosixPath(asset.path)
        # An entry names its file relative to its own record, so a file outside has no entry.
        if not asset_path.is_relative_to(record_folder):
            return None
        wanted = asset_path.relative_to(record_folder).as_posix()
        for entry in self._load(asset.licence_path):
            if entry.get("file") == wanted:
                return entry
        return None

    def _load(self, licence_path: str) -> list[dict]:
        if licence_path not in self._records:
            record = self._folder / licence_path
            try:
                with record.open("rb") as handle:
                    entries = tomllib.load(handle).get("asset", [])
            except (OSError, tomllib.TOMLDecodeError) as error:
                raise ArtLicenceError(f"cannot read {record}: {error}") from error
            self._records[licence_path] = [item for item in entries if isinstance(item, dict)]
        return self._records[licence_path]

    @staticmethod
    def _check_entry(asset: AssetRef, entry: dict) -> None:
        if entry.get("commercial_use") is not True:
            raise ArtLicenceError(f"{asset.path} is not cleared for commercial use")
        likeness = entry.get("likeness")
        if likeness is not None:
            result = likeness.get("result") if isinstance(likeness, dict) else None
            if result != "unlike":
                raise ArtLicenceError(
                    f"{asset.path} has likeness result {result!r}, and only 'unlike' is cleared"
                )
