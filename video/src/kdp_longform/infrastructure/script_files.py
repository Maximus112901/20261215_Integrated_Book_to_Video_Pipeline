"""Reads the script rules of the acts structure (ADR 0027)."""

import dataclasses
from pathlib import Path

from kdp_longform.application.script_lint import ScriptRules
from kdp_longform.infrastructure.config import ConfigError, _read_toml


def load_script_rules(path: Path) -> ScriptRules:
    data = _read_toml(path)
    fields = {field.name: field.type for field in dataclasses.fields(ScriptRules)}
    if set(data) != set(fields):
        raise ConfigError(f"{path}: needs exactly these keys: {', '.join(fields)}")
    values = {}
    for key, kind in fields.items():
        value = data[key]
        if kind == tuple[str, ...]:
            ok = isinstance(value, list) and all(isinstance(item, str) and item for item in value)
            value = tuple(value) if ok else value
        elif kind is str:
            ok = isinstance(value, str) and bool(value)
        else:
            ok = type(value) in ((int,) if kind is int else (int, float)) and value > 0
        if not ok:
            raise ConfigError(f"{path}: {key} has a wrong value")
        values[key] = value
    return ScriptRules(**values)
