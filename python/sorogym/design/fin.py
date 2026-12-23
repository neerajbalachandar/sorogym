"""Design of the heaving, passively pitching fin (Task 02, section 2.3).

Default values are not invented: they come from configs/fin_base.yaml, where they stay
null and marked "# to be set from Zhong 2021 / the section's data" until the user sets
them. ``FinDesign.from_config`` stops with an error while any of them is null.
"""

from __future__ import annotations

from dataclasses import astuple, dataclass, fields
from typing import Mapping, Sequence

import numpy as np

from sorogym.config import DESIGN_KEYS, require
from sorogym.design.base import DesignSpace


@dataclass(frozen=True)
class FinDesign:
    chord: float  # metre
    span: float  # metre
    pivot_position: float  # metre behind the leading edge
    fin_mass: float  # kilogram
    first_moment_about_pivot: float  # kilogram metre (S_p)
    moment_of_inertia_about_pivot: float  # kilogram square metre (I_p)
    joint_damping: float  # newton metre second per radian (c)
    spring_stiffness_minimum: float  # newton metre per radian
    spring_stiffness_maximum: float  # newton metre per radian
    lesp_critical_value: float  # dimensionless

    def problems(self) -> list[str]:
        """Physical consistency checks; an empty list means the design is valid."""
        found = []
        for name in ("chord", "span", "fin_mass", "moment_of_inertia_about_pivot",
                     "spring_stiffness_minimum", "lesp_critical_value"):
            if not getattr(self, name) > 0.0:
                found.append(f"{name} must be positive")
        if self.joint_damping < 0.0:
            found.append("joint_damping must not be negative")
        if not 0.0 <= self.pivot_position <= self.chord:
            found.append("pivot_position must lie on the chord")
        if not self.spring_stiffness_maximum > self.spring_stiffness_minimum:
            found.append("spring_stiffness_maximum must exceed spring_stiffness_minimum")
        return found

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}

    @classmethod
    def from_config(cls, config: Mapping) -> "FinDesign":
        require(config, DESIGN_KEYS)
        design = cls(**{key: float(config[key]) for key in DESIGN_KEYS})
        problems = design.problems()
        if problems:
            raise ValueError(f"fin design from the configuration is not valid: {problems}")
        return design


assert tuple(f.name for f in fields(FinDesign)) == DESIGN_KEYS


class FinDesignSpace(DesignSpace):
    """Bounds of every FinDesign parameter, from the "<name>_lower_bound/_upper_bound" keys."""

    def __init__(self, lower: Sequence[float], upper: Sequence[float]):
        super().__init__(DESIGN_KEYS, lower, upper)

    @classmethod
    def from_config(cls, config: Mapping) -> "FinDesignSpace":
        lower_keys = [f"{k}_lower_bound" for k in DESIGN_KEYS]
        upper_keys = [f"{k}_upper_bound" for k in DESIGN_KEYS]
        require(config, lower_keys + upper_keys)
        return cls([config[k] for k in lower_keys], [config[k] for k in upper_keys])

    def to_vector(self, design: FinDesign) -> np.ndarray:
        return np.asarray(astuple(design), dtype=float)

    def from_vector(self, vector: Sequence[float]) -> FinDesign:
        vector = np.asarray(vector, dtype=float)
        if vector.shape != (self.size,):
            raise ValueError(f"a fin design vector has {self.size} values, got shape {vector.shape}")
        return FinDesign(*(float(v) for v in vector))

    def is_valid(self, design: FinDesign) -> bool:
        return not design.problems()
