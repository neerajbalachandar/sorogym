"""Frames of an episode, one per snapshot (Task 07 Part 2).

``EpisodeRenderer`` draws one frame from one snapshot of an episode recorded by
``FinEnv(record_snapshots=True)``: the list ``env.episode_snapshots``, one dictionary of
arrays per cycle as the backend's ``snapshots()`` returns it. Layout:

1. side view (x–z), the large panel: the fin as a thick line rotated about the pivot, the
   pivot as a marker, the heave path of the pivot as a faint vertical line, and the particles
   coloured by strength (diverging colour map, red positive, blue negative);
2. top view (x–y), smaller: the fin outline seen from above, and the particles;
3. time traces of the episode: heave, pitch angle, force across the stream and streamwise
   force, with a moving marker at the current time;
4. a title line: time, cycle number, heave amplitude, frequency and stiffness of the cycle;
5. a watermark with the backend's label across the frame whenever the label says
   "not physics" (the stub and the Julia test backend).

Axis limits and the colour scale are fixed for the whole episode: a first pass over all
snapshots sets them, then the frames are drawn. Units are in the axis labels, in full words.
Uses a matplotlib Figure with the Agg canvas directly, as the environment's renderer does, so
pyplot and the global backend are not touched; the artists are created once and updated.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.colors import TwoSlopeNorm
from matplotlib.figure import Figure
from matplotlib.patches import Polygon

NOT_PHYSICS = "not physics"
DPI = 100


@dataclass(frozen=True)
class FrameIndex:
    cycle: int  # 0-based position in the episode's list of cycles
    substep: int  # 0-based sub-step within the cycle


def _particles(snapshot: dict, n: int):
    offsets = snapshot["particle_offsets"]
    part = slice(int(offsets[n]), int(offsets[n + 1]))
    return snapshot["particle_positions"][part], snapshot["particle_strengths"][part]


def _padded(low: float, high: float, padding: float) -> tuple[float, float]:
    return (float(low) - padding, float(high) + padding)


def _equal_scale_limits(axis, x_range, y_range, width_pixels, height_pixels):
    """Limits that contain both ranges and give the same metre per pixel along both axes of
    ``axis`` (its box as laid out in the figure), so the fin's angle is drawn true."""
    box = axis.get_position()
    width, height = box.width * width_pixels, box.height * height_pixels
    scale = max((x_range[1] - x_range[0]) / width, (y_range[1] - y_range[0]) / height)
    x_mid, y_mid = 0.5 * (x_range[0] + x_range[1]), 0.5 * (y_range[0] + y_range[1])
    return ((x_mid - 0.5 * scale * width, x_mid + 0.5 * scale * width),
            (y_mid - 0.5 * scale * height, y_mid + 0.5 * scale * height))


