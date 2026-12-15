"""The [art] table of config/video.toml: it loads, and each bad value is refused."""

import re
from dataclasses import fields

import pytest
from art_data import ROOT

from kdp_longform.domain.settings import ArtSettings
from kdp_longform.infrastructure.config import ConfigError, load_video_settings

VIDEO = ROOT / "config" / "video.toml"


def _load_with(tmp_path, old: str, new: str):
    text = VIDEO.read_text(encoding="utf-8")
    # Some names, such as drift_period_s, exist in [camera] too, so only [art] is changed.
    head, art = text.split("[art]" + chr(10))
    assert re.search(old, art), old
    path = tmp_path / "video.toml"
    changed = re.sub(old, new, art, count=1)
    path.write_text(head + "[art]" + chr(10) + changed, encoding="utf-8")
    return load_video_settings(path)


def test_every_art_setting_comes_from_the_config_file(settings):
    text = VIDEO.read_text(encoding="utf-8")
    table = text[text.index("[art]") :]
    for field in fields(ArtSettings):
        assert re.search(rf"^{field.name} =", table, re.MULTILINE), field.name
    assert settings.art.enabled is True  # art is on by default (owner, 2026-12-06)
    assert settings.art.hook_focus == (0.5, 0.5)


def test_a_missing_or_unknown_art_key_is_refused(tmp_path):
    with pytest.raises(ConfigError, match=r"missing \['badge_opacity'\]"):
        _load_with(tmp_path, r"badge_opacity = [\d.]+\n", "")
    with pytest.raises(ConfigError, match="unknown"):
        _load_with(tmp_path, r"enabled = true", "enabled = true\nsurprise = 1")


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (r"enabled = true", "enabled = 1", "enabled"),
        (r"raster_scale = [\d.]+", "raster_scale = 1.0", "raster_scale"),
        (r"hook_zoom_end = [\d.]+", "hook_zoom_end = 0.9", "zoom"),
        (r"hook_scrim = [\d.]+", "hook_scrim = 1.5", "hook_scrim"),
        (r"badge_opacity = [\d.]+", "badge_opacity = -0.1", "badge_opacity"),
        (r"hook_focus = \[.*\]", "hook_focus = [0.5, 2.0]", "hook_focus"),
        (r"vignette_focus = \[.*\]", "vignette_focus = [0.5]", "vignette_focus"),
        (r"mention_s = [\d.]+", "mention_s = 0", "mention_s"),
        (r"drift_period_s = [\d.]+", "drift_period_s = -3", "drift_period_s"),
        (r"cover_height = \d+", 'cover_height = "tall"', "cover_height"),
        (r"badge_bob_px = [\d.]+", "badge_bob_px = 20.0", "badge"),
        (r"badge_bob_px = [\d.]+", "badge_bob_px = -1.0", "badge_bob_px"),
        (r"card_locked_dim = [\d.]+", "card_locked_dim = 1.5", "card_locked_dim"),
        (r"pulse_zoom = [\d.]+", "pulse_zoom = 0.5", "zoom"),
        (r"outro_zoom_start = [\d.]+", "outro_zoom_start = 0.9", "zoom"),
        (r"pulse_s = [\d.]+", "pulse_s = 0", "pulse_s"),
    ],
)
def test_a_bad_art_value_is_refused(tmp_path, old, new, message):
    with pytest.raises(ConfigError, match=message):
        _load_with(tmp_path, old, new)


def test_a_zero_is_allowed_where_it_means_no_motion(tmp_path):
    loaded = _load_with(tmp_path, r"badge_bob_px = [\d.]+", "badge_bob_px = 0")
    assert loaded.art.badge_bob_px == 0
    assert _load_with(tmp_path, r"hook_scrim = [\d.]+", "hook_scrim = 0").art.hook_scrim == 0
