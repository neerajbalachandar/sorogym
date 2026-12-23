"""Solver backends of SoRoGym. The environment uses only the SolverBackend protocol."""

from sorogym.backends.base import CycleResult, SolverBackend


def make_backend(name: str) -> SolverBackend:
    """Return a new backend by its configuration name ("julia_fin" or "stub")."""
    if name == "stub":
        from sorogym.backends.stub import StubBackend

        return StubBackend()
    if name == "julia_fin":
        from sorogym.backends.julia_fin import JuliaFinBackend

        return JuliaFinBackend()
    raise ValueError(f"unknown backend '{name}'")


__all__ = ["CycleResult", "SolverBackend", "make_backend"]
