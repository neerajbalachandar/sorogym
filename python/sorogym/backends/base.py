"""Interface between the fin environment and a solver (Task 02, section 2.1).

The environment talks only to ``SolverBackend``. The Julia solver of CLAUDE.md
section 4 is plugged in later as ``julia_fin.py`` with no change to the environment.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from sorogym.design.fin import FinDesign


@dataclass(frozen=True)
class CycleResult:
    """Cycle-averaged outputs of one flapping cycle."""

    mean_thrust: float  # newton, upstream positive
    mean_input_power: float  # watt (heave actuator, plus tendon work if stiffness changes)
    pitch_amplitude: float  # radian
    pitch_phase_lag: float  # radian, pitch behind heave
    mean_pivot_moment: float  # newton metre
    energy_residual: float  # relative mismatch of the energy balance over the cycle
    unstable: bool

    def as_dict(self) -> dict:
        return asdict(self)


@runtime_checkable
class SolverBackend(Protocol):
    """What the environment needs from a solver.

    ``create`` receives the validated configuration. Its key
    ``write_vtk_during_evaluation`` is true only for evaluation episodes: the
    environment sets it so, and the backend writes VTK files exactly when it is true.
    """

    def create(self, design: "FinDesign", config: dict) -> None: ...

    def reset(self, seed: int | None) -> None: ...

    def run_cycle(
        self, heave_amplitude: float, frequency: float, spring_stiffness: float, gust: dict
    ) -> CycleResult: ...

    def state_arrays(self) -> dict: ...  # fin outline, particle positions and strengths
