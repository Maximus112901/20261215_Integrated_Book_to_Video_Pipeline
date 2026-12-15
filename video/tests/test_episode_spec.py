import json

import pytest
from pack_contract.errors import PackError
from spec_data import _text

from kdp_longform.application.approval import approval_record, require_approval, spec_digest
from kdp_longform.application.episode_spec import parse_episode_spec


def test_valid_spec_parses(book):
    spec = parse_episode_spec(_text(), book)
    assert [act.level for act in spec.acts] == ["normal", "hard"]
    assert spec.acts[0].rounds[0].targets == ("BATTLEMENT", "SENTRY")
    assert spec.acts[1].engagement_kind is None


def _drop(key):
    return lambda spec: spec.pop(key)


def _set(path, value):
    def apply(spec):
        node = spec
        for step in path[:-1]:
            node = node[step]
        node[path[-1]] = value

    return apply


INVALID = {
    "unknown top key": _set(["extra"], 1),
    "missing audience": _drop("audience"),
    "bad audience": _set(["audience"], "adults"),
    "wrong version": _set(["format_version"], 2),
    "wrong mode": _set(["mode"], "ambient"),
    "wrong book": _set(["book_slug"], "other_book"),
    "unknown round key": _set(["acts", 0, "rounds", 0, "extra"], 1),
    "round type not built": _set(["acts", 0, "rounds", 0, "type"], "speed_blitz"),
    "unknown round type": _set(["acts", 0, "rounds", 0, "type"], "quiz"),
    "target not in grid": _set(["acts", 0, "rounds", 0, "targets"], ["NOTAWORD"]),
    "target with space": _set(["acts", 0, "rounds", 0, "targets"], ["IRON BARS"]),
    "target twice": _set(["acts", 0, "rounds", 0, "targets"], ["SENTRY", "SENTRY"]),
    "no targets": _set(["acts", 0, "rounds", 0, "targets"], []),
    "print grid, not video": _set(["acts", 0, "rounds", 0, "grid", "grid_id"], "p1-print"),
    "no such puzzle": _set(["acts", 0, "rounds", 0, "grid", "puzzle"], 99),
    "levels out of order": _set(["acts", 1, "level"], "normal"),
    "level repeated": _set(["acts", 1, "level"], "normal"),
    "repeated line": _set(["acts", 1, "bumper_line"], "Warm up your eyes."),
    "no acts": _set(["acts"], []),
    "empty rounds": _set(["acts", 0, "rounds"], []),
    "unknown engagement kind": _set(["acts", 0, "engagement", "kind"], "poll"),
    "line too long": _set(["hook"], "x" * 201),
    "empty string": _set(["title"], ""),
}


@pytest.mark.parametrize("name", INVALID)
def test_invalid_specs_are_rejected(book, name):
    with pytest.raises(PackError):
        parse_episode_spec(_text(INVALID[name]), book)


def test_kids_episode_has_no_comment_prompt(book):
    with pytest.raises(PackError, match="comment prompt"):
        parse_episode_spec(_text(_set(["audience"], "made_for_kids")), book)


def test_duplicate_keys_and_bad_json_are_rejected(book):
    with pytest.raises(PackError):
        parse_episode_spec('{"format_version": 1, "format_version": 1}', book)
    with pytest.raises(PackError):
        parse_episode_spec("{", book)


def test_levels_may_skip_but_not_reorder(book):
    spec = parse_episode_spec(_text(), book)  # normal then hard skips a_bit_tricky
    assert len(spec.acts) == 2


def test_approval_binds_to_the_exact_bytes():
    raw = b'{"a": 1}'
    record = approval_record(raw, "2026-12-02", "c" * 64)
    require_approval(raw, record, "c" * 64)
    with pytest.raises(PackError, match="changed"):
        require_approval(b'{"a": 2}', record, "c" * 64)
    with pytest.raises(PackError, match="not approved"):
        require_approval(raw, None, "c" * 64)


def test_approval_binds_to_the_book_content_the_spec_uses():
    raw = b'{"a": 1}'
    record = approval_record(raw, "2026-12-15", "c" * 64)
    with pytest.raises(PackError, match="words or grids"):
        require_approval(raw, record, "d" * 64)
    before_the_check = json.dumps({"spec_sha256": spec_digest(raw), "approved_on": "2026-12-02"})
    with pytest.raises(PackError, match="before the content check"):
        require_approval(raw, before_the_check, "c" * 64)
