"""Julia test backend: test backend, not physics (Task 06 Part 3).

Uses the real Julia geometry and steady lattice through the real bridge, with everything
else simplified (``julia/SoRoGymSolver/src/TestKinematics.jl``): prescribed heave, pitch
either prescribed or from the fin equation without fluid moment, quasi-steady loads, and
test wake particles that only move with the free stream. Nothing it produces is a physical
result. Every output carries the label "test backend, not physics".

VTK output (Task 07): when ``write_vtk_during_evaluation`` is true in the configuration the
backend receives (the environment sets it true only for evaluation episodes), every cycle
writes ``fin_NNNN.vtk`` and ``particles_NNNN.vtk`` per snapshot through ``Output.jl`` into
``vtk_directory`` (``set_vtk_directory``), with ``fin.vtk.series``, ``particles.vtk.series``
and ``README.txt``. The numbering restarts at 0 after every reset.

Cycle summary (``run_cycle``), from the snapshots at the end of the S sub-steps of the cycle
(uniform samples over one period):
- mean thrust = minus the cycle mean of the streamwise force (upstream positive);
- mean input power = cycle mean of F_h ḣ, with the heave actuator force of the fin equation
  of the theory document, F_h = m ḧ − S_p (θ̈ cos θ − θ̇² sin θ) − F_z (F_z the force across
  the stream). The tendon work of a stiffness change between cycles is not included;
- pitch amplitude and phase lag behind the heave from the first discrete Fourier harmonic of
  the samples: amplitude 2|Θ₁|/S, lag arg H₁ − arg Θ₁ wrapped to (−π, π] (0 if the heave or
  the pitch is zero, where the lag is undefined);
- mean pivot moment = cycle mean of the moment about the pivot (positive nose up);
- energy residual NaN: the test backend has no energy balance;
- unstable when a value is not finite or the pitch angle reaches π/2.
"""

from __future__ import annotations

import logging
import math
import time
from pathlib import Path

import numpy as np

from sorogym import bridge
from sorogym.backends.base import CycleResult
from sorogym.config import JULIA_TEST_KEYS, require

LABEL = "test backend, not physics"
_LOG = logging.getLogger(__name__)

# Fields of the Julia CycleSnapshots, by layout (see TestKinematics.CycleSnapshots).
_SERIES = (
    "times", "heave", "heave_rate", "heave_acceleration", "pitch", "pitch_rate", "pitch_acceleration",
    "streamwise_force", "force_across_stream", "moment_about_pivot", "trailing_edge_total",
    "alive_particle_total", "dropped_total", "kelvin_total",
)
_SCALARS = ("cycle_number", "heave_amplitude", "frequency", "stiffness", "time_step", "starting_total")


def _wrap(angle: float) -> float:
    """Angle wrapped to (−π, π]."""
    wrapped = math.remainder(angle, 2.0 * math.pi)
    return math.pi if wrapped == -math.pi else wrapped


def cycle_result_from_snapshots(snapshots: dict, design) -> CycleResult:
    """Cycle summary of the test backend (see the module documentation). Test backend, not physics."""
    count = len(snapshots["times"])
    phase = 2.0 * math.pi * np.arange(1, count + 1) / count
    heave = snapshots["heave"]
    pitch = snapshots["pitch"]
    pitch_rate = snapshots["pitch_rate"]
    pitch_acceleration = snapshots["pitch_acceleration"]
    heave_force = (
        design.fin_mass * snapshots["heave_acceleration"]
        - design.first_moment_about_pivot * (pitch_acceleration * np.cos(pitch) - pitch_rate**2 * np.sin(pitch))
        - snapshots["force_across_stream"]
    )
    rotation = np.exp(-1j * phase)
    heave_harmonic = np.sum(heave * rotation)
    pitch_harmonic = np.sum(pitch * rotation)
    if abs(heave_harmonic) > 0.0 and abs(pitch_harmonic) > 0.0:
        phase_lag = _wrap(float(np.angle(heave_harmonic) - np.angle(pitch_harmonic)))
    else:
        phase_lag = 0.0
    values = dict(
        mean_thrust=-float(np.mean(snapshots["streamwise_force"])),
        mean_input_power=float(np.mean(heave_force * snapshots["heave_rate"])),
        pitch_amplitude=float(2.0 * abs(pitch_harmonic) / count),
        pitch_phase_lag=phase_lag,
        mean_pivot_moment=float(np.mean(snapshots["moment_about_pivot"])),
    )
    finite = all(math.isfinite(v) for v in values.values()) and bool(np.all(np.isfinite(pitch)))
    unstable = (not finite) or bool(np.max(np.abs(pitch)) >= math.pi / 2.0)
    return CycleResult(energy_residual=float("nan"), unstable=unstable, **values)


