# Pattern adapted from Evolution Gym, evogym/envs/base.py and evogym/envs/walk.py
# (https://github.com/EvolutionGym/evogym, commit f63c649).
# Copyright (c) 2022 jagdeepsb
#
# MIT License
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
#
# Changed for SoRoGym: only the pattern is kept (the design is passed to the
# constructor, the spaces are built from the design, render_mode is declared in
# metadata). The EvoGym simulator, world files and voxel bodies are not used; the
# physics is behind the SolverBackend protocol, and reward and observation come from a
# Task object (SoftZoo's task split). No EvoGym code is copied.
"""FinEnv: heaving fin with a passive torsional spring (Task 02, section 2.5).

One step is one flapping cycle. The action sets the heave amplitude, the frequency and
the spring stiffness of the next cycle, as a Box normalized to [-1, 1] and mapped
linearly to the bounds: heave amplitude and frequency bounds from the configuration,
spring stiffness bounds from the design.
"""

from __future__ import annotations

import math
from typing import Any

import gymnasium as gym
import numpy as np
from gymnasium import spaces

from sorogym.backends.base import CycleResult, SolverBackend
from sorogym.config import load_config, require, validate
from sorogym.design.fin import FinDesign
from sorogym.tasks import EfficiencyTask, Task, ThrustTask

ACTION_NAMES = ("heave_amplitude", "frequency", "spring_stiffness")


