"""Side-view renderer of the fin environment, returned as an RGB array (Task 02, section 2.6).

Draws the fin outline, the wake particles coloured by strength (red positive, blue
negative) and short traces of cycle-mean thrust and pitch amplitude. Uses a matplotlib
Figure with the Agg canvas directly, so pyplot and the global backend are not touched.
Imported only when rendering is switched on.
"""

from __future__ import annotations

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import TwoSlopeNorm
from matplotlib.figure import Figure


class FinRenderer:
    def __init__(self, chord: float, trace_length: int, width_pixels: int = 640, height_pixels: int = 480):
        self.chord = chord
        self.trace_length = trace_length
        dpi = 100
        self.figure = Figure(figsize=(width_pixels / dpi, height_pixels / dpi), dpi=dpi)
        self.canvas = FigureCanvasAgg(self.figure)
        grid = self.figure.add_gridspec(3, 2, height_ratios=[3, 0.15, 1.2], hspace=0.35, wspace=0.35)
        self.view = self.figure.add_subplot(grid[0, :])
        self.thrust_axis = self.figure.add_subplot(grid[2, 0])
        self.pitch_axis = self.figure.add_subplot(grid[2, 1])

    def draw(self, state: dict, thrust_trace, pitch_trace, cycle: int) -> np.ndarray:
        outline = np.asarray(state["fin_outline"], dtype=float)
        positions = np.asarray(state.get("particle_positions", np.zeros((0, 2))), dtype=float)
        strengths = np.asarray(state.get("particle_strengths", np.zeros(0)), dtype=float)
        if positions.ndim == 2 and positions.shape[1] == 3:
            positions = positions[:, [0, 2]]  # side view: streamwise x and vertical z

        view = self.view
        view.clear()
        if len(strengths):
            limit = max(float(np.max(np.abs(strengths))), 1e-12)
            view.scatter(
                positions[:, 0], positions[:, 1], c=strengths, s=8, cmap="RdBu_r",
                norm=TwoSlopeNorm(vcenter=0.0, vmin=-limit, vmax=limit),
            )
        view.plot(outline[:, 0], outline[:, 1], color="black", linewidth=3)
        points = np.vstack([outline, positions]) if len(positions) else outline
        x_low = min(points[:, 0].min(), 0.0) - 0.5 * self.chord
        x_high = max(points[:, 0].max(), 3.0 * self.chord) + 0.5 * self.chord
        z_extent = max(np.abs(points[:, 1]).max(), 0.5 * self.chord) + 0.5 * self.chord
        view.set_xlim(x_low, x_high)
        view.set_ylim(-z_extent, z_extent)
        view.set_aspect("equal", adjustable="box")
        view.set_xlabel("streamwise position (metre)")
        view.set_ylabel("vertical position (metre)")
        title = f"cycle {cycle}; particles coloured by strength"
        if state.get("label"):
            title = f"{state['label']} | {title}"
        view.set_title(title, fontsize=9)

        recent = slice(-self.trace_length, None)
        for axis, trace, name in (
            (self.thrust_axis, thrust_trace, "mean thrust (newton)"),
            (self.pitch_axis, pitch_trace, "pitch amplitude (radian)"),
        ):
            axis.clear()
            values = list(trace)[recent]
            first = max(len(trace) - len(values), 0) + 1
            axis.plot(range(first, first + len(values)), values, marker=".", color="tab:blue")
            axis.set_xlabel("cycle", fontsize=8)
            axis.set_ylabel(name, fontsize=8)
            axis.tick_params(labelsize=7)

        self.canvas.draw()
        return np.asarray(self.canvas.buffer_rgba())[..., :3].copy()

    def close(self) -> None:
        self.figure.clear()
