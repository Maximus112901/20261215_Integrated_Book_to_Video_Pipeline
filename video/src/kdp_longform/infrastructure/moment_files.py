"""Read `config/moments.toml` into the rules of the moment engine (ADR 0011)."""

import dataclasses
from pathlib import Path

from kdp_longform.domain.moment import MomentRules
from kdp_longform.infrastructure.config import ConfigError, _read_toml


def load_moment_rules(path: Path) -> MomentRules:
    data = _read_toml(path)
    names = [field.name for field in dataclasses.fields(MomentRules)]
    if set(data) != set(names):
        raise ConfigError(f"{path}: needs exactly {', '.join(names)}")
    for name, value in data.items():
        if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
            raise ConfigError(f"{path}: {name} must be a number above 0")
    rules = MomentRules(**data)
    if rules.min_moment_s > rules.max_moment_s or rules.min_intensity > rules.max_intensity:
        raise ConfigError(f"{path}: a minimum is above its maximum")
    if rules.max_zoom < 1 or not isinstance(rules.max_shots, int):
        raise ConfigError(f"{path}: max_zoom is at least 1 and max_shots is a whole number")
    return rules
