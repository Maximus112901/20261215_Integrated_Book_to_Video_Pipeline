"""Read the default description wording and tags from `config/upload.toml`."""

import re
import tomllib
from pathlib import Path

from kdp_longform.application.upload_text import UploadSettings
from kdp_longform.infrastructure.config import ConfigError

_STRINGS = ("intro", "comment_prompt", "pinned_comment", "ai_voice_line")
_OPTIONAL = ("cold_open_comment_prompt", "cold_open_pinned_comment")
_LISTS = ("tags", "adult_tags")
_AMAZON_URL = re.compile(
    r"https://(www\.)?(amazon\.[a-z]{2,3}(\.[a-z]{2})?|amzn\.[a-z]{2,4}|a\.co)/\S+"
)


class UploadConfigError(ConfigError):
    pass


def load_upload_settings(path: Path) -> UploadSettings:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise UploadConfigError(f"{path}: {error}") from error
    unknown = set(data) - {*_STRINGS, *_OPTIONAL, *_LISTS, "amazon_links", "realistic_art"}
    if unknown:
        raise UploadConfigError(f"{path}: unknown keys {sorted(unknown)}")
    for key in _STRINGS:
        if not isinstance(data.get(key), str):
            raise UploadConfigError(f"{path}: {key} must be a string")
    links = data.get("amazon_links")
    if not isinstance(links, dict):
        raise UploadConfigError(f"{path}: amazon_links must be a table of book slug = link")
    for slug, link in links.items():
        if not isinstance(link, str) or (link and not _AMAZON_URL.fullmatch(link)):
            raise UploadConfigError(
                f"{path}: amazon_links.{slug} must be empty or an https Amazon address"
            )
    if not isinstance(data.get("realistic_art", False), bool):
        raise UploadConfigError(f"{path}: realistic_art must be true or false")
    for key in _OPTIONAL:
        if not isinstance(data.get(key, ""), str):
            raise UploadConfigError(f"{path}: {key} must be a string")
    for key in ("pinned_comment", "cold_open_pinned_comment"):
        if key in data and "{link}" not in data[key]:
            raise UploadConfigError(f"{path}: {key} must contain {{link}}")
    for key in _LISTS:
        value = data.get(key)
        if not isinstance(value, list) or not all(isinstance(tag, str) for tag in value):
            raise UploadConfigError(f"{path}: {key} must be a list of strings")
        # YouTube splits tags at commas, so a comma would make two tags.
        if any("," in tag or not tag.strip() for tag in value):
            raise UploadConfigError(f"{path}: {key} entries must be non-empty and have no comma")
    return UploadSettings(
        intro=data["intro"],
        comment_prompt=data["comment_prompt"],
        amazon_links=links,
        pinned_comment=data["pinned_comment"],
        ai_voice_line=data["ai_voice_line"],
        tags=tuple(data["tags"]),
        adult_tags=tuple(data["adult_tags"]),
        cold_open_comment_prompt=data.get("cold_open_comment_prompt", ""),
        cold_open_pinned_comment=data.get("cold_open_pinned_comment", ""),
        realistic_art=data.get("realistic_art", False),
    )
