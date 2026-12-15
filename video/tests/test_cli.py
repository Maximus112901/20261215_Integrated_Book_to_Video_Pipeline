import shutil
from pathlib import Path

import pytest
from pack_fixtures import PACKS

from kdp_longform import __version__
from kdp_longform.main import main

ROOT = Path(__file__).resolve().parents[1]


def test_version_prints_and_exits_cleanly(capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])
    assert exit_info.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_unknown_argument_is_rejected():
    with pytest.raises(SystemExit) as exit_info:
        main(["--no-such-option"])
    assert exit_info.value.code == 2


def test_still_draws_a_case_round_and_the_quiz_round_on_request(tmp_path, font_folder, capsys):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copytree(font_folder, tmp_path.parent / "assets" / "fonts")
    book = tmp_path / "input" / "books" / "synthetic-case"
    book.mkdir(parents=True)
    shutil.copy(PACKS / "story_v2.video_pack.json", book / "video_pack.json")
    still = ["--root", str(tmp_path), "still", "--no-art", "--book", "synthetic-case"]
    still += ["--puzzle", "1"]
    assert main(still) == 0
    assert "8 targets, round 94.0 s" in capsys.readouterr().out
    assert main([*still, "--targets", "3"]) == 0
    assert "3 targets" in capsys.readouterr().out
    assert main([*still, "--grid-id", "p1-none"]) == 1
