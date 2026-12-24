"""Shared fixtures of the environment-layer tests (Task 02, Part 3).

All tests use the stub backend (stub backend, not physics). The values below are test
values for the stub backend only: they are not physical and not from Zhong 2021, and
they make the code run, nothing more. configs/fin_base.yaml keeps its own values null.
"""

from __future__ import annotations

# juliacall is imported before anything imports torch (stable-baselines3 does): juliacall warns
# that the other order may crash the process (https://github.com/pytorch/pytorch/issues/78829).
# This starts Julia once for the test session; the stub-backend tests do not use it (Task 06).
try:
    import juliacall  # noqa: F401
except ImportError:  # the stub-backend tests still run without juliacall
    pass

import pytest

from sorogym.config import DESIGN_KEYS, load_config
from sorogym.design.fin import FinDesign

STUB_TEST_DESIGN = {  # test values for the stub backend only; not physical
    "chord": 0.1,
    "span": 0.3,
    "pivot_position": 0.0,
    "fin_mass": 0.05,
    "first_moment_about_pivot": 0.0025,
    "moment_of_inertia_about_pivot": 1.7e-4,
    "joint_damping": 1.0e-4,
    "spring_stiffness_minimum": 0.01,
    "spring_stiffness_maximum": 0.2,
    "lesp_critical_value": 0.2,
}

STUB_TEST_VALUES = dict(STUB_TEST_DESIGN)
for _key in DESIGN_KEYS:
    STUB_TEST_VALUES[f"{_key}_lower_bound"] = 0.5 * STUB_TEST_DESIGN[_key]
    STUB_TEST_VALUES[f"{_key}_upper_bound"] = 1.5 * STUB_TEST_DESIGN[_key]
STUB_TEST_VALUES["pivot_position_upper_bound"] = 0.05
STUB_TEST_VALUES.update(
    {
        "free_stream_speed": 0.2,
        "heave_amplitude_minimum": 0.005,
        "heave_amplitude_maximum": 0.03,
        "frequency_minimum": 0.5,
        "frequency_maximum": 2.0,
        "freestream_oscillation_maximum": [0.0, 0.0, 0.02],
        "freestream_frequency_minimum": 0.5,
        "freestream_frequency_maximum": 1.0,
        "cycles_per_episode": 10,
        "backend": "stub",
    }
)


@pytest.fixture
def stub_config() -> dict:
    return load_config(overrides=STUB_TEST_VALUES)


@pytest.fixture
def stub_design(stub_config) -> FinDesign:
    return FinDesign.from_config(stub_config)
