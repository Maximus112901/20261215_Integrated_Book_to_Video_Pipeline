"""Audio and model files behind the licence gate: a file with no entry in its folder's
`LICENCES.toml` is refused (CLAUDE.md, licence gate)."""

import tomllib
from pathlib import Path

REQUIRED_KEYS = ("path", "licence", "source", "commercial_use", "accessed")


class AssetLicenceError(ValueError):
    pass


class LicensedFolder:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        record = folder / "LICENCES.toml"
        try:
            with record.open("rb") as handle:
                entries = tomllib.load(handle).get("file", [])
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise AssetLicenceError(f"cannot read {record}: {error}") from error
        self._entries: dict[str, dict] = {}
        for entry in entries:
            missing = [key for key in REQUIRED_KEYS if key not in entry]
            if missing:
                raise AssetLicenceError(f"{record}: entry {entry.get('path')!r} lacks {missing}")
            if entry["commercial_use"] is not True:
                raise AssetLicenceError(
                    f"{record}: {entry['path']} is not cleared for commercial use"
                )
            self._entries[entry["path"]] = entry

    def path(self, name: str) -> Path:
        if name not in self._entries:
            raise AssetLicenceError(f"{name} has no entry in {self.folder / 'LICENCES.toml'}")
        path = self.folder / name
        if not path.is_file():
            raise AssetLicenceError(f"{path} is listed but missing")
        return path

    def attribution(self, name: str) -> str:
        """The credit text of a file's entry, "" if it has none."""
        self.path(name)
        return str(self._entries[name].get("attribution", ""))