def particles_of(snapshots: dict, index: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Positions (P × 3), strengths and release times of the particles in snapshot ``index``
    (0-based) of a ``snapshots()`` dictionary."""
    offsets = snapshots["particle_offsets"]
    part = slice(int(offsets[index]), int(offsets[index + 1]))
    return (
        snapshots["particle_positions"][part],
        snapshots["particle_strengths"][part],
        snapshots["particle_release_times"][part],
    )


class JuliaTestBackend:
    """Kinematic test backend through the Julia bridge. Test backend, not physics."""

    label = LABEL

    def __init__(self) -> None:
        self._design = None
        self._config: dict | None = None
        self._module = None
        self._parameters = None
        self._state = None
        self._last = None  # Julia CycleSnapshots of the last cycle
        self._last_arrays: dict | None = None
        self.cycle_wall_seconds: list[float] = []  # wall time of each run_cycle call
        # VTK output (Task 07): written during run_cycle when the configuration's
        # write_vtk_during_evaluation is true (the environment sets it so only in evaluation
        # episodes), into vtk_directory, numbered from 0 after every reset.
        self.vtk_directory: Path | None = None
        self._write_vtk = False
        self._vtk_index = 0
        self._vtk_times: list[float] = []

    # ------------------------------------------------------------------ protocol
    def create(self, design, config: dict) -> None:
        require(config, JULIA_TEST_KEYS)
        solver = bridge.load_solver()
        self._module = solver.TestKinematics
        self._design = design
        self._config = dict(config)
        self._parameters = self._module.TestParameters(
            chord=float(design.chord),
            span=float(design.span),
            pivot_position=float(design.pivot_position),
            n_chordwise=int(config["lattice_chordwise_panels"]),
            n_spanwise=int(config["lattice_spanwise_panels"]),
            fin_mass=float(design.fin_mass),
            first_moment_about_pivot=float(design.first_moment_about_pivot),
            moment_of_inertia_about_pivot=float(design.moment_of_inertia_about_pivot),
            joint_damping=float(design.joint_damping),
            free_stream_speed=float(config["free_stream_speed"]),
            fluid_density=float(config["fluid_density"]),
            steps_per_cycle=int(config["steps_per_cycle"]),
            ramp_cycles=float(config["ramp_cycles"]),
            pitch_mode=str(config["test_pitch_mode"]),
            pitch_amplitude=float(config["test_pitch_amplitude"]),
            pitch_phase_lag=float(config["test_pitch_phase_lag"]),
            wake_length_chords=float(config["test_wake_length_chords"]),
            spectral_radius=float(config["generalized_alpha_spectral_radius"]),
        )
        self._state = self._module.create_test_state(self._parameters)
        self._write_vtk = bool(self._config.get("write_vtk_during_evaluation"))
        if self._write_vtk and self.vtk_directory is None:
            raise ValueError(
                f"{LABEL}: VTK output was requested (write_vtk_during_evaluation in an evaluation "
                "episode) but no folder is set; call set_vtk_directory(path) before creating the environment"
            )
        _LOG.info("%s: created (pitch mode %s)", LABEL, config["test_pitch_mode"])

    def reset(self, seed: int | None) -> None:
        # Deterministic; the seed is accepted for the protocol and not used.
        if self._parameters is None:
            raise RuntimeError(f"{LABEL}: create() must be called before reset()")
        self._state = self._module.create_test_state(self._parameters)
        self._last = None
        self._last_arrays = None
        self._vtk_index = 0
        self._vtk_times = []

    def run_cycle(
        self, heave_amplitude: float, frequency: float, spring_stiffness: float, gust: dict
    ) -> CycleResult:
        if self._state is None:
            raise RuntimeError(f"{LABEL}: create() must be called before run_cycle()")
        vector = lambda key, size: np.asarray(gust.get(key, [0.0] * size), dtype=np.float64)  # noqa: E731
        started = time.perf_counter()
        self._last = self._module.run_test_cycle_b(
            self._state,
            float(heave_amplitude),
            float(frequency),
            float(spring_stiffness),
            vector("freestream_gradient", 9),
            vector("freestream_oscillation", 3),
            vector("freestream_wavenumber", 3),
            float(gust.get("freestream_frequency_hz", 0.0)),
            float(gust.get("freestream_phase_rad", 0.0)),
            vector("freestream_reference", 3),
        )
        self._last_arrays = None
        result = cycle_result_from_snapshots(self._snapshot_arrays(), self._design)
        self.cycle_wall_seconds.append(time.perf_counter() - started)
        if self._write_vtk:
            self._write_cycle_vtk()
        return result

    def set_vtk_directory(self, directory) -> None:
        """Folder for the VTK series; the numbering restarts at 0. Not in the protocol."""
        self.vtk_directory = Path(directory)
        self._vtk_index = 0
        self._vtk_times = []

    def _write_cycle_vtk(self) -> None:
        """fin_NNNN.vtk and particles_NNNN.vtk for every snapshot of the last cycle (Julia
        Output.jl), the two .vtk.series files and README.txt. Test backend, not physics."""
        directory = self.vtk_directory
        directory.mkdir(parents=True, exist_ok=True)
        solver = bridge.load_solver()
        if self._vtk_index == 0:
            solver.write_vtk_readme(str(directory), label=LABEL)
        self._vtk_index = int(self._module.write_test_cycle_vtk(str(directory), self._last, self._vtk_index))
        self._vtk_times.extend(float(t) for t in self._snapshot_arrays()["times"])
        times = np.asarray(self._vtk_times, dtype=np.float64)
        solver.write_vtk_series(str(directory), "fin", times)
        solver.write_vtk_series(str(directory), "particles", times)

    def state_arrays(self) -> dict:
        """The last snapshot in the renderer's format (side view x, z). Test backend, not physics."""
        if self._last is None:
            chord, pivot = self._design.chord, self._design.pivot_position
            outline = np.array([[-pivot, 0.0], [0.0, 0.0], [chord - pivot, 0.0]])
            return {
                "fin_outline": outline,
                "particle_positions": np.zeros((0, 3)),
                "particle_strengths": np.zeros(0),
                "label": LABEL,
            }
        snapshots = self._snapshot_arrays()
        last = len(snapshots["times"]) - 1
        positions, strengths, _ = particles_of(snapshots, last)
        return {
            "fin_outline": snapshots["fin_outline"][last],
            "particle_positions": positions,
            "particle_strengths": strengths,
            "label": LABEL,
        }

    # ------------------------------------------------------------------ not in the protocol
    def snapshots(self) -> dict:
        """The last cycle's snapshots as NumPy arrays (views of the Julia arrays, no copy),
        with the sub-step first. Test backend, not physics.

        Keys: ``times``, ``heave``, ``heave_rate``, ``heave_acceleration``, ``pitch``,
        ``pitch_rate``, ``pitch_acceleration``, ``streamwise_force``, ``force_across_stream``,
        ``moment_about_pivot`` and the Kelvin bookkeeping series (length S); ``force`` (S × 3);
        ``panel_nodes`` (S × (N_c + 1) × (N_s + 1) × 3, world frame); ``ring_strengths``
        (S × N_c × N_s); ``fin_outline`` (S × 3 × 2: leading edge, pivot, trailing edge, as x, z);
        ``particle_positions`` (P × 3), ``particle_strengths``, ``particle_release_times`` (P)
        and ``particle_offsets`` (S + 1; see :func:`particles_of`); the cycle's scalars; and
        ``label`` and ``pitch_mode``."""
        return self._snapshot_arrays()

    def _snapshot_arrays(self) -> dict:
        """The arrays of ``snapshots()``, used inside the backend (so that the environment's
        calls of ``snapshots()`` can be counted in the tests)."""
        if self._last is None:
            raise RuntimeError(f"{LABEL}: no cycle has been run since the last reset")
        if self._last_arrays is None:
            last = self._last
            arrays = {name: bridge.to_numpy(getattr(last, name)) for name in _SERIES}
            arrays.update({name: float(getattr(last, name)) for name in _SCALARS})
            arrays["cycle_number"] = int(last.cycle_number)
            arrays["force"] = bridge.to_numpy(last.force).T
            arrays["panel_nodes"] = np.transpose(bridge.to_numpy(last.panel_nodes), (3, 1, 2, 0))
            arrays["ring_strengths"] = np.transpose(bridge.to_numpy(last.ring_strengths), (2, 0, 1))
            arrays["fin_outline"] = np.transpose(bridge.to_numpy(last.outline), (2, 1, 0))
            arrays["particle_positions"] = bridge.to_numpy(last.particle_positions).T
            arrays["particle_strengths"] = bridge.to_numpy(last.particle_strengths)
            arrays["particle_release_times"] = bridge.to_numpy(last.particle_release_times)
            arrays["particle_offsets"] = bridge.to_numpy(last.particle_offsets)
            arrays["label"] = str(last.label)
            arrays["pitch_mode"] = str(last.pitch_mode)
            self._last_arrays = arrays
        return self._last_arrays

    def place(self, heave: float, pitch: float) -> np.ndarray:
        """Panel corners of ``Geometry.place`` for heave and pitch, as (N_c + 1) × (N_s + 1) × 3.
        Used by the tests to compare with the snapshots."""
        placed = bridge.julia_main().SoRoGymSolver.place(self._parameters.lattice, float(heave), float(pitch))
        return np.transpose(bridge.to_numpy(placed.panel_nodes), (1, 2, 0))
