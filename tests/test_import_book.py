import hashlib
import json
import shutil
from pathlib import Path

import pytest

from kdp_longform.adapters.filesystem_book import FilesystemBookStore, FilesystemPackSource
from kdp_longform.application.import_book import import_book
from kdp_longform.domain.errors import PackError
from kdp_longform.main import main

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "pack"
SIZES = {12, 13, 15, 17}


@pytest.fixture
def pack_dir(tmp_path):
    # The factory layout: the pack sits in out/<slug>/, asset paths start at the factory root.
    factory = tmp_path / "kdp"
    target = factory / "out" / "synthetic-demo"
    target.mkdir(parents=True)
    shutil.copy(FIXTURE_DIR / "video_pack.json", target)
    shutil.copytree(FIXTURE_DIR / "assets", factory / "assets")
    return target


def asset_file(pack_dir, name):
    return pack_dir.parents[1] / "assets" / name


def run_import(pack_dir, books, *, replace=False):
    return import_book(
        FilesystemPackSource(pack_dir / "video_pack.json"),
        FilesystemBookStore(books),
        video_grid_sizes=SIZES,
        replace=replace,
    )


def edit_pack(pack_dir, change):
    path = pack_dir / "video_pack.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def test_import_copies_pack_assets_and_licence(pack_dir, tmp_path):
    books = tmp_path / "input" / "books"
    result = run_import(pack_dir, books)
    assert result.files == (
        "assets/LICENCES.toml",
        "assets/cover.txt",
        "assets/cover_pdf.txt",
        "video_pack.json",
    )
    stored = books / "synthetic-demo"
    assert (stored / "video_pack.json").read_bytes() == (pack_dir / "video_pack.json").read_bytes()
    assert not list(books.glob(".staging-*"))


def test_cover_without_a_licence_is_copied_and_hash_checked(pack_dir, tmp_path):
    def unlicensed_cover_only(data):
        del data["assets"]["cover_art"]
        data["assets"]["cover_pdf"]["licence"] = None

    edit_pack(pack_dir, unlicensed_cover_only)
    books = tmp_path / "books"
    # The licence file still sits in the factory folder, and no asset names it now.
    assert run_import(pack_dir, books).files == ("assets/cover_pdf.txt", "video_pack.json")
    asset_file(pack_dir, "cover_pdf.txt").write_bytes(b"changed")
    with pytest.raises(PackError, match="sha256"):
        run_import(pack_dir, books, replace=True)


def add_rig(pack_dir):
    """Add a two-part character to the pack, with real files and hashes in the factory folder."""
    rig = pack_dir.parents[1] / "assets" / "rigs" / "tester"
    rig.mkdir(parents=True)
    (rig / "LICENCES.toml").write_text("# rig licence", encoding="utf-8")
    entries = {}
    for name in ("character_full", "torso", "head"):
        data = f"<svg>{name}</svg>".encode()
        (rig / f"{name}.svg").write_bytes(data)
        entries[name] = {
            "path": f"assets/rigs/tester/{name}.svg",
            "sha256": hashlib.sha256(data).hexdigest(),
            "licence": "assets/rigs/tester/LICENCES.toml",
        }

    def part(name, parent, z):
        return {"part": name, "parent": parent, "pivot": [1, 2], "z": z, "rest": True, "swap": None}

    def add(data):
        data["assets"]["characters"] = [
            {
                "id": "tester",
                "name": "Tester",
                "name_source": "owner",
                "viewbox": [0, 0, 100, 200],
                "full": entries["character_full"],
                "parts": [
                    {**part("torso", None, 1), **entries["torso"]},
                    {**part("head", "torso", 2), **entries["head"]},
                ],
            }
        ]

    edit_pack(pack_dir, add)
    return rig


def test_import_copies_character_files_and_their_licence(pack_dir, tmp_path):
    add_rig(pack_dir)
    books = tmp_path / "books"
    result = run_import(pack_dir, books)
    rig_files = [name for name in result.files if name.startswith("assets/rigs/tester/")]
    assert rig_files == [
        "assets/rigs/tester/LICENCES.toml",
        "assets/rigs/tester/character_full.svg",
        "assets/rigs/tester/head.svg",
        "assets/rigs/tester/torso.svg",
    ]
    assert (books / "synthetic-demo" / "assets/rigs/tester/head.svg").read_bytes() == (
        b"<svg>head</svg>"
    )


