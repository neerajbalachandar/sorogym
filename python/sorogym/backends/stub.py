"""Stub backend, not physics.

Used only by the tests, so that the environment layer can be built and tested before
the Julia solver exists (Task 02, section 2.2). It returns deterministic, smooth values
from a simple closed form of the action, shaped loosely like a driven damped
oscillator so that the numbers have sensible signs and sizes. None of its outputs is a
physical result, and nothing obtained with it may be reported as one. Its state arrays
carry the label "stub backend, not physics", which the renderer prints on every frame.
"""

from __future__ import annotations

import logging
import math

import numpy as np

from sorogym.backends.base import CycleResult

LABEL = "stub backend, not physics"
_LOG = logging.getLogger(__name__)

_OUTLINE_POINTS = 2  # side view of a flat fin: leading edge and trailing edge
_PARTICLES_PER_CYCLE = 8
_MAX_PARTICLES = 200


class StubBackend:
    """Closed-form stand-in for the solver. Stub backend, not physics."""

    def __init__(self) -> None:
        self._design = None
        self._config = None
        self._time = 0.0
        self._cycle = 0
        self._last = None  # (heave amplitude, frequency, pitch amplitude, phase lag)

    def create(self, design, config: dict) -> None:
        self._design = design
        self._config = dict(config)
        if self._config.get("write_vtk_during_evaluation"):
            _LOG.warning("%s: VTK output was requested; the stub backend writes no VTK files", LABEL)
        _LOG.info("%s: created", LABEL)

    def reset(self, seed: int | None) -> None:
        # The stub is deterministic; the seed is accepted for the protocol and not used.
        self._time = 0.0
        self._cycle = 0
        self._last = None

    def run_cycle(
        self, heave_amplitude: float, frequency: float, spring_stiffness: float, gust: dict
    ) -> CycleResult:
        if self._design is None:
            raise RuntimeError(f"{LABEL}: create() must be called before run_cycle()")
        design = self._design
        inertia = design.moment_of_inertia_about_pivot
        natural_frequency = math.sqrt(spring_stiffness / inertia) / (2.0 * math.pi)
        damping_ratio = design.joint_damping / (2.0 * math.sqrt(spring_stiffness * inertia))
        ratio = frequency / natural_frequency
        response = 1.0 / math.sqrt((1.0 - ratio**2) ** 2 + (2.0 * damping_ratio * ratio) ** 2)
        phase_lag = math.atan2(2.0 * damping_ratio * ratio, 1.0 - ratio**2)
        pitch_amplitude = (heave_amplitude / design.chord) * ratio**2 * response

        # Gust: a smooth, deterministic modulation of the thrust from the gust amplitude
        # at the start of the cycle (the same parameters as VarFlExI's freestream model).
        amplitude = float(np.linalg.norm(gust.get("freestream_oscillation", [0.0, 0.0, 0.0])))
        gust_phase = 2.0 * math.pi * gust.get("freestream_frequency_hz", 0.0) * self._time
        gust_phase += gust.get("freestream_phase_rad", 0.0)
        modulation = 1.0 + 0.1 * amplitude * math.sin(gust_phase)

        heave_speed = 2.0 * math.pi * frequency * heave_amplitude
        area = design.chord * design.span
        mean_thrust = heave_speed**2 * area * math.sin(phase_lag) * math.sin(min(pitch_amplitude, 1.0)) * modulation
        mean_input_power = heave_speed**2 * area * (heave_speed + 1.0)
        mean_pivot_moment = spring_stiffness * pitch_amplitude * 2.0 / math.pi

        self._time += 1.0 / frequency
        self._cycle += 1
        self._last = (heave_amplitude, frequency, pitch_amplitude, phase_lag)
        return CycleResult(
            mean_thrust=float(mean_thrust),
            mean_input_power=float(mean_input_power),
            pitch_amplitude=float(pitch_amplitude),
            pitch_phase_lag=float(phase_lag),
            mean_pivot_moment=float(mean_pivot_moment),
            energy_residual=0.0,
            unstable=bool(pitch_amplitude > math.pi / 2.0),
        )

    def state_arrays(self) -> dict:
        """Side-view arrays for the renderer (x downstream, z up). Stub backend, not physics."""
        chord = self._design.chord if self._design is not None else 1.0
        pivot = self._design.pivot_position if self._design is not None else 0.0
        if self._last is None:
            heave, pitch, heave_amplitude = 0.0, 0.0, 0.0
        else:
            heave_amplitude, _, pitch_amplitude, phase_lag = self._last
            heave = heave_amplitude * math.sin(2.0 * math.pi * self._cycle * 0.25)
            pitch = pitch_amplitude * math.sin(2.0 * math.pi * self._cycle * 0.25 - phase_lag)
        # Fin outline: rigid rotation by the pitch angle about the pivot (nose up positive).
        x_local = np.array([0.0, chord]) - pivot
        outline = np.column_stack(
            [pivot + x_local * math.cos(pitch), heave - x_local * math.sin(pitch)]
        )
        count = min(self._cycle * _PARTICLES_PER_CYCLE, _MAX_PARTICLES)
        index = np.arange(count)
        positions = np.column_stack(
            [
                chord + 0.15 * chord * index,
                heave_amplitude * np.sin(2.0 * math.pi * index / _PARTICLES_PER_CYCLE),
            ]
        )
        strengths = np.cos(2.0 * math.pi * index / _PARTICLES_PER_CYCLE)
        return {
            "fin_outline": outline,
            "particle_positions": positions,
            "particle_strengths": strengths,
            "label": LABEL,
        }
