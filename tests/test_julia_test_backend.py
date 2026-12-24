"""Julia bridge and the Julia test backend (Task 06 Part 5, tests 1 to 4 and 6).

Test backend, not physics: these tests check that the bridge, the bookkeeping and the
environment work, not any physical result. Test 5 (oscillator energy) is in the Julia tests,
``julia/SoRoGymSolver/test/test_test_kinematics.jl``.

Thresholds were set before the first run: placement equal to Geometry.place exactly; Kelvin
total within 1e-12 of the starting value relative to the absolute strength released; the
prescribed pitch amplitude and phase lag from the cycle summary within 1e-9 of theta0 and phi
after the ramp.
"""

from __future__ import annotations

import math
import subprocess
import sys
import time

import numpy as np
import pytest
from gymnasium.utils.env_checker import check_env as gymnasium_check_env
from stable_baselines3.common.env_checker import check_env as sb3_check_env

from sorogym import bridge
from sorogym.backends import make_backend
from sorogym.backends.julia_test import LABEL, JuliaTestBackend, particles_of
from sorogym.config import REPOSITORY_ROOT, load_config
from sorogym.design.fin import FinDesign
from sorogym.envs.fin_env import FinEnv
from sorogym.tasks import EfficiencyTask

TEST_CONFIG = REPOSITORY_ROOT / "configs" / "fin_test_animation.yaml"
GUST = {
    "freestream_gradient": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.5],
    "freestream_oscillation": [0.0, 0.0, 0.03],
    "freestream_wavenumber": [0.0, 0.0, 20.0],
    "freestream_frequency_hz": 1.3,
    "freestream_phase_rad": 0.4,
    "freestream_reference": [0.0, 0.0, 0.0],
}
NO_GUST: dict = {}


def make_test_backend(**overrides):
    config = load_config(TEST_CONFIG, overrides=overrides)
    design = FinDesign.from_config(config)
    backend = make_backend(config["backend"])
    backend.create(design, config)
    backend.reset(0)
    return backend, design, config


# Test 1 ---------------------------------------------------------------------------------
def test_bridge_loads_once_and_reuses_the_package():
    first = bridge.load_solver()
    first_seconds = bridge.load_seconds()
    started = time.perf_counter()
    second = bridge.load_solver()
    second_seconds = time.perf_counter() - started
    print(f"Julia {bridge.julia_version()}, active project {bridge.active_project()}")
    print(f"first load {first_seconds:.3f} second, second call {second_seconds:.6f} second, "
          f"loads in this process {bridge.start_count()}")
    assert second is first
    assert bridge.start_count() == 1
    assert bridge.active_project() == str(bridge.SOLVER_PROJECT / "Project.toml")
    assert str(first.TEST_BACKEND_LABEL) == LABEL


def test_bridge_raises_a_clear_error_without_the_package():
    # In a new process, so that the loaded solver of this process is not touched.
    code = (
        "from pathlib import Path\n"
        "from sorogym import bridge\n"
        "bridge.SOLVER_PROJECT = Path('/nonexistent/SoRoGymSolver')\n"
        "try:\n"
        "    bridge.load_solver()\n"
        "except bridge.JuliaBridgeError as error:\n"
        "    print('JuliaBridgeError:', error)\n"
    )
    output = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    print(output.strip())
    assert "JuliaBridgeError: the Julia project of the solver was not found" in output


def test_backend_is_registered_and_labelled():
    backend, _, _ = make_test_backend()
    assert isinstance(backend, JuliaTestBackend)
    assert backend.state_arrays()["label"] == LABEL
    backend.run_cycle(0.01, 1.0, 0.01, NO_GUST)
    assert backend.snapshots()["label"] == LABEL
    assert backend.state_arrays()["label"] == LABEL
    assert backend.state_arrays()["fin_outline"].shape == (3, 2)


