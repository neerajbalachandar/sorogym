"""The NumPy sine controllers match SoftZoo's PyTorch originals (Task 02, Part 3, test 5).

SoftZoo is read from its clone outside the repository (environment variable
SOFTZOO_PATH, default /home/dysco/Neeraj/softzoo); it is not a dependency. Only
algorithms/controllers/ is loaded, which imports PyTorch and not Taichi. The test is
skipped when the clone or PyTorch is missing.
"""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pytest

from sorogym.controllers.sine import PureSinWaveOpenLoop, SinWaveOpenLoop

torch = pytest.importorskip("torch")
SOFTZOO = Path(os.environ.get("SOFTZOO_PATH", "/home/dysco/Neeraj/softzoo"))
CONTROLLERS = SOFTZOO / "algorithms" / "controllers"
TIMES = [0.0, 0.37, 1.0, 2.5, 7.25, 19.0]


@pytest.fixture(scope="module")
def softzoo_sinwave():
    if not (CONTROLLERS / "sinwave.py").exists():
        pytest.skip(
            f"SoftZoo clone not found at {SOFTZOO}; set the environment variable SOFTZOO_PATH "
            "to the folder of a SoftZoo clone to run the comparison"
        )
    spec = importlib.util.spec_from_file_location(
        "softzoo_controllers", CONTROLLERS / "__init__.py", submodule_search_locations=[str(CONTROLLERS)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["softzoo_controllers"] = package
    spec.loader.exec_module(package)
    try:
        yield importlib.import_module("softzoo_controllers.sinwave")
    finally:
        for name in [n for n in sys.modules if n.startswith("softzoo_controllers")]:
            del sys.modules[name]


def _forward(controller, time):
    return controller.forward(None, {"time": torch.tensor(time)}).numpy().astype(float)


def test_pure_sine_matches_softzoo(softzoo_sinwave):
    ours = PureSinWaveOpenLoop(3, actuation_strength=0.8, omega_mul=0.1, rng=np.random.default_rng(4))
    ours.set_parameters([0.9, -0.4, 0.6, 1.3, -0.7, 0.25, 0.0, 1.1, -2.0])
    theirs = softzoo_sinwave.PureSinWaveOpenLoop(3, actuation_strength=0.8, omega_mul=0.1, lr=0.01, device="cpu")
    with torch.no_grad():
        theirs.amp.copy_(torch.tensor(ours.amp, dtype=torch.float32))
        theirs.omega.copy_(torch.tensor(ours.omega, dtype=torch.float32))
        theirs.psi.copy_(torch.tensor(ours.psi, dtype=torch.float32))
    theirs.reset()
    for time in TIMES:
        np.testing.assert_allclose(ours(time), _forward(theirs, time), rtol=0.0, atol=2e-6)


def test_sine_basis_matches_softzoo(softzoo_sinwave):
    ours = SinWaveOpenLoop(3, n_sin_waves=4, actuation_omega=[0.5, 1.7], actuation_strength=1.0,
                           rng=np.random.default_rng(5))
    ours.bias = np.array([0.1, -0.2, 0.05])
    theirs = softzoo_sinwave.SinWaveOpenLoop(3, n_sin_waves=4, actuation_omega=[0.5, 1.7],
                                             actuation_strength=1.0, lr=0.01, device="cpu")
    with torch.no_grad():
        theirs.weight.copy_(torch.tensor(ours.weight, dtype=torch.float32))
        theirs.bias.copy_(torch.tensor(ours.bias, dtype=torch.float32))
    theirs.reset()
    for time in TIMES:
        np.testing.assert_allclose(ours(time), _forward(theirs, time), rtol=0.0, atol=2e-6)
