"""Strict configuration parsing and the fin design space."""

from __future__ import annotations

import numpy as np
import pytest
import yaml

from sorogym.config import BASE_CONFIG_PATH, ConfigError, load_config
from sorogym.design.fin import FinDesign, FinDesignSpace


def test_base_config_loads_and_design_values_are_not_set():
    config = load_config()
    assert config["chord"] is None  # stays null until the user sets it from Zhong 2021
    with pytest.raises(ConfigError, match="not set yet"):
        FinDesign.from_config(config)


def test_unknown_key_is_an_error(tmp_path):
    raw = yaml.safe_load(BASE_CONFIG_PATH.read_text())
    raw["chrod"] = 0.1
    path = tmp_path / "typo.yaml"
    path.write_text(yaml.safe_dump(raw))
    with pytest.raises(ConfigError, match="unknown configuration keys"):
        load_config(path)
    with pytest.raises(ConfigError, match="unknown configuration keys"):
        load_config(overrides={"chrod": 0.1})


def test_missing_key_and_wrong_type_are_errors(tmp_path):
    raw = yaml.safe_load(BASE_CONFIG_PATH.read_text())
    del raw["seed"]
    path = tmp_path / "missing.yaml"
    path.write_text(yaml.safe_dump(raw))
    with pytest.raises(ConfigError, match="missing configuration keys"):
        load_config(path)
    with pytest.raises(ConfigError, match="must be an integer"):
        load_config(overrides={"cycles_per_episode": 2.5})
    with pytest.raises(ConfigError, match="must be one of"):
        load_config(overrides={"task": "speed"})


def test_design_space_vector_round_trip_clip_and_sample(stub_config, stub_design):
    space = FinDesignSpace.from_config(stub_config)
    vector = space.to_vector(stub_design)
    assert space.from_vector(vector) == stub_design
    assert np.allclose(space.denormalize(space.normalize(vector)), vector)
    clipped = space.clip(space.upper * 2.0)
    assert np.array_equal(clipped, space.upper)
    rng = np.random.default_rng(0)
    for _ in range(20):
        design = space.sample(rng)
        assert space.is_valid(design)
        assert np.all(space.to_vector(design) >= space.lower)
        assert np.all(space.to_vector(design) <= space.upper)
