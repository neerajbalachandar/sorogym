"""Design representation with a fixed parameter vector and bounds (Task 02, section 2.3).

The idea of a design-space class follows SoftZoo's ``softzoo/envs/design_space/``; no
code is taken from it (the fin needs none of its voxel, point-cloud or mesh
representations).
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np


class DesignSpace:
    """A box of named real parameters. Subclasses map vectors to design objects."""

    def __init__(self, names: Sequence[str], lower: Sequence[float], upper: Sequence[float]):
        self.names = tuple(names)
        self.lower = np.asarray(lower, dtype=float)
        self.upper = np.asarray(upper, dtype=float)
        if self.lower.shape != (len(self.names),) or self.upper.shape != (len(self.names),):
            raise ValueError("lower and upper bounds need one value per parameter")
        if np.any(~np.isfinite(self.lower)) or np.any(~np.isfinite(self.upper)):
            raise ValueError("design bounds must be finite")
        if np.any(self.lower > self.upper):
            bad = [n for n, lo, hi in zip(self.names, self.lower, self.upper) if lo > hi]
            raise ValueError(f"lower bound above upper bound for {bad}")

    @property
    def size(self) -> int:
        return len(self.names)

    # Subclasses implement the two conversions.
    def to_vector(self, design: Any) -> np.ndarray:
        raise NotImplementedError

    def from_vector(self, vector: Sequence[float]) -> Any:
        raise NotImplementedError

    def is_valid(self, design: Any) -> bool:
        """Extra constraints beyond the box (none by default)."""
        return True

    def clip(self, design_or_vector: Any) -> Any:
        """Clip to the bounds; returns the same kind (design or vector) as given."""
        if isinstance(design_or_vector, np.ndarray) or isinstance(design_or_vector, (list, tuple)):
            return np.clip(np.asarray(design_or_vector, dtype=float), self.lower, self.upper)
        return self.from_vector(np.clip(self.to_vector(design_or_vector), self.lower, self.upper))

    def normalize(self, vector: Sequence[float]) -> np.ndarray:
        """Map a vector from the bounds to [0, 1] (a parameter with equal bounds maps to 0)."""
        width = np.where(self.upper > self.lower, self.upper - self.lower, 1.0)
        return (np.asarray(vector, dtype=float) - self.lower) / width

    def denormalize(self, unit_vector: Sequence[float]) -> np.ndarray:
        """Map a vector from [0, 1] to the bounds."""
        return self.lower + np.asarray(unit_vector, dtype=float) * (self.upper - self.lower)

    def sample(self, rng: np.random.Generator, max_attempts: int = 1000) -> Any:
        """Uniform sample inside the bounds that also satisfies ``is_valid``."""
        for _ in range(max_attempts):
            design = self.from_vector(rng.uniform(self.lower, self.upper))
            if self.is_valid(design):
                return design
        raise RuntimeError(f"no valid design found in {max_attempts} samples")