class FinEnv(gym.Env):
    metadata = {"render_modes": ["rgb_array"], "render_fps": 4}

    def __init__(
        self,
        design: FinDesign,
        task: Task,
        config: dict,
        backend: SolverBackend,
        render_mode: str | None = None,
        evaluation: bool = False,
        record_snapshots: bool = False,
    ):
        if render_mode is not None and render_mode not in self.metadata["render_modes"]:
            raise ValueError(f"render_mode must be one of {self.metadata['render_modes']} or None")
        config = validate(config)
        problems = design.problems()
        if problems:
            raise ValueError(f"fin design is not valid: {problems}")
        require(
            config,
            ["heave_amplitude_minimum", "heave_amplitude_maximum", "frequency_minimum", "frequency_maximum"],
        )

        self.design = design
        self.task = task
        self.config = config
        self.backend = backend
        self.render_mode = render_mode
        self.evaluation = evaluation
        # Snapshot recording (Task 07): when on, every step keeps the backend's snapshots of the
        # cycle (one per sub-step) for the episode, in self.episode_snapshots. When off, nothing
        # extra is computed or stored, and the backend's snapshots() is never called.
        if record_snapshots and not callable(getattr(backend, "snapshots", None)):
            raise ValueError(
                f"snapshot recording was switched on, but the backend {type(backend).__name__} "
                "has no snapshots() method (only the Julia test backend has one so far)"
            )
        self.record_snapshots = bool(record_snapshots)
        self.episode_snapshots: list[dict] = []
        self.metadata = {**FinEnv.metadata, "render_fps": config["render_fps"]}
        self.cycles_per_episode = config["cycles_per_episode"]

        # Spaces built from the design (EvoGym pattern).
        self.action_lower = np.array(
            [config["heave_amplitude_minimum"], config["frequency_minimum"], design.spring_stiffness_minimum]
        )
        self.action_upper = np.array(
            [config["heave_amplitude_maximum"], config["frequency_maximum"], design.spring_stiffness_maximum]
        )
        if np.any(self.action_lower <= 0.0) or np.any(self.action_upper <= self.action_lower):
            raise ValueError("action bounds must be positive with maximum above minimum")
        self.action_space = spaces.Box(-1.0, 1.0, shape=(len(ACTION_NAMES),), dtype=np.float32)
        self.observation_space = spaces.Box(
            -np.inf, np.inf, shape=(task.observation_size,), dtype=np.float32
        )

        self._oscillation_minimum = np.array(config["freestream_oscillation_minimum"])
        self._oscillation_maximum = np.array(config["freestream_oscillation_maximum"])
        if np.any(self._oscillation_minimum > self._oscillation_maximum) or (
            config["freestream_frequency_minimum"] > config["freestream_frequency_maximum"]
        ):
            raise ValueError("gust minimum above gust maximum in the configuration")

        # The backend writes VTK files only in evaluation episodes, and only if switched on.
        backend_config = dict(config)
        backend_config["write_vtk_during_evaluation"] = bool(
            config["write_vtk_during_evaluation"] and evaluation
        )
        self.backend.create(design, backend_config)

        self._cycle = 0
        self._gust: dict = {}
        self._renderer = None
        self._thrust_trace: list[float] = []
        self._pitch_trace: list[float] = []

    # ------------------------------------------------------------------ helpers
    def action_to_physical(self, action) -> np.ndarray:
        """Normalized action in [-1, 1] -> (heave amplitude m, frequency Hz, stiffness N m/rad)."""
        action = np.clip(np.asarray(action, dtype=float), -1.0, 1.0)
        return self.action_lower + 0.5 * (action + 1.0) * (self.action_upper - self.action_lower)

    def _draw_gust(self) -> dict:
        oscillation = self.np_random.uniform(self._oscillation_minimum, self._oscillation_maximum)
        frequency = float(
            self.np_random.uniform(
                self.config["freestream_frequency_minimum"], self.config["freestream_frequency_maximum"]
            )
        )
        phase = float(self.np_random.uniform(0.0, 2.0 * math.pi)) if np.any(oscillation != 0.0) else 0.0
        return {
            "freestream_gradient": list(self.config["freestream_gradient"]),
            "freestream_oscillation": [float(v) for v in oscillation],
            "freestream_wavenumber": list(self.config["freestream_wavenumber"]),
            "freestream_frequency_hz": frequency,
            "freestream_phase_rad": phase,
            "freestream_reference": list(self.config["freestream_reference"]),
        }

    # ------------------------------------------------------------------ Gymnasium API
    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None):
        super().reset(seed=seed)
        self.backend.reset(int(self.np_random.integers(2**31 - 1)))
        self._gust = self._draw_gust()
        self._cycle = 0
        self._thrust_trace.clear()
        self._pitch_trace.clear()
        self.episode_snapshots = []
        observation = self.task.reset()
        return observation, {"gust": dict(self._gust)}

    def step(self, action):
        heave_amplitude, frequency, spring_stiffness = (float(v) for v in self.action_to_physical(action))
        result: CycleResult = self.backend.run_cycle(
            heave_amplitude, frequency, spring_stiffness, dict(self._gust)
        )
        self._cycle += 1
        if self.record_snapshots:
            self.episode_snapshots.append(self.backend.snapshots())
        observation = self.task.get_obs(result)
        reward = float(self.task.get_reward(result))
        terminated = bool(self.task.get_done(result))
        truncated = bool(self._cycle >= self.cycles_per_episode and not terminated)
        if self.render_mode is not None:
            self._thrust_trace.append(result.mean_thrust)
            self._pitch_trace.append(result.pitch_amplitude)
        info = {
            "cycle": self._cycle,
            "heave_amplitude": heave_amplitude,
            "frequency": frequency,
            "spring_stiffness": spring_stiffness,
            "cycle_result": _info_values(result.as_dict()),
        }
        return observation, reward, terminated, truncated, info

    def render(self):
        if self.render_mode is None:
            return None
        if self._renderer is None:
            from sorogym.envs.render import FinRenderer  # matplotlib only when rendering

            self._renderer = FinRenderer(self.design.chord, self.config["render_trace_length"])
        return self._renderer.draw(
            self.backend.state_arrays(), self._thrust_trace, self._pitch_trace, self._cycle
        )

    def close(self):
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None


def _info_values(values: dict) -> dict:
    """Cycle-result values for ``info``: a value that is not a number (the energy residual of
    the Julia test backend, which has no energy balance) is given as None. NaN is not equal to
    itself, so with NaN two identical steps would give unequal info dictionaries and fail
    Gymnasium's determinism check; None also writes as valid JSON (null). Added in Task 06."""
    return {k: (None if isinstance(v, float) and math.isnan(v) else v) for k, v in values.items()}


# ---------------------------------------------------------------------- factories
def _make(task_class, design=None, config=None, backend=None, render_mode=None, evaluation=False,
          record_snapshots=False):
    """Entry point used by the Gymnasium registry. Missing arguments come from
    configs/fin_base.yaml: the design from its design keys, the backend from 'backend'."""
    config = load_config() if config is None else validate(config)
    if design is None:
        design = FinDesign.from_config(config)
    if backend is None:
        from sorogym.backends import make_backend

        backend = make_backend(config["backend"])
    return FinEnv(design, task_class(config), config, backend, render_mode=render_mode, evaluation=evaluation,
                  record_snapshots=record_snapshots)


def make_fin_efficiency_env(**kwargs) -> FinEnv:
    return _make(EfficiencyTask, **kwargs)


def make_fin_thrust_env(**kwargs) -> FinEnv:
    return _make(ThrustTask, **kwargs)
