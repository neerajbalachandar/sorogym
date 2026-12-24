"""Open-loop schedules used by the animation and evaluation scripts (Tasks 07 and 08).

Actions are normalized to [-1, 1] (heave amplitude, frequency, stiffness), and the time input
is the cycle index, as for the other controllers of this package.
"""

from __future__ import annotations

import numpy as np

from sorogym.controllers.sine import PureSinWaveOpenLoop


class ConstantController:
    """The same normalized action in every cycle."""

    def __init__(self, action):
        self.action = np.clip(np.asarray(action, dtype=float), -1.0, 1.0)

    def reset(self) -> None:
        pass

    def __call__(self, time: float) -> np.ndarray:
        return self.action.copy()

    def describe(self) -> dict:
        return {"name": "constant", "normalized_action": [float(v) for v in self.action]}


def stiffness_sine_controller(config: dict, cycles: int) -> PureSinWaveOpenLoop:
    """SoftZoo's pure sine wave over the cycle index on the stiffness only (amplitudes 0, 0, 1,
    phases 0), with one period over ``cycles`` cycles; heave amplitude and frequency stay at the
    middle of their bounds. Strength and frequency multiplier from the configuration."""
    controller = PureSinWaveOpenLoop(3, config["sine_controller_strength"], config["sine_controller_omega_multiplier"])
    omega = 1.0 / (cycles * config["sine_controller_omega_multiplier"])  # 2 pi omega multiplier cycles = 2 pi
    controller.set_parameters([0.0, 0.0, 1.0, 0.0, 0.0, omega, 0.0, 0.0, 0.0])
    return controller
