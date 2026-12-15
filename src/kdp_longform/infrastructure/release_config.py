"""Read `config/release.toml`. Unknown and missing keys are errors, so a typo cannot pass."""

import tomllib
from dataclasses import fields
from pathlib import Path

from kdp_longform.application.release_settings import (
    Expression,
    Hue,
    OutlierSettings,
    QaSettings,
    ReleaseSettings,
    ReviewSettings,
    ThumbnailSettings,
    TitleSettings,
)
from kdp_longform.infrastructure.config import ConfigError


class ReleaseConfigError(ConfigError):
    pass


def _value(raw: object, wanted: object, where: str) -> object:
    if wanted is int and isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    if wanted is float and isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if wanted is str and isinstance(raw, str):
        return raw
    if wanted == tuple[str, ...] and isinstance(raw, list) and all(isinstance(x, str) for x in raw):
        return tuple(raw)
    if (
        wanted == dict[str, str]
        and isinstance(raw, dict)
        and all(isinstance(key, str) and isinstance(item, str) for key, item in raw.items())
    ):
        return dict(raw)
    if (
        wanted == tuple[float, ...]
        and isinstance(raw, list)
        and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in raw)
    ):
        return tuple(float(x) for x in raw)
    for named in (Hue, Expression):
        if wanted == dict[str, named] and isinstance(raw, dict):
            return {key: _build(named, item, f"{where}.{key}") for key, item in raw.items()}
    raise ReleaseConfigError(f"{where}: wrong type or value")


def _build(cls, table: object, where: str):
    if not isinstance(table, dict):
        raise ReleaseConfigError(f"{where}: missing table")
    names = {field.name for field in fields(cls)}
    if unknown := sorted(set(table) - names):
        raise ReleaseConfigError(f"{where}: unknown keys {unknown}")
    if missing := sorted(names - set(table)):
        raise ReleaseConfigError(f"{where}: missing keys {missing}")
    return cls(
        **{
            field.name: _value(table[field.name], field.type, f"{where}.{field.name}")
            for field in fields(cls)
        }
    )


def load_release_settings(path: Path) -> ReleaseSettings:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ReleaseConfigError(f"{path}: {error}") from error
    if unknown := sorted(set(data) - {"qa", "title", "thumbnail", "review", "outliers"}):
        raise ReleaseConfigError(f"{path}: unknown tables {unknown}")
    settings = ReleaseSettings(
        _build(QaSettings, data.get("qa"), "qa"),
        _build(TitleSettings, data.get("title"), "title"),
        _build(ThumbnailSettings, data.get("thumbnail"), "thumbnail"),
        _build(ReviewSettings, data.get("review"), "review"),
        _build(OutlierSettings, data.get("outliers"), "outliers"),
    )
    if settings.outliers.winner_window < 1 or settings.outliers.remix_window < 1:
        raise ReleaseConfigError("outliers: the windows must be at least 1")
    if not settings.thumbnail.hues or not settings.thumbnail.expressions:
        raise ReleaseConfigError("thumbnail: at least one hue and one expression")
    if len(settings.thumbnail.brow_box) != 4:
        raise ReleaseConfigError("thumbnail.brow_box: left, top, right and bottom")
    return settings
