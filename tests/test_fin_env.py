"""FinEnv with the stub backend (stub backend, not physics): Task 02, Part 3, tests 1 to 3."""

from __future__ import annotations

import gymnasium
import numpy as np
import pytest
from gymnasium.utils.env_checker import check_env as gymnasium_check_env
from gymnasium.wrappers import RecordVideo
from stable_baselines3.common.env_checker import check_env as sb3_check_env

import sorogym  # noqa: F401  (registers the environments)
from sorogym.backends.stub import StubBackend
from sorogym.config import ConfigError, load_config
from sorogym.envs.fin_env import FinEnv
from sorogym.tasks import EfficiencyTask, ThrustTask


def make(design, config, render_mode=None, task_class=EfficiencyTask, evaluation=False, backend=None):
    backend = StubBackend() if backend is None else backend
    return FinEnv(design, task_class(config), config, backend, render_mode=render_mode, evaluation=evaluation)


# Test 1 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("render_mode", [None, "rgb_array"])
def test_gymnasium_check_env(stub_design, stub_config, render_mode):
    env = make(stub_design, stub_config, render_mode=render_mode)
    gymnasium_check_env(env, skip_render_check=render_mode is None)
    env.close()


def test_stable_baselines3_check_env(stub_design, stub_config):
    env = make(stub_design, stub_config)
    sb3_check_env(env, warn=True)
    env.close()


# Test 2 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("env_id", ["sorogym/FinEfficiency-v0", "sorogym/FinThrust-v0"])
def test_gymnasium_make(stub_design, stub_config, env_id):
    env = gymnasium.make(env_id, design=stub_design, config=stub_config, backend=StubBackend())
    assert env.spec.max_episode_steps == load_config()["cycles_per_episode"]
    observation, info = env.reset(seed=3)
    assert observation.shape == env.observation_space.shape
    assert set(info["gust"]) >= {"freestream_oscillation", "freestream_frequency_hz"}
    steps, done = 0, False
    while not done:
        observation, reward, terminated, truncated, info = env.step(env.action_space.sample())
        assert np.isfinite(reward)
        steps += 1
        done = terminated or truncated
    assert steps <= stub_config["cycles_per_episode"]
    env.close()


def test_gymnasium_make_without_set_values_stops(stub_config):
    # configs/fin_base.yaml keeps the physical values null: the registered factory must stop.
    with pytest.raises(ConfigError, match="not set yet"):
        gymnasium.make("sorogym/FinEfficiency-v0")


def test_action_maps_to_bounds_and_tasks_differ(stub_design, stub_config):
    env = make(stub_design, stub_config)
    assert np.allclose(env.action_to_physical([-1, -1, -1]), env.action_lower)
    assert np.allclose(env.action_to_physical([1, 1, 1]), env.action_upper)
    assert env.action_lower[2] == stub_design.spring_stiffness_minimum
    assert env.action_upper[2] == stub_design.spring_stiffness_maximum
    env.reset(seed=0)
    _, efficiency_reward, *_ = env.step(np.zeros(3, dtype=np.float32))
    thrust_env = make(stub_design, stub_config, task_class=ThrustTask)
    thrust_env.reset(seed=0)
    _, thrust_reward, *_ = thrust_env.step(np.zeros(3, dtype=np.float32))
    assert efficiency_reward != thrust_reward


def test_vtk_switch_reaches_backend_only_in_evaluation(stub_design, stub_config):
    class RecordingBackend(StubBackend):
        def create(self, design, config):
            self.write_vtk = config["write_vtk_during_evaluation"]
            super().create(design, config)

    config = dict(stub_config, write_vtk_during_evaluation=True)
    training, evaluating = RecordingBackend(), RecordingBackend()
    make(stub_design, config, backend=training, evaluation=False)
    make(stub_design, config, backend=evaluating, evaluation=True)
    assert training.write_vtk is False and evaluating.write_vtk is True


def test_render_off_by_default_costs_nothing(stub_design, stub_config):
    env = make(stub_design, stub_config)
    env.reset(seed=0)
    env.step(env.action_space.sample())
    assert env.render() is None and env._renderer is None and env._thrust_trace == []


# Test 3 ---------------------------------------------------------------------------------
def test_record_video_writes_a_video(stub_design, stub_config, tmp_path):
    env = make(stub_design, stub_config, render_mode="rgb_array")
    frame_env = env
    env.reset(seed=0)
    frame = frame_env.render()
    assert frame.dtype == np.uint8 and frame.ndim == 3 and frame.shape[2] == 3
    video_env = RecordVideo(env, video_folder=str(tmp_path), episode_trigger=lambda episode: True,
                            name_prefix="stub_fin")
    video_env.reset(seed=1)
    done = False
    while not done:
        _, _, terminated, truncated, _ = video_env.step(video_env.action_space.sample())
        done = terminated or truncated
    video_env.close()
    videos = list(tmp_path.glob("*.mp4"))
    assert videos and videos[0].stat().st_size > 0