@pytest.mark.parametrize("name", ["torso", "character_full"])
def test_character_file_with_wrong_hash_is_rejected(pack_dir, tmp_path, name):
    rig = add_rig(pack_dir)
    (rig / f"{name}.svg").write_bytes(b"changed")
    books = tmp_path / "books"
    with pytest.raises(PackError, match="characters.*sha256"):
        run_import(pack_dir, books)
    assert not books.exists() or not any(books.iterdir())


def test_missing_character_file_or_licence_is_rejected(pack_dir, tmp_path):
    rig = add_rig(pack_dir)
    (rig / "head.svg").unlink()
    with pytest.raises(PackError, match="file not found"):
        run_import(pack_dir, tmp_path / "books")
    (rig / "head.svg").write_bytes(b"<svg>head</svg>")
    (rig / "LICENCES.toml").unlink()
    with pytest.raises(PackError, match="file not found"):
        run_import(pack_dir, tmp_path / "books")


def test_import_never_writes_into_the_source_folder(pack_dir, tmp_path):
    factory = pack_dir.parents[1]
    before = sorted(path.name for path in factory.rglob("*"))
    run_import(pack_dir, tmp_path / "books")
    assert sorted(path.name for path in factory.rglob("*")) == before


def test_hash_mismatch_leaves_no_book(pack_dir, tmp_path):
    asset_file(pack_dir, "cover.txt").write_bytes(b"changed")
    books = tmp_path / "books"
    with pytest.raises(PackError, match="sha256"):
        run_import(pack_dir, books)
    assert not books.exists() or not any(books.iterdir())


def test_missing_asset_is_rejected(pack_dir, tmp_path):
    asset_file(pack_dir, "cover.txt").unlink()
    with pytest.raises(PackError, match="file not found"):
        run_import(pack_dir, tmp_path / "books")


def test_asset_outside_the_factory_root_is_not_read(pack_dir, tmp_path):
    outside = pack_dir.parents[1].parent / "secret.txt"
    outside.write_bytes(b"secret")
    source = FilesystemPackSource(pack_dir / "video_pack.json")
    with pytest.raises(FileNotFoundError):
        source.read_asset("../secret.txt")  # one level above the factory root


def test_asset_may_not_take_the_pack_file_name(pack_dir, tmp_path):
    edit_pack(pack_dir, lambda data: data["assets"]["cover_art"].update(licence="video_pack.json"))
    with pytest.raises(PackError, match="must not use the name"):
        run_import(pack_dir, tmp_path / "books")


def test_second_import_needs_force(pack_dir, tmp_path):
    books = tmp_path / "books"
    run_import(pack_dir, books)
    with pytest.raises(PackError, match="--force"):
        run_import(pack_dir, books)
    (pack_dir / "stale.txt").write_text("x")
    assert run_import(pack_dir, books, replace=True).book.slug == "synthetic-demo"


def test_failed_forced_import_keeps_the_old_book(pack_dir, tmp_path):
    books = tmp_path / "books"
    run_import(pack_dir, books)
    edit_pack(pack_dir, lambda data: data["book"].update(title="Changed"))
    asset_file(pack_dir, "cover.txt").write_bytes(b"changed")
    with pytest.raises(PackError):
        run_import(pack_dir, books, replace=True)
    assert "Synthetic Demo Book" in (books / "synthetic-demo" / "video_pack.json").read_text()


def test_cli_check_and_import(pack_dir, tmp_path, capsys):
    root = tmp_path / "repo"
    (root / "config").mkdir(parents=True)
    shutil.copy(Path(__file__).parents[1] / "config" / "video.toml", root / "config")
    pack = str(pack_dir / "video_pack.json")
    assert main(["--root", str(root), "check-pack", pack]) == 0
    assert "2 puzzles" in capsys.readouterr().out
    assert main(["--root", str(root), "import-book", pack]) == 0
    assert (root / "input" / "books" / "synthetic-demo" / "video_pack.json").is_file()
    assert main(["--root", str(root), "import-book", pack]) == 1
    assert "already imported" in capsys.readouterr().err


def test_cli_reports_bad_pack_and_missing_file(pack_dir, tmp_path, capsys):
    root = Path(__file__).parents[1]
    pack = pack_dir / "video_pack.json"
    pack.write_text("{", encoding="utf-8")
    assert main(["--root", str(root), "check-pack", str(pack)]) == 1
    assert "invalid JSON" in capsys.readouterr().err
    assert main(["--root", str(root), "check-pack", str(tmp_path / "missing.json")]) == 1
    pack.write_bytes(b"\xff\xfe")
    assert main(["--root", str(root), "check-pack", str(pack)]) == 1
    assert "UTF-8" in capsys.readouterr().err
