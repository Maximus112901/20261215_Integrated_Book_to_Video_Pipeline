import pytest

from puzzlebook.config import Config, load_config
from puzzlebook.core.seeds import puzzle_seed


def test_seed_is_stable_and_has_no_sum_collision():
    assert puzzle_seed(5, 0, 1) == puzzle_seed(5, 0, 1)
    assert puzzle_seed(5, 0, 1) != puzzle_seed(5, 1, 0)
    assert puzzle_seed(5, 0, 1) != puzzle_seed(6, 0, 1)


def test_real_config_loads_and_picks_the_gutter_by_page_count():
    config = load_config()
    assert config.kdp.gutter_minimum(90) == 0.375
    assert config.kdp.gutter_minimum(200) == 0.5


def test_config_below_kdp_margin_is_refused():
    data = load_config().model_dump()
    data["layout"]["outside_margin_in"] = 0.1
    with pytest.raises(ValueError, match="outside_margin_in"):
        Config.model_validate(data)


def test_missing_key_fails_loudly():
    data = load_config().model_dump()
    del data["kdp"]["bleed_in"]
    with pytest.raises(ValueError):
        Config.model_validate(data)
