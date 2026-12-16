"""The voice profile parser and the line ID (ADR 0025). A profile file is untrusted input."""

import copy
import hashlib
import unicodedata
from dataclasses import replace

import pytest

from kdp_longform.domain.line_id import line_id
from kdp_longform.domain.voice_profile import (
    VoiceProfileError,
    check_profile_files,
    parse_profile,
)
from kdp_longform.infrastructure.profile_files import (
    load_profile,
    profile_toml,
    write_profile,
)

GOOD = {
    "format_version": 1,
    "kind": "designed",
    "id": "warm-storyteller",
    "created": "2026-12-16",
    "design": {
        "model": "Qwen3-TTS-12Hz-1.7B-VoiceDesign",
        "prompt": "A calm, warm adult narrator.",
        "sample_line": "Good evening, detective.",
        "seed": 7,
        "language": "English",
    },
    "reference": {"sha256": "a" * 64, "seconds": 4.2, "sample_rate": 24000},
}


def changed(path: tuple, value):
    data = copy.deepcopy(GOOD)
    target = data
    for key in path[:-1]:
        target = target[key]
    if value is KeyError:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return data


def test_a_good_profile_parses():
    profile = parse_profile(GOOD)
    assert profile.kind == "designed" and profile.design.seed == 7
    assert profile.reference.seconds == 4.2


@pytest.mark.parametrize(
    "data",
    [
        {**GOOD, "extra": 1},
        changed(("design", "extra"), 1),
        changed(("reference", "extra"), 1),
        changed(("design",), KeyError),
        changed(("reference", "sha256"), KeyError),
        changed(("id",), KeyError),
    ],
)
def test_unknown_and_missing_keys_are_refused(data):
    with pytest.raises(VoiceProfileError):
        parse_profile(data)


@pytest.mark.parametrize(
    "path, value",
    [
        (("format_version",), 2),
        (("format_version",), True),
        (("kind",), "other"),
        (("id",), "Bad Id"),
        (("id",), "../x"),
        (("created",), "16 Dec 2026"),
        (("design", "seed"), "7"),
        (("design", "seed"), True),
        (("design", "prompt"), ""),
        (("design", "prompt"), "x" * 1001),
        (("design", "sample_line"), "line\nbreak"),
        (("design", "sample_line"), "x" * 401),
        (("reference", "sha256"), "A" * 64),
        (("reference", "sha256"), "a" * 63),
        (("reference", "seconds"), 0),
        (("reference", "seconds"), 31),
        (("reference", "seconds"), True),
        (("reference", "sample_rate"), 0),
        (("reference", "sample_rate"), 24000.0),
    ],
)
def test_wrong_values_are_refused(path, value):
    with pytest.raises(VoiceProfileError):
        parse_profile(changed(path, value))


def test_the_input_must_be_a_table():
    with pytest.raises(VoiceProfileError):
        parse_profile(["not", "a", "table"])


def test_a_clone_profile_is_known_but_not_built():
    with pytest.raises(VoiceProfileError, match="not built"):
        parse_profile(changed(("kind",), "cloned"))


def test_the_files_must_match_the_profile():
    profile = parse_profile(GOOD)
    check_profile_files(profile, "a" * 64, "Good evening, detective.\n")
    with pytest.raises(VoiceProfileError, match="sha256"):
        check_profile_files(profile, "b" * 64, "Good evening, detective.")
    with pytest.raises(VoiceProfileError, match="transcript"):
        check_profile_files(profile, "a" * 64, "Another line.")


def test_a_profile_folder_round_trips_and_a_changed_wav_is_refused(tmp_path):
    folder = tmp_path / "warm-storyteller"
    folder.mkdir()
    wav = b"RIFF fake wav bytes"
    (folder / "reference.wav").write_bytes(wav)
    data = changed(("reference", "sha256"), hashlib.sha256(wav).hexdigest())
    profile = parse_profile(data)
    write_profile(folder, profile, "Good evening, detective.")
    assert load_profile(folder) == profile
    (folder / "reference.wav").write_bytes(wav + b"x")
    with pytest.raises(VoiceProfileError, match="sha256"):
        load_profile(folder)


def test_a_profile_is_never_replaced(tmp_path):
    folder = tmp_path / "warm-storyteller"
    folder.mkdir()
    (folder / "reference.wav").write_bytes(b"x")
    profile = parse_profile(changed(("reference", "sha256"), hashlib.sha256(b"x").hexdigest()))
    write_profile(folder, profile, "Good evening, detective.")
    with pytest.raises(VoiceProfileError, match="already holds"):
        write_profile(folder, profile, "Good evening, detective.")


def test_the_folder_name_must_equal_the_id(tmp_path):
    folder = tmp_path / "other-name"
    folder.mkdir()
    (folder / "reference.wav").write_bytes(b"x")
    profile = parse_profile(changed(("reference", "sha256"), hashlib.sha256(b"x").hexdigest()))
    (folder / "profile.toml").write_text(profile_toml(profile), encoding="utf-8")
    (folder / "transcript.txt").write_text("Good evening, detective.", encoding="utf-8")
    with pytest.raises(VoiceProfileError, match="differs"):
        load_profile(folder)


def test_quotes_and_backslashes_in_the_prompt_survive_the_round_trip(tmp_path):
    folder = tmp_path / "warm-storyteller"
    folder.mkdir()
    (folder / "reference.wav").write_bytes(b"x")
    data = changed(("reference", "sha256"), hashlib.sha256(b"x").hexdigest())
    data["design"]["prompt"] = 'Says "hello" \\ slowly'
    profile = parse_profile(data)
    write_profile(folder, profile, "Good evening, detective.")
    assert load_profile(folder).design.prompt == 'Says "hello" \\ slowly'


def test_a_line_id_is_stable_short_and_follows_the_words():
    assert line_id("Hello there.") == line_id("Hello there.")
    assert len(line_id("Hello there.")) == 12
    assert line_id("Hello there.") != line_id("Hello there!")
    composed, decomposed = "caf\u00e9", unicodedata.normalize("NFD", "caf\u00e9")
    assert composed != decomposed and line_id(composed) == line_id(decomposed)


@pytest.mark.parametrize("bad", ["../x", "a/b", "a.b", "", "A", "x" * 41, 7])
def test_a_profile_id_cannot_leave_its_folder(bad):
    from kdp_longform.domain.voice_profile import check_profile_id

    with pytest.raises(VoiceProfileError):
        check_profile_id(bad)


def test_a_prompt_with_a_control_character_is_refused_before_anything_is_written(tmp_path):
    folder = tmp_path / "warm-storyteller"
    folder.mkdir()
    (folder / "reference.wav").write_bytes(b"x")
    data = changed(("reference", "sha256"), hashlib.sha256(b"x").hexdigest())
    profile = parse_profile(data)
    bad = replace(profile, design=replace(profile.design, prompt="line one\nline two"))
    with pytest.raises(VoiceProfileError):
        write_profile(folder, bad, "Good evening, detective.")
    assert not (folder / "profile.toml").exists() and not (folder / "transcript.txt").exists()
