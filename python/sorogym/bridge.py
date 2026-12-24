"""Bridge from Python to the Julia solver SoRoGymSolver (Task 06 Part 1; CLAUDE.md section 4).

Python and Julia run in one process through ``juliacall`` (PythonCall.jl): there are no
sockets and no JSON exchange. Julia is started once per Python process, on the first call
of :func:`load_solver`; the project ``julia/SoRoGymSolver`` is found from the repository
root (as ``configs/`` is), activated, and the package ``SoRoGymSolver`` is loaded. Later
calls return the same module.

If Julia or the package cannot be loaded, :class:`JuliaBridgeError` is raised with the
reason. There is no silent fallback to the stub backend.

Arrays: arguments given as NumPy arrays reach Julia without a copy (juliacall wraps them as
``PyArray``). Julia arrays come back as NumPy views of the Julia memory, without a copy
(:func:`to_numpy`), for element types that have a NumPy equivalent.

Julia version: juliacall 0.9.37 needs Julia 1.10.3 or later, and every juliacall release from
0.9.19 on excludes Julia 1.10.1 and 1.10.2. The system Julia, shared with the FLOWUnsteady
projects, is 1.10.2 and is not changed. ``juliapkg`` therefore installed its own Julia 1.10.14
into ``.venv/julia_env`` (the user's decision, Task 06). ``python/sorogym/juliapkg.json``
keeps that Julia within 1.10.x. The packages it needs (PythonCall and its dependencies) are in
the user's home depot ``~/.julia``; the first-time setup is

    JULIA_DEPOT_PATH=$HOME/.julia:/tmp/$USER/.julia .venv/bin/python -c 'import juliapkg; juliapkg.resolve()'

Note on the three functions that CLAUDE.md section 4.2 names for this file
(``create_simulation``, ``run_cycle``, ``state_arrays``): they are the methods ``create``,
``run_cycle`` and ``state_arrays`` of each backend (``sorogym.backends``), which use this
bridge; this file only loads Julia and converts arrays.
"""

from __future__ import annotations

import time
from typing import Any

import numpy as np

from sorogym.config import REPOSITORY_ROOT

SOLVER_PROJECT = REPOSITORY_ROOT / "julia" / "SoRoGymSolver"
SETUP_COMMAND = (
    "JULIA_DEPOT_PATH=$HOME/.julia:/tmp/$USER/.julia .venv/bin/python -c "
    "'import juliapkg; juliapkg.resolve()'"
)


class JuliaBridgeError(RuntimeError):
    """Julia or the package SoRoGymSolver could not be loaded."""


_STATE: dict[str, Any] = {"main": None, "solver": None, "starts": 0, "load_seconds": None}


def load_solver():
    """Start Julia (once per process), activate julia/SoRoGymSolver and return the Julia module
    ``SoRoGymSolver``. A second call returns the same module without starting anything."""
    if _STATE["solver"] is not None:
        return _STATE["solver"]
    project_file = SOLVER_PROJECT / "Project.toml"
    if not project_file.is_file():
        raise JuliaBridgeError(f"the Julia project of the solver was not found: {project_file} does not exist")
    started = time.perf_counter()
    try:
        from juliacall import Main as julia  # starts Julia on first import
    except Exception as error:  # ImportError, or a failure while Julia starts
        raise JuliaBridgeError(
            "could not start Julia through juliacall "
            f"({type(error).__name__}: {error}). Is juliacall installed in this Python "
            f"environment, and has the first-time setup been run? Setup: {SETUP_COMMAND}"
        ) from error
    try:
        julia.seval("import Pkg")
        julia.seval(f'Pkg.activate(raw"{SOLVER_PROJECT}"; io = devnull)')
        julia.seval("using SoRoGymSolver")
        solver = julia.SoRoGymSolver
    except Exception as error:
        raise JuliaBridgeError(
            f"Julia started, but the package SoRoGymSolver could not be loaded from {SOLVER_PROJECT} "
            f"({type(error).__name__}: {error})"
        ) from error
    _STATE["main"] = julia
    _STATE["solver"] = solver
    _STATE["starts"] += 1
    _STATE["load_seconds"] = time.perf_counter() - started
    return solver


def julia_main():
    """The juliacall ``Main`` module (loads the solver first if needed)."""
    load_solver()
    return _STATE["main"]


def start_count() -> int:
    """How many times this process has loaded the solver package (1 after any number of calls)."""
    return int(_STATE["starts"])


def load_seconds() -> float | None:
    """Wall time of the first load (start of Julia, activation and `using SoRoGymSolver`), second."""
    return _STATE["load_seconds"]


def julia_version() -> str:
    return str(julia_main().seval("string(VERSION)"))


def active_project() -> str:
    return str(julia_main().seval("Base.active_project()"))


def to_numpy(value) -> np.ndarray:
    """A Julia array as a NumPy array without copying (a view of the Julia memory; it keeps the
    Julia array alive). Column-major Julia arrays give Fortran-ordered NumPy arrays of the same
    shape. Python numbers and sequences are converted as NumPy does."""
    return np.asarray(value)


def start_before_torch(backend_name: str) -> None:
    """Starts Julia now if the backend is a Julia one and torch is not loaded yet.

    juliacall warns that importing torch before juliacall may crash the process
    (https://github.com/pytorch/pytorch/issues/78829); stable-baselines3 imports torch. Scripts
    that use both call this before importing stable-baselines3 (Task 08)."""
    import sys

    if backend_name.startswith("julia") and "torch" not in sys.modules:
        load_solver()
