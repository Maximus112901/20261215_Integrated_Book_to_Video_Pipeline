"""Read the style lint rules (docs/voice-style.md)."""

from pathlib import Path

from kdp_longform.application.style_lint import StyleRules
from kdp_longform.infrastructure.config import ConfigError, _read_toml

_WHOLE_NUMBERS = ("same_length_run", "length_spread", "min_length_words")
_LISTS = ("fillers", "exempt")


def load_style_rules(path: Path) -> StyleRules:
    data = _read_toml(path)
    wanted = {*_WHOLE_NUMBERS, *_LISTS, "max_filler_share"}
    if set(data) != wanted:
        raise ConfigError(f"{path}: needs exactly {', '.join(sorted(wanted))}")
    for name in _WHOLE_NUMBERS:
        if type(data[name]) is not int or data[name] < 0:
            raise ConfigError(f"{path}: {name} must be a whole number from 0")
    if data["same_length_run"] < 2:
        raise ConfigError(f"{path}: same_length_run must be 2 or more")
    for name in _LISTS:
        if not isinstance(data[name], list) or not all(
            isinstance(item, str) and item for item in data[name]
        ):
            raise ConfigError(f"{path}: {name} must be a list of texts")
    share = data["max_filler_share"]
    if not isinstance(share, int | float) or not 0 <= share <= 1:
        raise ConfigError(f"{path}: max_filler_share must be from 0 to 1")
    return StyleRules(
        **{key: tuple(value) if key in _LISTS else value for key, value in data.items()}
    )
