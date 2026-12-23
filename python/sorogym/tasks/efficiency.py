"""Propulsive efficiency task (Task 02, section 2.4)."""

from __future__ import annotations

from sorogym.backends.base import CycleResult
from sorogym.config import require
from sorogym.tasks.base import Task


class EfficiencyTask(Task):
    """Reward = mean thrust x free-stream speed / mean input power.

    Zero when the thrust is not positive, when the input power is not positive (no
    division by zero), and in an unstable cycle (its outputs are not trusted).
    """

    def __init__(self, config: dict):
        super().__init__(config)
        require(config, ["free_stream_speed"])
        self.free_stream_speed = float(config["free_stream_speed"])

    def get_reward(self, cycle_result: CycleResult) -> float:
        if cycle_result.unstable:
            return 0.0
        if cycle_result.mean_thrust <= 0.0 or cycle_result.mean_input_power <= 0.0:
            return 0.0
        return float(
            cycle_result.mean_thrust * self.free_stream_speed / cycle_result.mean_input_power
        )
