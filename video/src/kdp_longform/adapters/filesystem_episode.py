"""Reads episode specs and keeps the approval record beside each one."""

from pathlib import Path


def read_spec(spec_path: Path) -> bytes:
    return spec_path.read_bytes()


def approval_path(spec_path: Path) -> Path:
    return spec_path.with_name(spec_path.stem + ".approval.json")


def read_approval(spec_path: Path) -> str | None:
    path = approval_path(spec_path)
    return path.read_text(encoding="utf-8") if path.is_file() else None


def write_approval(spec_path: Path, record_text: str) -> Path:
    path = approval_path(spec_path)
    path.write_text(record_text, encoding="utf-8")
    return path


def episode_folder(root: Path, slug: str) -> Path:
    return root / "input" / "episodes" / slug


def read_book_specs(root: Path, slug: str) -> list[str]:
    """The text of every episode spec of a book. The approval and packaging files are not specs."""
    folder = episode_folder(root, slug)
    if not folder.is_dir():
        return []
    skipped = (".approval.json", ".packaging.json")
    return [
        path.read_text(encoding="utf-8")
        for path in sorted(folder.glob("*.json"))
        if not path.name.endswith(skipped)
    ]


def next_episode_id(root: Path, slug: str, prefix: str = "quiz") -> str:
    folder = episode_folder(root, slug)
    taken = {path.stem for path in folder.glob(f"{prefix}-*.json")} if folder.is_dir() else set()
    number = 1
    while f"{prefix}-{number:03d}" in taken:
        number += 1
    return f"{prefix}-{number:03d}"


def write_new_spec(root: Path, slug: str, episode_id: str, text: str) -> Path:
    """Write a drafted spec. Never overwrites: the owner may have edited the earlier file."""
    folder = episode_folder(root, slug)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{episode_id}.json"
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return path
