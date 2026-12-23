"""Placeholder of the Julia fin solver backend (CLAUDE.md section 4).

The Julia package ``julia/SoRoGymSolver`` and the bridge ``python/sorogym/bridge.py``
do not exist yet. Every method raises NotImplementedError until they do.
"""

from __future__ import annotations

from sorogym.backends.base import CycleResult

_MESSAGE = (
    "The Julia fin solver (julia/SoRoGymSolver, called through python/sorogym/bridge.py) "
    "does not exist yet; see CLAUDE.md sections 4 and 5. Use the stub backend only for tests."
)


class JuliaFinBackend:
    """Will call the Julia solver through juliacall. Not implemented yet."""

    def create(self, design, config: dict) -> None:
        raise NotImplementedError(_MESSAGE)

    def reset(self, seed: int | None) -> None:
        raise NotImplementedError(_MESSAGE)

    def run_cycle(
        self, heave_amplitude: float, frequency: float, spring_stiffness: float, gust: dict
    ) -> CycleResult:
        raise NotImplementedError(_MESSAGE)

    def state_arrays(self) -> dict:
        raise NotImplementedError(_MESSAGE)
