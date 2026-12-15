"""The `preview` command: scratch exports that change nothing in the project but previews/."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from test_interior_art import PACK, _case_art, _opt_in, _pack_art
from test_narrative_pages import _save_narrative_book
from test_story_pages import CONFIG, RULES

from puzzlebook import cli, preview
from puzzlebook.design import interior_art
from puzzlebook.listing import ListingInputs
from puzzlebook.preview import CoverFlags, preview_book

# The fixture's lists share words more often than the repeat cap allows.
RELAXED = CONFIG.model_copy(update={"content": RULES})
REPORTLAB = CoverFlags("reportlab", "band", "navy")
INPUTS = ListingInputs("Cruise", ["Mystery", "Ship"], [])


@pytest.fixture
def project(tmp_path, monkeypatch) -> tuple[Path, Path]:
    """A project root with installed pack art, and its book database."""
    root = tmp_path / "project"
    root.mkdir()
    _pack_art(tmp_path / "art", ("rope", "tool", "trophy"))
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "art")
    return root, _save_narrative_book(root)


def _files(folder: Path) -> dict[str, bytes]:
    return {str(path): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def _record(folder: Path) -> dict:
    return json.loads((folder / "book.json").read_text(encoding="utf-8"))


def test_preview_exports_with_and_without_art_and_leaves_the_project_alone(tmp_path, project):
    root, database = project
    before = _files(root)
    target = tmp_path / "preview"

    result = preview_book(RELAXED, database, root, "cruise", target, REPORTLAB, INPUTS)

    assert _files(root) == before  # the database too; no opt-in file, no out/
    assert _record(result.noart)["interior_art"] is None
    assert _record(result.art)["interior_art"]["pack"] == PACK
    assert "images: No" in (result.noart / "disclosure.md").read_text(encoding="utf-8")
    assert result.disclosure["images"].ai_generated
    assert (result.noart / "interior.pdf").read_bytes() != (
        result.art / "interior.pdf"
    ).read_bytes()
    assert (target / "preview.db").is_file()


def test_pack_art_replaces_the_installed_art_and_a_book_without_art_gets_one_export(
    tmp_path, monkeypatch, project
):
    root, database = project
    candidates = tmp_path / "candidates"
    _pack_art(candidates, ("rope",))
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "no-art")

    plain = preview_book(RELAXED, database, root, "cruise", tmp_path / "one", REPORTLAB, INPUTS)
    tried = preview_book(
        RELAXED, database, root, "cruise", tmp_path / "two", REPORTLAB, INPUTS, candidates
    )

    assert plain.art is None and not plain.interior_art.props
    assert tried.art and list(tried.interior_art.props) == ["rope"]
    with pytest.raises(ValueError, match="--pack-art"):
        preview_book(
            RELAXED, database, root, "cruise", tmp_path / "three", REPORTLAB, INPUTS, tmp_path
        )


def test_a_book_with_only_case_pictures_gets_both_exports(tmp_path, monkeypatch, project):
    root, database = project
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "no-art")
    _case_art(_opt_in(root), (1, 2))

    result = preview_book(
        RELAXED, database, root, "cruise", tmp_path / "preview", REPORTLAB, INPUTS
    )

    assert result.art and list(result.interior_art.cases) == [1, 2]
    assert _record(result.noart)["interior_art"] is None


def test_candidate_case_art_replaces_the_books_folder_without_installing(
    tmp_path, monkeypatch, project
):
    root, database = project
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "no-art")
    _case_art(_opt_in(root), (1, 2))
    candidates = tmp_path / "candidates"
    candidates.mkdir()
    (candidates / "LICENCES.toml").write_text("", encoding="utf-8")
    _case_art(candidates, (2,))
    before = _files(root), _files(candidates)

    def run(target: str, folder: Path):
        return preview_book(
            RELAXED, database, root, "cruise", tmp_path / target, REPORTLAB, INPUTS, case_art=folder
        )

    result = run("preview", candidates)

    assert list(result.interior_art.cases) == [2] and result.art
    assert (_files(root), _files(candidates)) == before
    with pytest.raises(ValueError, match="needs a LICENCES.toml"):
        run("refused", tmp_path / "missing")
    assert not (tmp_path / "refused").exists()


def test_the_listing_and_the_design_folder_follow_the_last_export(tmp_path, monkeypatch, project):
    root, database = project
    folder = root.parent / "assets" / "books" / "shared-look"
    folder.mkdir(parents=True)
    (folder / "design.toml").write_text('template = "pop"\npalette = "navy"\n', encoding="utf-8")
    last = root / "out" / "cruise"
    last.mkdir(parents=True)
    (last / "book.json").write_text(
        json.dumps(
            {
                "cover": {"design": "shared-look"},
                "listing_inputs": {"keyword": "Old", "related": ["A", "B"], "backend": []},
            }
        ),
        encoding="utf-8",
    )
    seen = []

    def fake_export(*args, **kwargs):
        seen.append(args)
        raise ValueError("stop")  # the Edge build itself is covered by the cover tests

    monkeypatch.setattr(preview, "export_book", fake_export)
    with pytest.raises(ValueError, match="stop"):
        preview_book(RELAXED, database, root, "cruise", tmp_path / "preview", CoverFlags())

    cover, inputs = seen[0][7], seen[0][8]
    assert cover.design.folder == folder and inputs.keyword == "Old"


def test_a_preview_may_go_under_previews_and_goes_there_by_default(project):
    root, database = project
    before = _files(root)
    named = root / "previews" / "mine"

    def run(target, second):
        moment = datetime(2026, 11, 28, 9, 30, second, tzinfo=UTC)
        return preview_book(
            RELAXED, database, root, "cruise", target, REPORTLAB, INPUTS, now=moment
        )

    chosen, first, again = run(named, 0), run(None, 1), run(None, 2)

    assert chosen.folder == named and (named / "preview.db").is_file()
    assert first.folder == root / "previews" / "cruise" / "20261128-093001"
    assert again.folder != first.folder and (again.noart / "interior.pdf").is_file()
    after = _files(root)
    assert {path: after[path] for path in before} == before
    assert all((root / "previews") in Path(path).parents for path in set(after) - set(before))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"target": "project/preview"}, "outside the project"),
        ({"target": "project/assets/books/preview"}, "outside the project"),
        ({"target": "project/out/cruise"}, "outside the project"),
        ({"target": "project/previews"}, "outside the project"),
        ({"target": "project/previews/../out/cruise"}, "outside the project"),
        ({"target": "used"}, "not empty"),
        ({"slug": "nobody"}, "No book with slug"),
        ({"inputs": None}, "give --keyword and --related"),
        ({"database": "missing.db"}, "No database"),
    ],
)
def test_a_refused_preview_writes_nothing(tmp_path, project, change, message):
    root, database = project
    (tmp_path / "used").mkdir()
    (tmp_path / "used" / "keep.txt").write_text("mine", encoding="utf-8")
    if "database" in change:
        database = tmp_path / change["database"]
    before = _files(tmp_path)

    with pytest.raises(ValueError, match=message):
        preview_book(
            RELAXED,
            database,
            root,
            change.get("slug", "cruise"),
            tmp_path / change.get("target", "preview"),
            REPORTLAB,
            change.get("inputs", INPUTS),
        )

    assert _files(tmp_path) == before


def test_the_command_runs_without_opening_the_book_database(tmp_path, monkeypatch, project, capsys):
    root, database = project
    _opt_in(root)  # a book's own opt-in is what the art export copies
    monkeypatch.setattr(cli, "DEFAULT_CONFIG_PATH", root / "config.toml")
    monkeypatch.setattr(cli, "load_config", lambda: RELAXED)
    before = _files(root)
    command = [
        "--db", str(database), "preview", "--book", "cruise", "--to", str(tmp_path / "preview"),
        "--renderer", "reportlab", "--template", "band", "--keyword", "Cruise",
    ]  # fmt: skip

    assert cli.main(command) == 1
    assert "--keyword and --related" in capsys.readouterr().err
    assert cli.main([*command, "--related", "Mystery", "--related", "Ship"]) == 0

    output = capsys.readouterr().out
    assert "with interior art" in output and "Images disclosure: YES" in output
    assert _files(root) == before