class EpisodeRenderer:
    """Draws the frames of one recorded episode with fixed axis limits and colour scale."""

    def __init__(self, episode_snapshots: list[dict], width_pixels: int, height_pixels: int,
                 label: str | None = None, chord: float | None = None):
        if not episode_snapshots:
            raise ValueError("the episode has no recorded snapshots (was record_snapshots on?)")
        self.snapshots = episode_snapshots
        self.label = str(episode_snapshots[0].get("label", "")) if label is None else str(label)
        self.has_watermark = NOT_PHYSICS in self.label
        self.frames = [FrameIndex(k, n) for k, s in enumerate(episode_snapshots) for n in range(len(s["times"]))]

        # ---- first pass: series and fixed limits over the whole episode
        series = {name: np.concatenate([np.asarray(s[name], dtype=float) for s in episode_snapshots])
                  for name in ("times", "heave", "pitch", "force_across_stream", "streamwise_force")}
        self.series = series
        nodes = np.concatenate([np.asarray(s["panel_nodes"], dtype=float).reshape(-1, 3) for s in episode_snapshots])
        positions = [np.asarray(s["particle_positions"], dtype=float) for s in episode_snapshots]
        strengths = np.concatenate([np.asarray(s["particle_strengths"], dtype=float) for s in episode_snapshots])
        points = np.concatenate([nodes] + [p for p in positions if len(p)])
        if chord is None:
            first = np.asarray(episode_snapshots[0]["fin_outline"][0], dtype=float)
            chord = float(np.hypot(*(first[-1] - first[0])))
        self.chord = chord
        pad = 0.25 * chord
        self.side_x = _padded(points[:, 0].min(), points[:, 0].max(), pad)
        self.side_z = _padded(points[:, 2].min(), points[:, 2].max(), pad)
        self.top_y = _padded(points[:, 1].min(), points[:, 1].max(), pad)
        limit = float(np.max(np.abs(strengths))) if len(strengths) else 0.0
        self.colour_limit = limit if limit > 0.0 else 1e-12
        self.norm = TwoSlopeNorm(vcenter=0.0, vmin=-self.colour_limit, vmax=self.colour_limit)
        heave = series["heave"]
        self.heave_range = (float(heave.min()), float(heave.max()))

        if width_pixels % 2 or height_pixels % 2:
            raise ValueError(f"frame size must be even for the video encoder, got {width_pixels} × {height_pixels}")
        self.width_pixels, self.height_pixels = int(width_pixels), int(height_pixels)
        self._build_figure()

    # ------------------------------------------------------------------ figure, built once
    def _build_figure(self) -> None:
        figure = Figure(figsize=(self.width_pixels / DPI, self.height_pixels / DPI), dpi=DPI)
        self.figure = figure
        self.canvas = FigureCanvasAgg(figure)
        grid = figure.add_gridspec(2, 2, height_ratios=[1.35, 1.0], width_ratios=[1.0, 1.25],
                                   left=0.07, right=0.93, bottom=0.07, top=0.9, hspace=0.32, wspace=0.18)
        small = {"fontsize": 8}

        side = figure.add_subplot(grid[0, :])
        side.set_xlabel("streamwise position x (metre)", **small)
        side.set_ylabel("position across the stream z (metre)", **small)
        side.set_title("side view", **small)
        side.tick_params(labelsize=7)
        side.plot([0.0, 0.0], self.heave_range, color="0.6", linewidth=1.0, alpha=0.5, zorder=1)
        empty = np.zeros((0, 2))
        self.side_particles = side.scatter(empty[:, 0], empty[:, 1], c=np.zeros(0), s=6, cmap="RdBu_r",
                                           norm=self.norm, linewidths=0, zorder=2)
        (self.side_fin,) = side.plot([], [], color="black", linewidth=4, solid_capstyle="round", zorder=3)
        (self.side_pivot,) = side.plot([], [], marker="o", markersize=6, color="tab:orange",
                                       markeredgecolor="black", linestyle="none", zorder=4)
        colourbar = figure.colorbar(self.side_particles, ax=side, fraction=0.025, pad=0.01)
        colourbar.set_label("particle strength (square metre per second)", fontsize=7)
        colourbar.ax.tick_params(labelsize=6)
        # Limits set after the colour bar has taken its space: equal metre per pixel.
        x_limits, z_limits = _equal_scale_limits(side, self.side_x, self.side_z, self.width_pixels, self.height_pixels)
        side.set_xlim(*x_limits)
        side.set_ylim(*z_limits)
        side.set_autoscale_on(False)
        self.side = side

        top = figure.add_subplot(grid[1, 0])
        x_limits, y_limits = _equal_scale_limits(top, self.side_x, self.top_y, self.width_pixels, self.height_pixels)
        top.set_xlim(*x_limits)
        top.set_ylim(*y_limits)
        top.set_autoscale_on(False)
        top.set_xlabel("streamwise position x (metre)", **small)
        top.set_ylabel("spanwise position y (metre)", **small)
        top.set_title("top view", **small)
        top.tick_params(labelsize=7)
        self.top_particles = top.scatter(empty[:, 0], empty[:, 1], c=np.zeros(0), s=4, cmap="RdBu_r",
                                         norm=self.norm, linewidths=0, zorder=2)
        self.top_fin = Polygon(np.zeros((4, 2)), closed=True, facecolor="0.75", edgecolor="black",
                               linewidth=1.5, zorder=3)
        top.add_patch(self.top_fin)
        self.top = top

        traces = grid[1, 1].subgridspec(2, 2, hspace=0.6, wspace=0.45)
        names = (("heave", "heave (metre)"), ("pitch", "pitch angle (radian)"),
                 ("force_across_stream", "force across the stream (newton)"),
                 ("streamwise_force", "streamwise force (newton)"))
        t = self.series["times"]
        self.trace_axes, self.trace_past, self.trace_markers = [], [], []
        for k, (name, title) in enumerate(names):
            axis = figure.add_subplot(traces[k // 2, k % 2])
            values = self.series[name]
            span = float(values.max() - values.min())
            margin = 0.08 * span if span > 0 else max(abs(float(values.max())), 1e-12) * 0.1
            axis.set_xlim(float(t.min()), float(t.max()))
            axis.set_ylim(float(values.min()) - margin, float(values.max()) + margin)
            axis.set_autoscale_on(False)
            axis.plot(t, values, color="0.8", linewidth=1.0)
            (past,) = axis.plot([], [], color="tab:blue", linewidth=1.3)
            (marker,) = axis.plot([], [], marker="o", markersize=5, color="tab:red", linestyle="none")
            axis.set_title(title, fontsize=8)
            axis.set_xlabel("time (second)", fontsize=7)
            axis.tick_params(labelsize=6)
            self.trace_axes.append(axis)
            self.trace_past.append((past, name))
            self.trace_markers.append(marker)

        self.title = figure.suptitle("", fontsize=10)
        self.watermark = None
        if self.has_watermark:
            self.watermark = figure.text(0.5, 0.5, self.label, fontsize=64, color="0.35", alpha=0.18,
                                         rotation=18, ha="center", va="center", zorder=100)

    # ------------------------------------------------------------------ drawing
    @property
    def frame_count(self) -> int:
        return len(self.frames)

    def axis_state(self) -> dict:
        """Axis limits and colour scale of the figure as drawn (for the tests)."""
        state = {"side": (self.side.get_xlim(), self.side.get_ylim()), "top": (self.top.get_xlim(), self.top.get_ylim()),
                 "colour": (self.side_particles.norm.vmin, self.side_particles.norm.vmax,
                            self.top_particles.norm.vmin, self.top_particles.norm.vmax)}
        for k, axis in enumerate(self.trace_axes):
            state[f"trace {k}"] = (axis.get_xlim(), axis.get_ylim())
        return state

    def draw(self, index: int) -> np.ndarray:
        """RGB frame (height × width × 3, unsigned 8-bit) of frame ``index`` of the episode."""
        frame = self.frames[index]
        snapshot = self.snapshots[frame.cycle]
        n = frame.substep
        outline = np.asarray(snapshot["fin_outline"][n], dtype=float)  # leading edge, pivot, trailing edge (x, z)
        self.side_fin.set_data(outline[[0, 2], 0], outline[[0, 2], 1])
        self.side_pivot.set_data([outline[1, 0]], [outline[1, 1]])
        positions, strengths = _particles(snapshot, n)
        positions = np.asarray(positions, dtype=float)
        strengths = np.asarray(strengths, dtype=float)
        self.side_particles.set_offsets(positions[:, [0, 2]] if len(positions) else np.zeros((0, 2)))
        self.side_particles.set_array(strengths)
        self.top_particles.set_offsets(positions[:, [0, 1]] if len(positions) else np.zeros((0, 2)))
        self.top_particles.set_array(strengths)
        nodes = np.asarray(snapshot["panel_nodes"][n], dtype=float)  # (N_c + 1) × (N_s + 1) × 3
        corners = np.array([nodes[0, 0], nodes[0, -1], nodes[-1, -1], nodes[-1, 0]])
        self.top_fin.set_xy(corners[:, :2])

        position = index + 1
        t = self.series["times"]
        for (past, name), marker in zip(self.trace_past, self.trace_markers):
            values = self.series[name]
            past.set_data(t[:position], values[:position])
            marker.set_data([t[index]], [values[index]])
        self.title.set_text(
            f"time {float(snapshot['times'][n]):.3f} second, cycle {int(snapshot['cycle_number'])}, "
            f"heave amplitude {float(snapshot['heave_amplitude']):.4g} metre, "
            f"frequency {float(snapshot['frequency']):.4g} hertz, "
            f"stiffness {float(snapshot['stiffness']):.4g} newton metre per radian"
        )
        self.canvas.draw()
        return np.asarray(self.canvas.buffer_rgba())[..., :3].copy()

    def iter_frames(self):
        for index in range(self.frame_count):
            yield self.draw(index)

    def close(self) -> None:
        self.figure.clear()
