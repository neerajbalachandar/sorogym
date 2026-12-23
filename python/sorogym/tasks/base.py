# Adapted from SoftZoo, softzoo/envs/objectives/base.py (https://github.com/zswang666/softzoo,
# commit 97919c4).
# Copyright (c) 2023 Johnson, Tsun Hsuan, Wang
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
# Changed for SoRoGym: the task no longer holds the environment; get_obs, get_reward
# and get_done take a CycleResult instead of the simulator state; reset returns the
# initial observation; obs_shape became observation_size; the shared fin observation
# and the end-of-episode rule on instability were added.
"""Task split of SoRoGym (Task 02, section 2.4): reward and observation, apart from
the environment and from the physics."""

from __future__ import annotations

import numpy as np

from sorogym.backends.base import CycleResult

OBSERVATION_NAMES = (
    "pitch_amplitude",  # radian
    "pitch_phase_lag",  # radian, pitch behind heave
    "mean_thrust",  # newton
    "mean_input_power",  # watt
    "mean_pivot_moment",  # newton metre
)


class Task:
    """Base task. Subclasses give get_reward; the observation is shared by the fin tasks."""

    observation_names = OBSERVATION_NAMES

    def __init__(self, config: dict):
        self.config = config

    @property
    def observation_size(self) -> int:
        return len(self.observation_names)

    def reset(self) -> np.ndarray:
        """Start of an episode; returns the observation before any cycle has run (zeros)."""
        return np.zeros(self.observation_size, dtype=np.float32)

    def get_obs(self, cycle_result: CycleResult) -> np.ndarray:
        return np.array([getattr(cycle_result, n) for n in self.observation_names], dtype=np.float32)

    def get_reward(self, cycle_result: CycleResult) -> float:
        raise NotImplementedError

    def get_done(self, cycle_result: CycleResult) -> bool:
        """The episode ends (terminated) when the solver reports the cycle unstable."""
        return bool(cycle_result.unstable)
