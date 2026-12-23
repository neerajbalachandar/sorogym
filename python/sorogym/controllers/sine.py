# Adapted from SoftZoo, algorithms/controllers/sinwave.py (classes SinWaveOpenLoop and
# PureSinWaveOpenLoop; https://github.com/zswang666/softzoo, commit 97919c4).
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
# Changed for SoRoGym: rewritten in NumPy (no PyTorch); the update(grad) methods, the
# Adam optimizer, the device and the all_s / all_act recording are removed, because
# SoRoGym's solver is not differentiable and these controllers are optimized with CMA-ES;
# the parameters are exposed as one flat vector (get_parameters / set_parameters); the
# state argument s is dropped and the time is passed directly; initial values are drawn
# from a NumPy generator. The formulas of forward() are unchanged.
"""Sine-basis open-loop controllers (Task 02, Part 1).

In SoRoGym the "actuators" are the three entries of the normalized FinEnv action
(heave amplitude, frequency, spring stiffness), and the time input is the cycle index,
so the controller sets each cycle's parameters as a sine schedule over cycles.
"""

from __future__ import annotations

import numpy as np


class PureSinWaveOpenLoop:
    """act_i(t) = amp_i * sin(2 pi omega_i omega_mul t + psi_i) * actuation_strength."""

    def __init__(self, n_actuators: int, actuation_strength: float, omega_mul: float,
                 rng: np.random.Generator | None = None):
        self.n_actuators = n_actuators
        self.actuation_strength = actuation_strength
        self.omega_mul = omega_mul
        rng = np.random.default_rng() if rng is None else rng
        self.amp = np.ones(n_actuators)
        self.omega = rng.normal(0.0, 1.0, n_actuators)  # SoftZoo: omega.data.normal_(0.0, 1.0)
        self.psi = np.zeros(n_actuators)

    @property
    def num_parameters(self) -> int:
        return 3 * self.n_actuators

    def get_parameters(self) -> np.ndarray:
        return np.concatenate([self.amp, self.omega, self.psi])

    def set_parameters(self, vector) -> None:
        vector = np.asarray(vector, dtype=float)
        if vector.shape != (self.num_parameters,):
            raise ValueError(f"expected {self.num_parameters} parameters, got shape {vector.shape}")
        n = self.n_actuators
        self.amp, self.omega, self.psi = vector[:n].copy(), vector[n:2 * n].copy(), vector[2 * n:].copy()

    def reset(self) -> None:
        pass  # open loop: no state

    def __call__(self, time: float) -> np.ndarray:
        omega = 2.0 * np.pi * self.omega * self.omega_mul
        return self.amp * np.sin(omega * time + self.psi) * self.actuation_strength


class SinWaveOpenLoop:
    """act(t) = tanh(W x(t) + b) * actuation_strength, where x(t) stacks, for every omega,
    sin(omega t + 2 pi j / n_sin_waves) for j = 0 .. n_sin_waves - 1."""

    def __init__(self, n_actuators: int, n_sin_waves: int, actuation_omega, actuation_strength: float,
                 rng: np.random.Generator | None = None):
        self.n_actuators = n_actuators
        self.n_sin_waves = n_sin_waves
        self.actuation_omega = list(actuation_omega)
        self.actuation_strength = actuation_strength
        rng = np.random.default_rng() if rng is None else rng
        columns = n_sin_waves * len(self.actuation_omega)
        self.weight = rng.normal(0.0, 0.3, (n_actuators, columns))  # SoftZoo: weight.data.normal_(0.0, 0.3)
        self.bias = np.zeros(n_actuators)

    @property
    def num_parameters(self) -> int:
        return self.weight.size + self.bias.size

    def get_parameters(self) -> np.ndarray:
        return np.concatenate([self.weight.ravel(), self.bias])

    def set_parameters(self, vector) -> None:
        vector = np.asarray(vector, dtype=float)
        if vector.shape != (self.num_parameters,):
            raise ValueError(f"expected {self.num_parameters} parameters, got shape {vector.shape}")
        self.weight = vector[: self.weight.size].reshape(self.weight.shape).copy()
        self.bias = vector[self.weight.size:].copy()

    def reset(self) -> None:
        pass  # open loop: no state

    def __call__(self, time: float) -> np.ndarray:
        phases = 2.0 * np.pi / self.n_sin_waves * np.arange(self.n_sin_waves)
        x = np.concatenate([np.sin(omega * time + phases) for omega in self.actuation_omega])
        return np.tanh(self.weight @ x + self.bias) * self.actuation_strength


def make_sine_controller(config: dict, n_actuators: int, rng: np.random.Generator | None = None):
    """Build the sine controller chosen by 'sine_controller_type' in the configuration."""
    if config["sine_controller_type"] == "pure":
        return PureSinWaveOpenLoop(
            n_actuators, config["sine_controller_strength"], config["sine_controller_omega_multiplier"], rng
        )
    return SinWaveOpenLoop(
        n_actuators, config["sine_controller_number_of_waves"], config["sine_controller_omegas"],
        config["sine_controller_strength"], rng,
    )
