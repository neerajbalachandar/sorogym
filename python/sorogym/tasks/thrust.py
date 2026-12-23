"""Thrust task (Task 02, section 2.4)."""

from __future__ import annotations

from sorogym.backends.base import CycleResult
from sorogym.tasks.base import Task


class ThrustTask(Task):
    """Reward = cycle-mean thrust in newton (upstream positive); zero in an unstable cycle."""

    def get_reward(self, cycle_result: CycleResult) -> float:
        if cycle_result.unstable:
            return 0.0
        return float(cycle_result.mean_thrust)