# Test 2 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["prescribed", "oscillator"])
def test_placement_from_snapshot_equals_geometry_place(mode):
    backend, _, config = make_test_backend(test_pitch_mode=mode)
    largest = 0.0
    for _ in range(3):
        backend.run_cycle(0.02, 1.2, 0.016, GUST)
        snapshots = backend.snapshots()
        for n in range(len(snapshots["times"])):
            placed = backend.place(snapshots["heave"][n], snapshots["pitch"][n])
            largest = max(largest, float(np.max(np.abs(snapshots["panel_nodes"][n] - placed))))
    print(f"{mode} mode: largest difference of the snapshot panel corners from Geometry.place {largest} metre")
    assert snapshots["panel_nodes"].shape == (
        config["steps_per_cycle"], config["lattice_chordwise_panels"] + 1, config["lattice_spanwise_panels"] + 1, 3
    )
    assert largest == 0.0


# Test 3 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["prescribed", "oscillator"])
def test_kelvin_bookkeeping_with_dropped_particles(mode):
    backend, _, config = make_test_backend(test_pitch_mode=mode, test_wake_length_chords=2.0)
    spanwise = config["lattice_spanwise_panels"]
    released = 0.0
    worst = 0.0
    for heave_amplitude, frequency, stiffness in ((0.02, 1.0, 0.016), (0.015, 1.5, 0.004), (0.02, 0.7, 0.03),
                                                  (0.01, 2.0, 0.01), (0.02, 1.0, 0.016)):
        backend.run_cycle(heave_amplitude, frequency, stiffness, GUST)
        s = backend.snapshots()
        for n in range(len(s["times"])):
            _, strengths, _ = particles_of(s, n)
            released += float(np.sum(np.abs(strengths[-spanwise:])))
            # Recomputed here from the arrays, not taken from the Julia totals.
            trailing_edge = float(np.sum(s["ring_strengths"][n, -1, :]))
            total = trailing_edge + float(np.sum(strengths)) + float(s["dropped_total"][n])
            worst = max(worst, abs(total - s["starting_total"]) / (released + abs(s["starting_total"])))
    print(f"{mode} mode: largest Kelvin deviation relative to the released strength {worst:.3e}; "
          f"dropped strength at the end {s['dropped_total'][-1]:.6e} square metre per second")
    assert worst <= 1e-12
    assert s["dropped_total"][-1] != 0.0
    positions, _, _ = particles_of(s, len(s["times"]) - 1)
    assert np.all(positions[:, 0] <= 2.0 * config["chord"] + 1e-15)


# Test 4 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("phase_lag", [math.pi / 2, 0.7])
def test_prescribed_mode_reproduces_amplitude_and_phase(phase_lag):
    backend, _, config = make_test_backend(test_pitch_mode="prescribed", test_pitch_phase_lag=phase_lag)
    results = [backend.run_cycle(0.02, 1.3, 0.016, NO_GUST) for _ in range(4)]
    for cycle, result in enumerate(results, start=1):
        print(f"phase lag {phase_lag:.6f}: cycle {cycle}, pitch amplitude {result.pitch_amplitude:.12f} "
              f"(theta0 {config['test_pitch_amplitude']}), phase lag {result.pitch_phase_lag:.12f}")
    for result in results[int(config["ramp_cycles"]):]:
        assert abs(result.pitch_amplitude - config["test_pitch_amplitude"]) < 1e-9
        assert abs(result.pitch_phase_lag - phase_lag) < 1e-9
        assert math.isnan(result.energy_residual)
        assert not result.unstable


# Test 6 ---------------------------------------------------------------------------------
@pytest.mark.parametrize("mode", ["prescribed", "oscillator"])
@pytest.mark.parametrize("render_mode", [None, "rgb_array"])
def test_fin_env_with_julia_test_backend_passes_check_env(mode, render_mode):
    config = load_config(TEST_CONFIG, overrides={"test_pitch_mode": mode})
    design = FinDesign.from_config(config)
    env = FinEnv(design, EfficiencyTask(config), config, make_backend("julia_test"), render_mode=render_mode)
    gymnasium_check_env(env, skip_render_check=render_mode is None)
    env.close()
    env = FinEnv(design, EfficiencyTask(config), config, make_backend("julia_test"))
    sb3_check_env(env, warn=True)
    env.close()
